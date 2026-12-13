"""
Fit and persist ADAndConformalGuard (k-NN Applicability Domain + split-conformal 95% CIs).

Usage:
    python scripts/fit_conformal_ad.py
"""

from __future__ import annotations

import os
import sys
import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import KFold

# Ensure repository root is importable when invoked as `python scripts/fit_conformal_ad.py`
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from src.tribo_features import engineer_tribology_features
from src.tribo_service import N_SPLITS, RANDOM_STATE, get_model
from src.uncertainty_ad import ADAndConformalGuard

MASTER_DATA_PATH = os.path.join(REPO_ROOT, "data/processed/master_dataset.csv")
COF_MODEL_PATH = os.path.join(REPO_ROOT, "tribo_models/best_cof_model.joblib")
WEAR_MODEL_PATH = os.path.join(REPO_ROOT, "tribo_models/best_wear_model.joblib")
COF_OOF_CSV = os.path.join(REPO_ROOT, "tribo_results/cof_random_kfold_oof_predictions.csv")
WEAR_OOF_CSV = os.path.join(REPO_ROOT, "tribo_results/wear_random_kfold_oof_predictions.csv")
OUTPUT_GUARD_PATH = os.path.join(REPO_ROOT, "tribo_models/conformal_ad.joblib")


def _saved_oof_is_fresh(csv_path: str, model_path: str) -> bool:
    """Return True only if saved OOF CSV exists and is not older than the deployed model."""
    if not os.path.exists(csv_path):
        return False
    if not os.path.exists(model_path):
        return True
    return os.path.getmtime(csv_path) >= os.path.getmtime(model_path)


def _compute_oof_residuals(
    df_subset: pd.DataFrame,
    target_col: str,
    features: list[str],
    pipeline_template,
) -> tuple[np.ndarray, float, float]:
    """Compute 5-fold cross-validated OOF predictions and residuals without touching saved models."""
    X = df_subset[features].copy()
    y = df_subset[target_col].to_numpy(dtype=float)

    kfold = KFold(n_splits=N_SPLITS, shuffle=True, random_state=RANDOM_STATE)
    oof_preds = np.zeros(len(df_subset), dtype=float)

    for train_idx, val_idx in kfold.split(X):
        model = clone(pipeline_template)
        model.fit(X.iloc[train_idx], y[train_idx])
        oof_preds[val_idx] = model.predict(X.iloc[val_idx])

    r2 = float(r2_score(y, oof_preds))
    mae = float(mean_absolute_error(y, oof_preds))
    residuals = y - oof_preds
    return residuals, r2, mae


def main() -> None:
    if not os.path.exists(MASTER_DATA_PATH):
        raise FileNotFoundError(f"Master dataset not found at {MASTER_DATA_PATH}")

    print("=" * 72)
    print("FITTING APPLICABILITY DOMAIN & CONFORMAL PREDICTION GUARDRAIL (alpha=0.05)")
    print("=" * 72)

    df_raw = pd.read_csv(MASTER_DATA_PATH)
    df_eng, feature_groups = engineer_tribology_features(df_raw)
    features = feature_groups["full"]
    print(f"Loaded {MASTER_DATA_PATH}: {len(df_raw)} rows, {len(features)} engineered features.")

    # Load deployed models read-only for 5-fold OOF residual calibration if OOF files are missing/stale
    cof_model = joblib.load(COF_MODEL_PATH) if os.path.exists(COF_MODEL_PATH) else None
    wear_model = joblib.load(WEAR_MODEL_PATH) if os.path.exists(WEAR_MODEL_PATH) else None

    # 1. CoF OOF residuals
    if _saved_oof_is_fresh(COF_OOF_CSV, COF_MODEL_PATH):
        cof_oof_df = pd.read_csv(COF_OOF_CSV)
        res_col = "OOF_residual" if "OOF_residual" in cof_oof_df.columns else None
        if res_col:
            oof_res_cof = cof_oof_df[res_col].dropna().to_numpy(dtype=float)
            print(f"[CoF] Loaded saved OOF residuals from {COF_OOF_CSV} (n={len(oof_res_cof)}).")
        else:
            oof_res_cof = None
    else:
        oof_res_cof = None
        if os.path.exists(COF_OOF_CSV):
            print(
                f"[CoF] Saved OOF CSV ({os.path.basename(COF_OOF_CSV)}) predates deployed "
                f"{os.path.basename(COF_MODEL_PATH)}; computing fresh 5-fold OOF residuals..."
            )

    if oof_res_cof is None:
        cof_df = df_eng[df_eng["COF"].notna() & (df_eng["COF"] > 0)].reset_index(drop=True)
        template_cof = cof_model if cof_model is not None else get_model("XGBoost (Tuned)", features, cof_df)
        oof_res_cof, r2_cof, mae_cof = _compute_oof_residuals(cof_df, "COF", features, template_cof)
        print(f"[CoF] Computed 5-fold OOF (n={len(cof_df)}): R2={r2_cof:.4f}, MAE={mae_cof:.4f}")

    # 2. Wear OOF residuals
    if _saved_oof_is_fresh(WEAR_OOF_CSV, WEAR_MODEL_PATH):
        wear_oof_df = pd.read_csv(WEAR_OOF_CSV)
        res_col = "OOF_log_residual" if "OOF_log_residual" in wear_oof_df.columns else None
        if res_col:
            oof_res_wear = wear_oof_df[res_col].dropna().to_numpy(dtype=float)
            print(f"[Wear] Loaded saved OOF residuals from {WEAR_OOF_CSV} (n={len(oof_res_wear)}).")
        else:
            oof_res_wear = None
    else:
        oof_res_wear = None
        if os.path.exists(WEAR_OOF_CSV):
            print(
                f"[Wear] Saved OOF CSV ({os.path.basename(WEAR_OOF_CSV)}) predates deployed "
                f"{os.path.basename(WEAR_MODEL_PATH)}; computing fresh 5-fold OOF residuals..."
            )

    if oof_res_wear is None:
        wear_df = df_eng[df_eng["wear_rate_mm3Nm"].notna() & (df_eng["wear_rate_mm3Nm"] > 0)].reset_index(drop=True)
        wear_df["log10_wear_rate"] = np.log10(wear_df["wear_rate_mm3Nm"].clip(lower=1e-12))
        template_wear = wear_model if wear_model is not None else get_model("CatBoost (Tuned)", features, wear_df)
        oof_res_wear, r2_wear, mae_wear = _compute_oof_residuals(
            wear_df, "log10_wear_rate", features, template_wear
        )
        print(f"[Wear] Computed 5-fold OOF (n={len(wear_df)}): R2={r2_wear:.4f}, MAE={mae_wear:.4f}")

    # 3. Fit ADAndConformalGuard(k=5) on master_dataset.csv and calibrated OOF residuals
    guard = ADAndConformalGuard(k=5, alpha=0.05)
    guard.fit(df_raw, oof_res_cof, oof_res_wear, alpha=0.05)

    os.makedirs(os.path.dirname(OUTPUT_GUARD_PATH), exist_ok=True)
    joblib.dump(guard, OUTPUT_GUARD_PATH)

    print("\n--- Calibration Results ---")
    print(f"AD Training Rows       : {guard.n_train_ad_} (k={guard.k} Euclidean NN on standardized space)")
    print(f"AD P95 (In-Domain <=)  : {guard.p95:.4f}")
    print(f"AD P99 (Borderline <=) : {guard.p99:.4f}")
    print(
        f"Conformal CoF (95% CI) : q_cof = ±{guard.q_cof:.4f} "
        f"(full width = {2 * guard.q_cof:.4f}, empirical coverage = {guard.coverage_cof_ * 100:.2f}%, n={guard.n_cof_oof_})"
    )
    print(
        f"Conformal Wear (log10) : q_wear = ±{guard.q_wear:.4f} "
        f"(full width = {2 * guard.q_wear:.4f}, empirical coverage = {guard.coverage_wear_ * 100:.2f}%, n={guard.n_wear_oof_})"
    )
    print(f"Saved guard artifact   : {OUTPUT_GUARD_PATH}")


if __name__ == "__main__":
    main()
