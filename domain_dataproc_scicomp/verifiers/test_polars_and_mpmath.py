"""Cross-Engine Differential (Pandas vs Polars) & 50-Digit mpmath Precision Oracle.

TRUSTED ZONE (Read-Only for AI).
Verifies:
1. Pandas and Polars causal rolling implementations agree within tight tolerance.
2. 50-digit arbitrary-precision mpmath reference oracle confirms immunity to
   catastrophic cancellation (e.g., values ~ 1e7 + small noise).
3. Pandera typed DataFrameModel validation succeeds on valid inputs/outputs.
"""

from __future__ import annotations

import mpmath as mp
import numpy as np
import pandas as pd
import polars as pl
from hypothesis import given, settings
from hypothesis import strategies as st
from hypothesis.extra import numpy as hnp

from domain_dataproc_scicomp.contracts.timeseries_contract import (
    FeatureTimeseriesModel,
    RawTimeseriesModel,
)
from domain_dataproc_scicomp.src.core.feature_pipeline import compute_causal_rolling_features
from domain_dataproc_scicomp.src.core.polars_pipeline import compute_causal_rolling_features_polars


def _mpmath_reference_step(window_vals: list[float]) -> tuple[float, float, float]:
    """50-decimal-digit high-precision mathematical oracle for mean, std, z-score."""
    with mp.workdps(50):
        mp_vals = [mp.mpf(repr(v)) for v in window_vals]
        k = mp.mpf(len(mp_vals))
        mean_mp = mp.fsum(mp_vals) / k
        var_mp = mp.fsum((v - mean_mp) ** 2 for v in mp_vals) / k
        std_mp = mp.sqrt(var_mp)
        z_mp = mp.mpf(0) if std_mp <= mp.mpf("1e-12") else (mp_vals[-1] - mean_mp) / std_mp
        return float(mean_mp), float(std_mp), float(z_mp)


@settings(max_examples=50, deadline=None)
@given(
    values=hnp.arrays(
        dtype=np.float64,
        shape=st.integers(min_value=1, max_value=35),
        elements=st.floats(
            min_value=-1e5,
            max_value=1e5,
            allow_nan=False,
            allow_infinity=False,
            allow_subnormal=False,
        ),
    ),
    window=st.integers(min_value=1, max_value=15),
)
def test_pandas_vs_polars_differential_equivalence(values: np.ndarray, window: int) -> None:
    n = len(values)
    ts = np.arange(1, n + 1, dtype=np.int64) * 100
    pd_df = pd.DataFrame({"timestamp": ts, "value": values})
    pl_df = pl.DataFrame({"timestamp": ts, "value": values})

    RawTimeseriesModel.validate(pd_df)
    out_pd = compute_causal_rolling_features(pd_df, window=window)
    FeatureTimeseriesModel.validate(out_pd)
    out_pl = compute_causal_rolling_features_polars(pl_df, window=window)

    for col in ("rolling_mean", "rolling_std", "zscore"):
        np.testing.assert_allclose(
            out_pd[col].to_numpy(dtype=np.float64),
            out_pl.get_column(col).to_numpy(),
            rtol=1e-10,
            atol=1e-10,
        )


def test_mpmath_50digit_oracle_catastrophic_cancellation_immunity() -> None:
    """Adversarial large-offset + small-noise series that breaks naive E[X^2]-E[X]^2."""
    base = 1e7
    vals = np.array([base + 1.0, base + 2.0, base + 3.0, base + 2.0, base + 5.0], dtype=np.float64)
    ts = np.arange(1, len(vals) + 1, dtype=np.int64) * 10
    df = pd.DataFrame({"timestamp": ts, "value": vals})

    out = compute_causal_rolling_features(df, window=3)
    for idx in range(len(vals)):
        start = max(0, idx + 1 - 3)
        ref_mean, ref_std, ref_z = _mpmath_reference_step(vals[start : idx + 1].tolist())
        assert np.isclose(float(out["rolling_mean"].iloc[idx]), ref_mean, rtol=1e-12, atol=1e-12)
        assert np.isclose(float(out["rolling_std"].iloc[idx]), ref_std, rtol=1e-9, atol=1e-9)
        assert np.isclose(float(out["zscore"].iloc[idx]), ref_z, rtol=1e-8, atol=1e-8)
