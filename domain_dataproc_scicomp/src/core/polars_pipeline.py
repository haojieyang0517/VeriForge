"""Polars Engine Implementation for Causal Rolling Features (Differential Peer).

UNTRUSTED ZONE (AI-editable under strict Vericoding gates).
Provides an independent Polars-backed implementation verified via differential
testing against the Pandas/NumPy core and 50-digit mpmath high-precision oracle.
"""

from __future__ import annotations

import math

import polars as pl

from domain_dataproc_scicomp.contracts.timeseries_contract import InvalidWindowError

STD_EPSILON: float = 1e-12


def compute_causal_rolling_features_polars(df: pl.DataFrame, window: int) -> pl.DataFrame:
    """Compute causal rolling mean, population std, and safe z-score using Polars."""
    if window < 1:
        raise InvalidWindowError(f"Window must be >= 1, got {window}")

    timestamps = df.get_column("timestamp").to_list()
    values = [float(v) for v in df.get_column("value").to_list()]
    n = len(values)

    means: list[float] = []
    stds: list[float] = []
    zscores: list[float] = []

    for idx in range(n):
        start = 0 if idx + 1 < window else idx + 1 - window
        slice_vals = values[start : idx + 1]
        if min(slice_vals) == max(slice_vals):
            means.append(slice_vals[0])
            stds.append(0.0)
            zscores.append(0.0)
            continue
        k = len(slice_vals)
        mean_val = math.fsum(slice_vals) / k
        diffs = [v - mean_val for v in slice_vals]
        abs_diffs = [abs(d) for d in diffs]
        max_abs = max(abs_diffs)
        if max_abs == 0.0:
            std_val = 0.0
        else:
            scaled = [
                (d / max_abs) if ad > max_abs * 1e-150 else 0.0
                for d, ad in zip(diffs, abs_diffs, strict=True)
            ]
            rms_scaled = math.sqrt(math.fsum(s * s for s in scaled) / k)
            std_val = max_abs * rms_scaled

        means.append(mean_val)
        stds.append(std_val)
        effective_eps = max(STD_EPSILON, abs(mean_val) * 1e-12)
        zscores.append(0.0 if std_val <= effective_eps else (values[idx] - mean_val) / std_val)

    return pl.DataFrame(
        {
            "timestamp": pl.Series("timestamp", timestamps, dtype=pl.Int64),
            "value": pl.Series("value", values, dtype=pl.Float64),
            "rolling_mean": pl.Series("rolling_mean", means, dtype=pl.Float64),
            "rolling_std": pl.Series("rolling_std", stds, dtype=pl.Float64),
            "zscore": pl.Series("zscore", zscores, dtype=pl.Float64),
        }
    )
