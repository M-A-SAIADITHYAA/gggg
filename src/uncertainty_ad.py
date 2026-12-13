"""
Applicability Domain (AD) & Split-Conformal Prediction Intervals Guardrail.

Provides:
- Standardization + k-NN Euclidean Applicability Domain scoring against training compounds
  and operating regimes, with P95 (In-Domain) and P99 (Borderline) distance thresholds.
- Finite-sample conformal 95% prediction intervals calibrated from out-of-fold (OOF)
  residuals for Coefficient of Friction (CoF) and log10 Specific Wear Rate.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple, Union
import numpy as np
import pandas as pd
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler

AD_COLUMNS: List[str] = [
    "pa6_pct",
    "pa66_pct",
    "glass_fiber_pct",
    "graphite_pct",
    "mos2_pct",
    "load_N",
    "speed_ms",
    "distance_m",
    "temperature_C",
]


def _finite_sample_conformal_quantile(residuals: np.ndarray, alpha: float) -> Tuple[float, float, int]:
    """Compute finite-sample conformal quantile q and empirical coverage on |residuals|."""
    abs_res = np.abs(np.asarray(residuals, dtype=float))
    abs_res = abs_res[np.isfinite(abs_res)]
    n = len(abs_res)
    if n == 0:
        raise ValueError("Cannot calibrate conformal quantile from empty residuals array.")

    q_level = min(1.0, float(np.ceil((n + 1) * (1.0 - alpha))) / n)
    q = float(np.quantile(abs_res, q_level))
    coverage = float(np.mean(abs_res <= q))
    return q, coverage, n


class ADAndConformalGuard:
    """
    Combined k-NN Applicability Domain and finite-sample conformal uncertainty guard.
    """

    def __init__(
        self,
        k: int = 5,
        alpha: float = 0.05,
        ad_columns: Optional[Sequence[str]] = None,
    ) -> None:
        if k < 1:
            raise ValueError("k must be >= 1.")
        if not (0.0 < alpha < 1.0):
            raise ValueError("alpha must lie strictly in (0, 1).")

        self.k: int = int(k)
        self.alpha: float = float(alpha)
        self.ad_columns: List[str] = list(ad_columns) if ad_columns is not None else list(AD_COLUMNS)

        self.scaler: Optional[StandardScaler] = None
        self.nn: Optional[NearestNeighbors] = None
        self.medians_: Dict[str, float] = {}

        self.p95: float = 0.0
        self.p99: float = 0.0
        self.q_cof: float = 0.0
        self.q_wear: float = 0.0

        self.coverage_cof_: float = 0.0
        self.coverage_wear_: float = 0.0
        self.n_train_ad_: int = 0
        self.n_cof_oof_: int = 0
        self.n_wear_oof_: int = 0

    def _prepare_ad_matrix(self, df: pd.DataFrame, fit_medians: bool = False) -> np.ndarray:
        """Extract numeric AD columns and fill missing entries with training medians."""
        if fit_medians:
            self.medians_ = {}
            cols_data = []
            for col in self.ad_columns:
                if col in df.columns:
                    s = pd.to_numeric(df[col], errors="coerce")
                    med = float(s.median()) if s.notna().any() else 0.0
                    self.medians_[col] = med
                    cols_data.append(s.fillna(med).to_numpy(dtype=float))
                else:
                    self.medians_[col] = 0.0
                    cols_data.append(np.zeros(len(df), dtype=float))
            return np.column_stack(cols_data)

        if not self.medians_:
            raise RuntimeError("ADAndConformalGuard medians are not fitted. Call fit() first.")

        cols_data = []
        n_rows = len(df)
        for col in self.ad_columns:
            med = self.medians_[col]
            if col in df.columns:
                s = pd.to_numeric(df[col], errors="coerce")
                cols_data.append(s.fillna(med).to_numpy(dtype=float))
            else:
                cols_data.append(np.full(n_rows, med, dtype=float))
        return np.column_stack(cols_data)

    def fit_ad(self, train_df: pd.DataFrame) -> "ADAndConformalGuard":
        """Fit StandardScaler and k-NN Euclidean index on training composition and operating features."""
        X_num = self._prepare_ad_matrix(train_df, fit_medians=True)
        self.n_train_ad_ = X_num.shape[0]
        if self.n_train_ad_ <= self.k:
            raise ValueError(f"Need > {self.k} training rows to fit k={self.k} AD; got {self.n_train_ad_}.")

        self.scaler = StandardScaler()
        X_scaled = self.scaler.fit_transform(X_num)

        self.nn = NearestNeighbors(n_neighbors=self.k + 1, metric="euclidean")
        self.nn.fit(X_scaled)

        # Exclude neighbor 0 (self) when calibrating training distance percentiles
        dists, _ = self.nn.kneighbors(X_scaled, n_neighbors=self.k + 1)
        mean_k_dists = dists[:, 1:].mean(axis=1)

        self.p95 = float(np.percentile(mean_k_dists, 95.0))
        self.p99 = float(np.percentile(mean_k_dists, 99.0))
        return self

    def fit_conformal(
        self,
        oof_residuals_cof: np.ndarray,
        oof_residuals_wear: np.ndarray,
        alpha: Optional[float] = None,
    ) -> "ADAndConformalGuard":
        """Calibrate finite-sample split-conformal half-widths from OOF residuals."""
        if alpha is not None:
            if not (0.0 < alpha < 1.0):
                raise ValueError("alpha must lie strictly in (0, 1).")
            self.alpha = float(alpha)

        self.q_cof, self.coverage_cof_, self.n_cof_oof_ = _finite_sample_conformal_quantile(
            oof_residuals_cof, self.alpha
        )
        self.q_wear, self.coverage_wear_, self.n_wear_oof_ = _finite_sample_conformal_quantile(
            oof_residuals_wear, self.alpha
        )
        return self

    def fit(
        self,
        train_df: pd.DataFrame,
        oof_residuals_cof: np.ndarray,
        oof_residuals_wear: np.ndarray,
        alpha: Optional[float] = None,
    ) -> "ADAndConformalGuard":
        """Fit both the Applicability Domain guard and conformal interval quantiles."""
        self.fit_ad(train_df)
        self.fit_conformal(oof_residuals_cof, oof_residuals_wear, alpha=alpha)
        return self

    def score_ad(self, df: pd.DataFrame) -> np.ndarray:
        """Compute mean Euclidean distance in standardized space to k nearest training points."""
        if self.scaler is None or self.nn is None:
            raise RuntimeError("AD model is not fitted. Call fit() or fit_ad() first.")
        if len(df) == 0:
            return np.empty(0, dtype=float)

        X_num = self._prepare_ad_matrix(df, fit_medians=False)
        X_scaled = self.scaler.transform(X_num)
        dists, _ = self.nn.kneighbors(X_scaled, n_neighbors=self.k)
        return dists.mean(axis=1)

    def label_ad(
        self, dist: Union[float, int, np.floating, np.ndarray, pd.Series, Sequence[float]]
    ) -> Union[str, np.ndarray]:
        """Classify AD distance(s) into In-Domain, Borderline, or Extrapolation."""
        if np.isscalar(dist):
            val = float(dist)
            if val <= self.p95:
                return "In-Domain"
            if val <= self.p99:
                return "Borderline"
            return "Extrapolation"

        arr = np.asarray(dist, dtype=float)
        return np.where(
            arr <= self.p95,
            "In-Domain",
            np.where(arr <= self.p99, "Borderline", "Extrapolation"),
        )

    def conformal_intervals(
        self,
        pred_cof: Union[float, np.ndarray],
        pred_wear: Union[float, np.ndarray],
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Return (cof_ci_low, cof_ci_high, wear_ci_low, wear_ci_high) around predictions."""
        c = np.asarray(pred_cof, dtype=float)
        w = np.asarray(pred_wear, dtype=float)
        return c - self.q_cof, c + self.q_cof, w - self.q_wear, w + self.q_wear
