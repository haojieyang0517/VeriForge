"""Immutable Data & Tensor Contracts for Domain 2: Causal Time-Series Pipeline.

TRUSTED ZONE (Read-Only for AI).
Combines:
- Pandera DataFrameSchema for tabular columns, dtypes, monotonicity, finiteness.
- jaxtyping + beartype for symbolic tensor shape/dtype enforcement at runtime.
- Explicit declared exception hierarchy.
"""

from __future__ import annotations

import numpy as np
import pandera.pandas as pa
from jaxtyping import Float
from pandera.api.pandas.model_config import BaseConfig

FeatureMatrix = Float[np.ndarray, "rows 3"]


class DataContractError(Exception):
    """Base error for Domain 2 data contract violations."""


class InvalidWindowError(DataContractError):
    """Raised when rolling window size is not a positive integer."""


def _all_finite(series: pa.typing.Series[float]) -> bool:
    arr = series.to_numpy(dtype=np.float64, copy=False)
    return bool(np.all(np.isfinite(arr)))


def _strictly_increasing(series: pa.typing.Series[int]) -> bool:
    arr = series.to_numpy(dtype=np.int64, copy=False)
    if arr.size <= 1:
        return True
    return bool(np.all(arr[1:] > arr[:-1]))


class _StrictTabularConfig(BaseConfig):
    strict = True
    coerce = False


class RawTimeseriesModel(pa.DataFrameModel):
    """Typed Pandera DataFrameModel for static & runtime tabular contract anchoring."""

    timestamp: pa.typing.Series[np.int64] = pa.Field(nullable=False, unique=True)
    value: pa.typing.Series[np.float64] = pa.Field(nullable=False)

    Config = _StrictTabularConfig


class FeatureTimeseriesModel(pa.DataFrameModel):
    """Typed Pandera DataFrameModel for validated causal feature outputs."""

    timestamp: pa.typing.Series[np.int64] = pa.Field(nullable=False, unique=True)
    value: pa.typing.Series[np.float64] = pa.Field(nullable=False)
    rolling_mean: pa.typing.Series[np.float64] = pa.Field(nullable=False)
    rolling_std: pa.typing.Series[np.float64] = pa.Field(nullable=False, ge=0.0)
    zscore: pa.typing.Series[np.float64] = pa.Field(nullable=False)

    Config = _StrictTabularConfig


RAW_TIMESERIES_SCHEMA = pa.DataFrameSchema(
    columns={
        "timestamp": pa.Column(
            np.int64,
            nullable=False,
            unique=True,
            checks=pa.Check(_strictly_increasing, name="strictly_increasing_timestamp"),
        ),
        "value": pa.Column(
            np.float64,
            nullable=False,
            checks=pa.Check(_all_finite, name="finite_values"),
        ),
    },
    strict=True,
    coerce=False,
)

FEATURE_TIMESERIES_SCHEMA = pa.DataFrameSchema(
    columns={
        "timestamp": pa.Column(
            np.int64,
            nullable=False,
            unique=True,
            checks=pa.Check(_strictly_increasing, name="strictly_increasing_timestamp"),
        ),
        "value": pa.Column(
            np.float64,
            nullable=False,
            checks=pa.Check(_all_finite, name="finite_value"),
        ),
        "rolling_mean": pa.Column(
            np.float64,
            nullable=False,
            checks=pa.Check(_all_finite, name="finite_rolling_mean"),
        ),
        "rolling_std": pa.Column(
            np.float64,
            nullable=False,
            checks=[
                pa.Check(_all_finite, name="finite_rolling_std"),
                pa.Check.greater_than_or_equal_to(0.0),
            ],
        ),
        "zscore": pa.Column(
            np.float64,
            nullable=False,
            checks=pa.Check(_all_finite, name="finite_zscore"),
        ),
    },
    strict=True,
    coerce=False,
)
