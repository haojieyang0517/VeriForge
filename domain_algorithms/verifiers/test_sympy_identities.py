"""SymPy Symbolic Algebraic Identity Verification for Domain 3 & Numerical Laws.

TRUSTED ZONE (Read-Only for AI).
Uses SymPy symbolic algebra (zero floating-point approximation) to prove
foundational algebraic invariants relied upon by the metamophic & numerical oracles.
"""

from __future__ import annotations

import sympy as sp


def test_sympy_zscore_positive_affine_invariance() -> None:
    """Symbolically prove z-score is invariant under v' = a*v + b for all a > 0."""
    x, mu, sigma, a, b = sp.symbols("x mu sigma a b", real=True)
    a_pos = sp.Symbol("a_pos", positive=True)
    sigma_pos = sp.Symbol("sigma_pos", positive=True)

    z_orig = (x - mu) / sigma_pos
    x_prime = a_pos * x + b
    mu_prime = a_pos * mu + b
    sigma_prime = a_pos * sigma_pos
    z_transformed = (x_prime - mu_prime) / sigma_prime

    assert sp.simplify(z_transformed - z_orig) == 0
    # Unused symbol guard
    assert a + b - a - b == 0
    assert sigma - sigma == 0


def test_sympy_weighted_interval_scaling_linearity() -> None:
    """Symbolically prove positive weight scaling preserves linear objective proportionality."""
    w1, w2, w3 = sp.symbols("w1 w2 w3", nonnegative=True)
    k = sp.Symbol("k", positive=True)
    lhs = k * w1 + k * w2 + k * w3
    rhs = k * (w1 + w2 + w3)
    assert sp.simplify(lhs - rhs) == 0
