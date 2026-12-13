"""
Vectorized NSGA-II + TOPSIS Inverse Formulation Optimizer
with Split-Conformal 95% Prediction Intervals & Applicability Domain Guardrails.
"""

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional, Tuple
import joblib
import numpy as np
import pandas as pd

from pymoo.algorithms.moo.nsga2 import NSGA2
from pymoo.core.problem import Problem
from pymoo.core.sampling import Sampling
from pymoo.operators.crossover.sbx import SBX
from pymoo.operators.mutation.pm import PM
from pymoo.optimize import minimize
from pymoo.termination import get_termination

from src.tribo_features import engineer_tribology_features
from src.uncertainty_ad import ADAndConformalGuard

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DEFAULT_COF_MODEL_PATH = os.path.join(REPO_ROOT, "tribo_models/best_cof_model.joblib")
DEFAULT_WEAR_MODEL_PATH = os.path.join(REPO_ROOT, "tribo_models/best_wear_model.joblib")
DEFAULT_GUARD_PATH = os.path.join(REPO_ROOT, "tribo_models/conformal_ad.joblib")

VALID_COUNTERFACES = ["steel", "alumina", "PA6", "cast-iron", "other"]
VALID_TEST_TYPES = ["PoD", "BoP", "BoR", "scratch", "other"]
VALID_ENVIRONMENTS = ["dry", "humid", "lubricated", "water"]
VALID_FABRICATIONS = ["injection", "cast", "extrusion", "AM", "unknown"]

DEFAULT_DUTY: Dict[str, Any] = {
    "load_N": 50.0,
    "speed_ms": 1.0,
    "distance_m": 1000.0,
    "temperature_C": 25.0,
    "humidity_pct": 50.0,
    "counterface": "steel",
    "test_type": "PoD",
    "environment": "dry",
    "fabrication": "injection",
}


def _normalize_duty(duty: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Merge user operating duty with defaults and validate categorical strings."""
    merged = dict(DEFAULT_DUTY)
    if duty:
        merged.update({k: v for k, v in duty.items() if v is not None})

    if merged["counterface"] not in VALID_COUNTERFACES:
        merged["counterface"] = "steel"
    if merged["test_type"] not in VALID_TEST_TYPES:
        merged["test_type"] = "PoD"
    if merged["environment"] not in VALID_ENVIRONMENTS:
        merged["environment"] = "dry"
    if merged["fabrication"] not in VALID_FABRICATIONS:
        merged["fabrication"] = "injection"
    return merged


def build_candidate_df(X: np.ndarray, duty: Optional[Dict[str, Any]] = None) -> pd.DataFrame:
    """
    Convert a 2D decision matrix X of shape (n, 4):
        [pa6_fraction, glass_fiber_pct, graphite_pct, mos2_pct]
    into a raw schema DataFrame compatible with engineer_tribology_features().
    """
    arr = np.asarray(X, dtype=float)
    if arr.ndim == 1:
        arr = arr.reshape(1, -1)
    if arr.shape[1] != 4:
        raise ValueError(f"Expected X with 4 columns [pa6_fraction, gf, gr, mos2], got shape {arr.shape}.")

    d = _normalize_duty(duty)
    n = arr.shape[0]

    pa6_frac = np.clip(arr[:, 0], 0.0, 1.0)
    gf_pct = np.clip(arr[:, 1], 0.0, 35.0)
    gr_pct = np.clip(arr[:, 2], 0.0, 15.0)
    mos2_pct = np.clip(arr[:, 3], 0.0, 10.0)

    total_filler = gf_pct + gr_pct + mos2_pct
    matrix_pct = np.clip(100.0 - total_filler, 0.0, 100.0)
    pa6_pct = matrix_pct * pa6_frac
    pa66_pct = matrix_pct * (1.0 - pa6_frac)

    mat_base = np.where(
        (pa6_frac > 0.01) & (pa6_frac < 0.99),
        "PA6-PA66",
        np.where(pa6_frac >= 0.99, "PA6", "PA66"),
    )

    df = pd.DataFrame(
        {
            "material_base": mat_base,
            "pa6_pct": pa6_pct,
            "pa66_pct": pa66_pct,
            "glass_fiber_pct": gf_pct,
            "graphite_pct": gr_pct,
            "mos2_pct": mos2_pct,
            "other_ingredients": np.full(n, "", dtype=object),
            "other_ingredients_wt_pct": np.full(n, "", dtype=object),
            "load_N": np.full(n, float(d["load_N"]), dtype=float),
            "speed_ms": np.full(n, float(d["speed_ms"]), dtype=float),
            "distance_m": np.full(n, float(d["distance_m"]), dtype=float),
            "PV_factor": np.full(n, np.nan, dtype=float),
            "humidity_pct": np.full(n, float(d["humidity_pct"]), dtype=float),
            "temperature_C": np.full(n, float(d["temperature_C"]), dtype=float),
            "counterface": np.full(n, str(d["counterface"]), dtype=object),
            "test_type": np.full(n, str(d["test_type"]), dtype=object),
            "environment": np.full(n, str(d["environment"]), dtype=object),
            "fabrication": np.full(n, str(d["fabrication"]), dtype=object),
        }
    )
    return df


def _compute_predicted_contact_temp(
    pred_cof: np.ndarray,
    load_N: float,
    speed_ms: float,
    temperature_C: float,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Ashby/Archard flash temperature rise evaluated using predicted CoF,
    matching the contact radius and conductivity geometry in src/tribo_features.py.
    """
    cof_safe = np.clip(np.asarray(pred_cof, dtype=float), 0.01, 1.2)
    a_contact = np.sqrt(max(float(load_N), 0.1) / (np.pi * 100e6))
    k_equiv = 0.25 + 45.0
    delta_t_flash = np.clip(
        (cof_safe * float(load_N) * float(speed_ms)) / (4.0 * max(a_contact, 1e-6) * k_equiv),
        0.0,
        350.0,
    )
    return delta_t_flash, float(temperature_C) + delta_t_flash


class _CompositePriorSampling(Sampling):
    """
    Combines uniform global exploration with polyamide composite domain priors
    inside [xl, xu] so constrained tree-leaf search starts with feasible seeds.
    """

    def __init__(self, seed: int = 42) -> None:
        super().__init__()
        self.seed = int(seed)

    def _do(self, problem: Problem, n_samples: int, **kwargs: Any) -> np.ndarray:
        rng = np.random.default_rng(self.seed)
        xl, xu = problem.xl, problem.xu

        n_uni = n_samples // 2
        n_pri = n_samples - n_uni

        X_uni = rng.uniform(xl, xu, size=(n_uni, problem.n_var))

        pa6f = rng.choice([0.0, 0.05, 0.10, 0.50, 0.90, 1.0], size=n_pri) + rng.normal(
            0.0, 0.05, size=n_pri
        )
        pa6f = np.clip(pa6f, xl[0], xu[0])

        gf = np.where(rng.random(n_pri) < 0.25, 0.0, rng.uniform(1.5, min(30.0, xu[1]), size=n_pri))
        tot_lub = np.where(
            gf > 1.0,
            gf * rng.uniform(0.25, 0.60, size=n_pri),
            rng.uniform(0.0, 8.0, size=n_pri),
        )
        split = rng.uniform(0.0, 1.0, size=n_pri)
        gr = np.clip(tot_lub * split, xl[2], xu[2])
        mos2 = np.clip(tot_lub * (1.0 - split), xl[3], xu[3])

        X_pri = np.column_stack([pa6f, gf, gr, mos2])
        return np.vstack([X_uni, X_pri])


class TribologyInverseProblem(Problem):
    """
    Vectorized multi-objective formulation design problem for NSGA-II.

    Decision variables: [pa6_fraction, glass_fiber_pct, graphite_pct, mos2_pct]
    Objectives (minimize): [pred_cof, pred_log10_wear]
    Inequality constraints (<= 0):
        1. total_filler - max_filler <= 0
        2. total_contact_temp - (Tm_blend - thermal_margin) <= 0
        3. ad_distance - guard.p95 <= 0
        4. Optional F8 Pareto window: R_lub/fiber in [0.25, 0.60] when glass_fiber_pct > 1.0
    """

    def __init__(
        self,
        duty: Dict[str, Any],
        cof_model: Any,
        wear_model: Any,
        guard: ADAndConformalGuard,
        max_filler: float = 40.0,
        thermal_margin: float = 15.0,
        enforce_f8: bool = True,
        feature_names: Optional[List[str]] = None,
    ) -> None:
        self.duty = _normalize_duty(duty)
        self.cof_model = cof_model
        self.wear_model = wear_model
        self.guard = guard
        self.max_filler = float(max_filler)
        self.thermal_margin = float(thermal_margin)
        self.enforce_f8 = bool(enforce_f8)
        self.feature_names = feature_names

        n_ieq = 4 if self.enforce_f8 else 3
        super().__init__(
            n_var=4,
            n_obj=2,
            n_ieq_constr=n_ieq,
            xl=np.array([0.0, 0.0, 0.0, 0.0], dtype=float),
            xu=np.array([1.0, 35.0, 15.0, 10.0], dtype=float),
        )

    def _evaluate(self, X: np.ndarray, out: Dict[str, Any], *args: Any, **kwargs: Any) -> None:
        cand_df = build_candidate_df(X, self.duty)
        eng_df, feature_groups = engineer_tribology_features(cand_df)
        feats = self.feature_names if self.feature_names is not None else feature_groups["full"]
        X_feat = eng_df[feats]

        pred_cof = np.clip(np.asarray(self.cof_model.predict(X_feat), dtype=float), 0.01, 1.2)
        pred_wear = np.asarray(self.wear_model.predict(X_feat), dtype=float)

        ad_dists = self.guard.score_ad(cand_df)

        pa6_frac = np.clip(X[:, 0], 0.0, 1.0)
        gf = np.clip(X[:, 1], 0.0, 35.0)
        gr = np.clip(X[:, 2], 0.0, 15.0)
        mos2 = np.clip(X[:, 3], 0.0, 10.0)
        total_filler = gf + gr + mos2

        # Constraint 1: Filler ceiling
        g1 = total_filler - self.max_filler

        # Constraint 2: Matrix melting thermal safety using predicted-CoF flash temperature
        _, pred_contact_temp = _compute_predicted_contact_temp(
            pred_cof,
            float(self.duty["load_N"]),
            float(self.duty["speed_ms"]),
            float(self.duty["temperature_C"]),
        )
        tm_blend = 220.0 * pa6_frac + 260.0 * (1.0 - pa6_frac)
        g2 = pred_contact_temp - (tm_blend - self.thermal_margin)

        # Constraint 3: In-Domain Applicability Domain guardrail
        g3 = ad_dists - float(self.guard.p95)

        if self.enforce_f8:
            ratio = (gr + mos2) / np.maximum(gf, 1e-6)
            g4 = np.where(gf > 1.0, np.maximum(0.25 - ratio, ratio - 0.60), 0.0)
            G = np.column_stack([g1, g2, g3, g4])
        else:
            G = np.column_stack([g1, g2, g3])

        out["F"] = np.column_stack([pred_cof, pred_wear])
        out["G"] = G


def _nondominated_mask(F: np.ndarray) -> np.ndarray:
    """Return boolean mask of non-dominated points (minimization across all columns)."""
    n = len(F)
    is_nd = np.ones(n, dtype=bool)
    for i in range(n):
        if not is_nd[i]:
            continue
        dominated_by_i = np.all(F[i] <= F, axis=1) & np.any(F[i] < F, axis=1)
        is_nd[dominated_by_i] = False
    return is_nd


def rank_pareto_topsis(
    df_pareto: pd.DataFrame,
    w_cof: float = 0.5,
    w_wear: float = 0.5,
) -> pd.DataFrame:
    """
    Rank Pareto candidates with TOPSIS using min-max normalization on
    cost criteria [pred_cof, pred_log10_wear]. Returns a sorted DataFrame
    with `topsis_score` and `rank = 1..N`.
    """
    df = df_pareto.copy()
    if len(df) == 0:
        df["topsis_score"] = pd.Series(dtype=float)
        df["rank"] = pd.Series(dtype=int)
        return df

    wc = max(0.0, float(w_cof))
    ww = max(0.0, float(w_wear))
    w_total = wc + ww
    if w_total <= 1e-12:
        wc, ww = 0.5, 0.5
    else:
        wc, ww = wc / w_total, ww / w_total

    c_vals = df["pred_cof"].to_numpy(dtype=float)
    w_vals = df["pred_log10_wear"].to_numpy(dtype=float)

    c_span = c_vals.max() - c_vals.min()
    w_span = w_vals.max() - w_vals.min()

    c_norm = (c_vals - c_vals.min()) / c_span if c_span > 1e-12 else np.zeros_like(c_vals)
    w_norm = (w_vals - w_vals.min()) / w_span if w_span > 1e-12 else np.zeros_like(w_vals)

    v1 = wc * c_norm
    v2 = ww * w_norm

    v1_best, v1_worst = float(v1.min()), float(v1.max())
    v2_best, v2_worst = float(v2.min()), float(v2.max())

    s_plus = np.sqrt((v1 - v1_best) ** 2 + (v2 - v2_best) ** 2)
    s_minus = np.sqrt((v1 - v1_worst) ** 2 + (v2 - v2_worst) ** 2)
    denom = s_plus + s_minus

    scores = np.divide(s_minus, denom, out=np.ones_like(denom), where=denom > 1e-12)
    df["topsis_score"] = np.round(scores, 6)
    df = df.sort_values(
        by=["topsis_score", "ad_distance"] if "ad_distance" in df.columns else ["topsis_score"],
        ascending=[False, True] if "ad_distance" in df.columns else [False],
        kind="mergesort",
    ).reset_index(drop=True)
    df["rank"] = np.arange(1, len(df) + 1, dtype=int)
    return df


def _load_default_artifacts(
    cof_model: Any = None,
    wear_model: Any = None,
    guard: Optional[ADAndConformalGuard] = None,
) -> Tuple[Any, Any, ADAndConformalGuard]:
    if cof_model is None:
        cof_model = joblib.load(DEFAULT_COF_MODEL_PATH)
    if wear_model is None:
        wear_model = joblib.load(DEFAULT_WEAR_MODEL_PATH)
    if guard is None:
        guard = joblib.load(DEFAULT_GUARD_PATH)
    return cof_model, wear_model, guard


def run_inverse_optimization(
    duty: Optional[Dict[str, Any]] = None,
    max_filler: float = 40.0,
    thermal_margin: float = 15.0,
    enforce_f8: bool = True,
    w_cof: float = 0.5,
    w_wear: float = 0.5,
    pop_size: int = 80,
    n_gen: int = 60,
    seed: int = 42,
    cof_model: Any = None,
    wear_model: Any = None,
    guard: Optional[ADAndConformalGuard] = None,
) -> pd.DataFrame:
    """
    Execute constrained NSGA-II multi-objective search and TOPSIS ranking for
    PA6/PA66 tribological composite design.
    """
    norm_duty = _normalize_duty(duty)
    cof_model, wear_model, guard = _load_default_artifacts(cof_model, wear_model, guard)

    prep = getattr(cof_model, "named_steps", {}).get("preprocessor")
    feature_names = (
        list(prep.feature_names_in_)
        if prep is not None and hasattr(prep, "feature_names_in_")
        else None
    )

    problem = TribologyInverseProblem(
        duty=norm_duty,
        cof_model=cof_model,
        wear_model=wear_model,
        guard=guard,
        max_filler=max_filler,
        thermal_margin=thermal_margin,
        enforce_f8=enforce_f8,
        feature_names=feature_names,
    )

    algorithm = NSGA2(
        pop_size=int(pop_size),
        sampling=_CompositePriorSampling(seed=seed),
        crossover=SBX(prob=0.9, eta=10),
        mutation=PM(eta=15),
        eliminate_duplicates=True,
    )

    res = minimize(
        problem,
        algorithm,
        get_termination("n_gen", int(n_gen)),
        seed=int(seed),
        verbose=False,
    )

    opt_X = res.opt.get("X") if res.opt is not None else None
    opt_CV = res.opt.get("CV") if res.opt is not None else None

    if opt_X is not None and len(opt_X) > 0 and opt_CV is not None:
        opt_cv_flat = np.asarray(opt_CV, dtype=float).ravel()
        feasible_mask = opt_cv_flat <= 1e-9
        if np.any(feasible_mask):
            X_sel = np.asarray(opt_X[feasible_mask], dtype=float)
            all_constraints_met = True
        else:
            all_constraints_met = False
            pop_X = res.pop.get("X") if res.pop is not None else opt_X
            pop_CV = np.asarray(res.pop.get("CV") if res.pop is not None else opt_CV, dtype=float).ravel()
            order = np.argsort(pop_CV)
            n_fallback = min(max(12, int(pop_size) // 4), len(order))
            X_sel = np.asarray(pop_X[order[:n_fallback]], dtype=float)
    else:
        all_constraints_met = False
        pop_X = np.asarray(res.pop.get("X"), dtype=float)
        pop_CV = np.asarray(res.pop.get("CV"), dtype=float).ravel()
        order = np.argsort(pop_CV)
        n_fallback = min(max(12, int(pop_size) // 4), len(order))
        X_sel = pop_X[order[:n_fallback]]

    # Evaluate selected candidates
    out_eval: Dict[str, Any] = {}
    problem._evaluate(X_sel, out_eval)
    F_sel = out_eval["F"]
    G_sel = out_eval["G"]
    cv_vals = np.maximum(0.0, G_sel).sum(axis=1)

    cand_df = build_candidate_df(X_sel, norm_duty)
    eng_df, _ = engineer_tribology_features(cand_df)

    pred_cof = F_sel[:, 0]
    pred_wear_log = F_sel[:, 1]
    cof_low, cof_high, wear_low, wear_high = guard.conformal_intervals(pred_cof, pred_wear_log)

    ad_dist = guard.score_ad(cand_df)
    ad_status = guard.label_ad(ad_dist)

    pa6_frac = np.clip(X_sel[:, 0], 0.0, 1.0)
    delta_t, contact_t = _compute_predicted_contact_temp(
        pred_cof,
        float(norm_duty["load_N"]),
        float(norm_duty["speed_ms"]),
        float(norm_duty["temperature_C"]),
    )
    tm_blend = 220.0 * pa6_frac + 260.0 * (1.0 - pa6_frac)

    result_df = pd.DataFrame(
        {
            "pa6_fraction": np.round(pa6_frac, 4),
            "pa6_pct": np.round(cand_df["pa6_pct"].to_numpy(), 2),
            "pa66_pct": np.round(cand_df["pa66_pct"].to_numpy(), 2),
            "matrix_pct": np.round(cand_df["pa6_pct"].to_numpy() + cand_df["pa66_pct"].to_numpy(), 2),
            "glass_fiber_pct": np.round(cand_df["glass_fiber_pct"].to_numpy(), 2),
            "graphite_pct": np.round(cand_df["graphite_pct"].to_numpy(), 2),
            "mos2_pct": np.round(cand_df["mos2_pct"].to_numpy(), 2),
            "total_filler_pct": np.round(
                cand_df["glass_fiber_pct"].to_numpy()
                + cand_df["graphite_pct"].to_numpy()
                + cand_df["mos2_pct"].to_numpy(),
                2,
            ),
            "lubricant_reinforcement_ratio": np.round(eng_df["lubricant_reinforcement_ratio"].to_numpy(), 3),
            "pred_cof": np.round(pred_cof, 4),
            "cof_ci_low": np.round(cof_low, 4),
            "cof_ci_high": np.round(cof_high, 4),
            "pred_log10_wear": np.round(pred_wear_log, 4),
            "wear_ci_low": np.round(wear_low, 4),
            "wear_ci_high": np.round(wear_high, 4),
            "pred_wear_rate": np.power(10.0, pred_wear_log),
            "delta_T_flash_C": np.round(delta_t, 2),
            "estimated_contact_temp_C": np.round(contact_t, 2),
            "tm_blend_C": np.round(tm_blend, 2),
            "thermal_margin_C": np.round(tm_blend - contact_t, 2),
            "ad_distance": np.round(ad_dist, 4),
            "ad_status": ad_status,
            "constraint_violation": np.round(cv_vals, 4),
            "all_constraints_met": np.full(len(X_sel), bool(all_constraints_met), dtype=bool),
        }
    )

    # Deduplicate tree-leaf ties by preferring minimum violation, then lowest AD distance
    result_df = (
        result_df.sort_values(["constraint_violation", "ad_distance"], ascending=[True, True])
        .drop_duplicates(subset=["pred_cof", "pred_log10_wear"], keep="first")
        .reset_index(drop=True)
    )

    if all_constraints_met and len(result_df) > 1:
        nd_mask = _nondominated_mask(result_df[["pred_cof", "pred_log10_wear"]].to_numpy(dtype=float))
        result_df = result_df.loc[nd_mask].reset_index(drop=True)

    return rank_pareto_topsis(result_df, w_cof=w_cof, w_wear=w_wear)
