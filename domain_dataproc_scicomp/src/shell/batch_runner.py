"""Thin Imperative Shell enforcing Pandera & jaxtyping boundaries around the core."""

from __future__ import annotations

import pandas as pd

from domain_dataproc_scicomp.contracts.timeseries_contract import (
    FEATURE_TIMESERIES_SCHEMA,
    RAW_TIMESERIES_SCHEMA,
    FeatureMatrix,
)
from domain_dataproc_scicomp.src.core.feature_pipeline import (
    compute_causal_rolling_features,
    to_feature_matrix,
)


def run_verified_feature_batch(
    raw_df: pd.DataFrame,
    window: int,
) -> tuple[pd.DataFrame, FeatureMatrix]:
    """Validate input schema, run pure causal core, validate output schema & tensor shape."""
    validated_in = RAW_TIMESERIES_SCHEMA.validate(raw_df)
    features_df = compute_causal_rolling_features(validated_in, window=window)
    validated_out = FEATURE_TIMESERIES_SCHEMA.validate(features_df)
    matrix = to_feature_matrix(validated_out)
    return validated_out, matrix
