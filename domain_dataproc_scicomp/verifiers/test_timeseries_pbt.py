"""Deterministic Verifier for Domain 2: Causal & Numerical Invariants.

TRUSTED ZONE (Read-Only for AI).
Verifies properties that static type checkers cannot catch:
1. Strict Causality (No Look-Ahead Bias): mutating future values at t > T
   must leave outputs at t <= T bitwise identical.
2. Zero NaN / Zero Inf under np.errstate(all='raise').
3. Positive Affine Transformation Invariance: scaling v' = a*v + b (a > 0)
   scales rolling_std by a and preserves zscore within floating-point tolerance.
4. Constant-series stability (std == 0, zscore == 0, no division-by-zero).
5. Pandera & jaxtyping/beartype boundary enforcement + input immutability.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pandera.errors
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from hypothesis.extra import numpy as hnp

from domain_dataproc_scicomp.contracts.timeseries_contract import (
    FEATURE_TIMESERIES_SCHEMA,
    InvalidWindowError,
)
from domain_dataproc_scicomp.src.core.feature_pipeline import (
    compute_causal_rolling_features,
    to_feature_matrix,
)
from domain_dataproc_scicomp.src.shell.batch_runner import run_verified_feature_batch


def _make_df(values: np.ndarray) -> pd.DataFrame:
    n = int(values.shape[0])
    return pd.DataFrame(
        {
            "timestamp": np.arange(1, n + 1, dtype=np.int64) * 1000,
            "value": values.astype(np.float64, copy=False),
        }
    )


finite_float_arrays = hnp.arrays(
    dtype=np.float64,
    shape=st.integers(min_value=1, max_value=60),
    elements=st.floats(
        min_value=-1e6,
        max_value=1e6,
        allow_nan=False,
        allow_infinity=False,
        allow_subnormal=False,
    ),
)


@settings(max_examples=80, deadline=None)
@given(
    values=finite_float_arrays,
    window=st.integers(min_value=1, max_value=20),
    split_ratio=st.floats(min_value=0.0, max_value=0.99, allow_nan=False, allow_infinity=False),
)
def test_strict_causality_no_lookahead_bias(
    values: np.ndarray,
    window: int,
    split_ratio: float,
) -> None:
    """Counterfactual future-tampering test: future changes must NEVER affect past outputs."""
    n = len(values)
    cutoff = int(n * split_ratio)
    raw_orig = _make_df(values)
    raw_copy_for_immutability = raw_orig.copy(deep=True)

    tampered_values = values.copy()
    if cutoff + 1 < n:
        tampered_values[cutoff + 1 :] = -tampered_values[cutoff + 1 :] * 100.0 + 9999.0
    raw_tampered = _make_df(tampered_values)

    with np.errstate(all="raise"):
        out_orig, mat_orig = run_verified_feature_batch(raw_orig, window=window)
        out_tampered, _ = run_verified_feature_batch(raw_tampered, window=window)

    # Input DataFrame must remain untouched
    pd.testing.assert_frame_equal(raw_orig, raw_copy_for_immutability)

    # Shape & finiteness checks
    assert mat_orig.shape == (n, 3)
    assert np.all(np.isfinite(mat_orig))

    # Bitwise equality on prefix [0 .. cutoff]
    prefix_orig = out_orig.iloc[: cutoff + 1].reset_index(drop=True)
    prefix_tampered = out_tampered.iloc[: cutoff + 1].reset_index(drop=True)
    pd.testing.assert_frame_equal(prefix_orig, prefix_tampered, check_exact=True)


@settings(max_examples=60, deadline=None)
@given(
    values=hnp.arrays(
        dtype=np.float64,
        shape=st.integers(min_value=3, max_value=40),
        elements=st.floats(
            min_value=-1e3,
            max_value=1e3,
            allow_nan=False,
            allow_infinity=False,
            allow_subnormal=False,
        ),
    ),
    window=st.integers(min_value=2, max_value=12),
    scale=st.floats(min_value=0.5, max_value=10.0, allow_nan=False, allow_infinity=False),
    shift=st.floats(min_value=-500.0, max_value=500.0, allow_nan=False, allow_infinity=False),
)
def test_positive_affine_invariance(
    values: np.ndarray,
    window: int,
    scale: float,
    shift: float,
) -> None:
    """Scaling v' = a*v + b (a > 0) must scale mean/std linearly and preserve z-score."""
    df_base = _make_df(values)
    df_aff = _make_df(values * scale + shift)

    with np.errstate(all="raise"):
        out_base = compute_causal_rolling_features(df_base, window=window)
        out_aff = compute_causal_rolling_features(df_aff, window=window)

    FEATURE_TIMESERIES_SCHEMA.validate(out_base)
    FEATURE_TIMESERIES_SCHEMA.validate(out_aff)

    np.testing.assert_allclose(
        out_aff["rolling_mean"].to_numpy(),
        out_base["rolling_mean"].to_numpy() * scale + shift,
        rtol=1e-7,
        atol=1e-7,
    )
    np.testing.assert_allclose(
        out_aff["rolling_std"].to_numpy(),
        out_base["rolling_std"].to_numpy() * scale,
        rtol=1e-7,
        atol=1e-7,
    )
    # Where std is clearly above epsilon in both, z-scores must match
    base_std = out_base["rolling_std"].to_numpy()
    non_degenerate = base_std > 1e-6
    if np.any(non_degenerate):
        np.testing.assert_allclose(
            out_aff["zscore"].to_numpy()[non_degenerate],
            out_base["zscore"].to_numpy()[non_degenerate],
            rtol=1e-6,
            atol=1e-6,
        )


def test_constant_and_boundary_cases() -> None:
    const_df = _make_df(np.full(10, 42.0, dtype=np.float64))
    with np.errstate(all="raise"):
        out, mat = run_verified_feature_batch(const_df, window=5)
    assert np.all(out["rolling_std"].to_numpy() == 0.0)
    assert np.all(out["zscore"].to_numpy() == 0.0)
    assert mat.shape == (10, 3)

    # Empty DataFrame edge case
    empty_df = pd.DataFrame(
        {
            "timestamp": np.array([], dtype=np.int64),
            "value": np.array([], dtype=np.float64),
        }
    )
    out_empty, mat_empty = run_verified_feature_batch(empty_df, window=3)
    assert len(out_empty) == 0
    assert mat_empty.shape == (0, 3)


def test_contract_rejects_bad_inputs() -> None:
    # 1. Invalid window
    good_df = _make_df(np.array([1.0, 2.0, 3.0], dtype=np.float64))
    with pytest.raises(InvalidWindowError):
        run_verified_feature_batch(good_df, window=0)

    # 2. NaN rejected by Pandera schema
    nan_df = _make_df(np.array([1.0, np.nan, 3.0], dtype=np.float64))
    with pytest.raises(pandera.errors.SchemaError):
        run_verified_feature_batch(nan_df, window=2)

    # 3. Non-monotonic timestamps rejected by Pandera schema
    bad_ts_df = pd.DataFrame(
        {
            "timestamp": np.array([10, 5, 20], dtype=np.int64),
            "value": np.array([1.0, 2.0, 3.0], dtype=np.float64),
        }
    )
    with pytest.raises(pandera.errors.SchemaError):
        run_verified_feature_batch(bad_ts_df, window=2)

    # 4. Extra column rejected by strict=True
    extra_col_df = good_df.assign(sneaky=1)
    with pytest.raises((pandera.errors.SchemaError, pandera.errors.SchemaErrors)):
        run_verified_feature_batch(extra_col_df, window=2)

    # 5. Shape matrix conversion sanity
    assert to_feature_matrix(compute_causal_rolling_features(good_df, window=2)).shape == (3, 3)
