"""Agreement statistics against hand-computed values (P2-12 acceptance, built in Phase 0)."""

from __future__ import annotations

import math

import pytest
from portfolio_evalkit import (
    cohen_kappa,
    kappa_bootstrap_ci,
    pearson,
    position_bias_rate,
    weighted_kappa,
)

# 2x2 table: both yes 20, A yes/B no 5, A no/B yes 10, both no 15 (n = 50).
# p_o = 35/50 = 0.7; p_e = 0.5*0.6 + 0.5*0.4 = 0.5; kappa = (0.7 - 0.5) / 0.5 = 0.4.
A = ["y"] * 20 + ["y"] * 5 + ["n"] * 10 + ["n"] * 15
B = ["y"] * 20 + ["n"] * 5 + ["y"] * 10 + ["n"] * 15


def test_cohen_kappa_textbook_table() -> None:
    assert cohen_kappa(A, B) == pytest.approx(0.4)


def test_cohen_kappa_edges() -> None:
    assert cohen_kappa(["a", "b"], ["a", "b"]) == pytest.approx(1.0)
    assert cohen_kappa(["a", "a"], ["a", "a"]) == 1.0
    assert cohen_kappa(["a", "b"], ["b", "a"]) == pytest.approx(-1.0)
    with pytest.raises(ValueError, match="equally long"):
        cohen_kappa(["a"], [])


def test_weighted_kappa_hand_computed() -> None:
    # Reversed ratings on 1..3: observed weighted disagreement 2/3, expected 1/3 (quadratic)
    # or 4/9 (linear) → kappa -1 and -0.5.
    assert weighted_kappa([1, 2, 3], [3, 2, 1], [1, 2, 3]) == pytest.approx(-1.0)
    assert weighted_kappa([1, 2, 3], [3, 2, 1], [1, 2, 3], "linear") == pytest.approx(-0.5)
    assert weighted_kappa([1, 2, 5], [1, 2, 5], [1, 2, 3, 4, 5]) == pytest.approx(1.0)


def test_weighted_kappa_penalises_far_misses_more() -> None:
    near = weighted_kappa([1, 2, 3, 4, 5], [2, 2, 3, 4, 5], [1, 2, 3, 4, 5])
    far = weighted_kappa([1, 2, 3, 4, 5], [5, 2, 3, 4, 5], [1, 2, 3, 4, 5])
    assert near > far


def test_weighted_kappa_rejects_unknown_category() -> None:
    with pytest.raises(ValueError, match="outside"):
        weighted_kappa([1, 6], [1, 2], [1, 2, 3, 4, 5])


def test_position_bias_rate() -> None:
    pairs = [("first", "second"), ("first", "first"), ("tie", "tie"), ("second", "tie")]
    assert position_bias_rate(pairs) == 0.5  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="no pairs"):
        position_bias_rate([])


def test_pearson() -> None:
    assert pearson([1, 2, 3], [2, 4, 6]) == pytest.approx(1.0)
    assert pearson([1, 2, 3], [3, 2, 1]) == pytest.approx(-1.0)
    assert math.isnan(pearson([1, 1, 1], [1, 2, 3]))


def test_kappa_bootstrap_ci_brackets_and_is_deterministic() -> None:
    lo, hi = kappa_bootstrap_ci(A, B, resamples=500)
    assert lo < 0.4 < hi
    assert (lo, hi) == kappa_bootstrap_ci(A, B, resamples=500)
