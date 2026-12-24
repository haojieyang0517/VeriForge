"""Pure Numerical Core: Causal Rolling Z-Score & Feature Matrix Builder.

UNTRUSTED ZONE (AI-editable under strict Vericoding gates).
Guarantees:
- Strictly causal: output at index t depends ONLY on inputs [max(0, t-window+1) .. t].
- Numerically stable: centered two-pass variance per window prevents catastrophic
  cancellation and avoids NaN/Inf under np.errstate(all='raise').
- Immutable: never mutates caller's DataFrame.
"""

from __future__ import annotations

import math

import icontract
import numpy as np
import pandas as pd
from beartype import beartype
from jaxtyping import jaxtyped

from domain_dataproc_scicomp.contracts.timeseries_contract import (
    FeatureMatrix,
    InvalidWindowError,
)

STD_EPSILON: float = 1e-12


def _row_count_conserved(df: pd.DataFrame, result: pd.DataFrame) -> bool:
    return len(result) == len(df)


@icontract.ensure(_row_count_conserved, "Row count must be strictly conserved.")
def compute_causal_rolling_features(df: pd.DataFrame, window: int) -> pd.DataFrame:
    """Compute causal rolling mean, population std, and safe z-score."""
    if window < 1:
        raise InvalidWindowError(f"Window must be >= 1, got {window}")

    n = len(df)
    timestamps = df["timestamp"].to_numpy(dtype=np.int64, copy=True)
    values = df["value"].to_numpy(dtype=np.float64, copy=True)

    means = np.empty(n, dtype=np.float64)
    stds = np.empty(n, dtype=np.float64)
    zscores = np.empty(n, dtype=np.float64)

    for idx in range(n):
        start = 0 if idx + 1 < window else idx + 1 - window
        slice_vals = values[start : idx + 1]
        mean_val = float(np.mean(slice_vals))
        # Exact constant-window guard prevents 1-ULP mean rounding from creating fake z-scores
        if float(np.min(slice_vals)) == float(np.max(slice_vals)):
            means[idx] = float(slice_vals[0])
            stds[idx] = 0.0
            zscores[idx] = 0.0
            continue
        diffs = slice_vals - mean_val
        abs_diffs = np.abs(diffs)
        max_abs = float(np.max(abs_diffs))
        if max_abs == 0.0:
            std_val = 0.0
        else:
            # Overflow- and underflow-proof scaled RMS (avoids squaring extreme floats)
            scaled = np.where(abs_diffs > max_abs * 1e-150, diffs / max_abs, 0.0)
            rms_scaled = math.sqrt(float(np.mean(scaled * scaled)))
            std_val = max_abs * rms_scaled

        means[idx] = mean_val
        stds[idx] = std_val
        effective_eps = max(STD_EPSILON, abs(mean_val) * 1e-12)
        if std_val <= effective_eps:
            zscores[idx] = 0.0
        else:
            zscores[idx] = (float(values[idx]) - mean_val) / std_val

    return pd.DataFrame(
        {
            "timestamp": timestamps,
            "value": values,
            "rolling_mean": means,
            "rolling_std": stds,
            "zscore": zscores,
        }
    )


@jaxtyped(typechecker=beartype)
def to_feature_matrix(features_df: pd.DataFrame) -> FeatureMatrix:
    """Convert validated feature DataFrame into a shape-anchored (rows, 3) float64 matrix."""
    cols = ("rolling_mean", "rolling_std", "zscore")
    matrix = np.column_stack(
        [features_df[col].to_numpy(dtype=np.float64, copy=True) for col in cols]
    )
    if matrix.ndim == 1:
        matrix = matrix.reshape(0, 3)
    return matrix
