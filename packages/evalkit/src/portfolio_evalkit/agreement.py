"""Agreement statistics for judge calibration: kappa, position bias, verbosity correlation.

Formulas follow Cohen (1960) and Cohen (1968, weighted kappa); unit tests check them against
hand-computed values.
"""

from __future__ import annotations

import math
import random
from collections import Counter
from collections.abc import Hashable, Sequence
from typing import Literal


def cohen_kappa(a: Sequence[Hashable], b: Sequence[Hashable]) -> float:
    """Cohen's kappa for two raters over the same items (nominal labels)."""
    if len(a) != len(b) or not a:
        raise ValueError("need two equally long, non-empty rating lists")
    n = len(a)
    observed = sum(x == y for x, y in zip(a, b, strict=True)) / n
    ca, cb = Counter(a), Counter(b)
    expected = sum(ca[k] * cb[k] for k in ca.keys() | cb.keys()) / (n * n)
    if expected == 1:
        return 1.0  # both raters used one identical label throughout
    return (observed - expected) / (1 - expected)


def weighted_kappa(
    a: Sequence[int],
    b: Sequence[int],
    categories: Sequence[int],
    weights: Literal["linear", "quadratic"] = "quadratic",
) -> float:
    """Weighted kappa for ordinal ratings (e.g. 1-5 rubric scores)."""
    if len(a) != len(b) or not a:
        raise ValueError("need two equally long, non-empty rating lists")
    index = {c: i for i, c in enumerate(categories)}
    if any(x not in index for x in (*a, *b)):
        raise ValueError("rating outside the given categories")
    k, n = len(categories), len(a)
    span = max(k - 1, 1)

    def w(i: int, j: int) -> float:
        d = abs(i - j) / span
        return d * d if weights == "quadratic" else d

    obs = [[0.0] * k for _ in range(k)]
    for x, y in zip(a, b, strict=True):
        obs[index[x]][index[y]] += 1 / n
    row = [sum(r) for r in obs]
    col = [sum(obs[i][j] for i in range(k)) for j in range(k)]
    num = sum(w(i, j) * obs[i][j] for i in range(k) for j in range(k))
    den = sum(w(i, j) * row[i] * col[j] for i in range(k) for j in range(k))
    if den == 0:
        return 1.0
    return 1 - num / den


Preference = Literal["first", "second", "tie"]
_SWAP: dict[str, str] = {"first": "second", "second": "first", "tie": "tie"}


def position_bias_rate(pairs: Sequence[tuple[Preference, Preference]]) -> float:
    """Share of pairwise judgements whose verdict changes when the two answers swap places.

    Each pair is (verdict with order A,B; verdict with order B,A). Consistent means the second
    verdict is the mirror of the first ("first" ↔ "second", "tie" stays "tie").
    """
    if not pairs:
        raise ValueError("no pairs")
    return sum(ba != _SWAP[ab] for ab, ba in pairs) / len(pairs)


def pearson(x: Sequence[float], y: Sequence[float]) -> float:
    """Pearson correlation (used for judge score vs answer length: verbosity bias)."""
    if len(x) != len(y) or len(x) < 2:
        raise ValueError("need two equally long sequences of at least 2 values")
    mx, my = sum(x) / len(x), sum(y) / len(y)
    sxy = sum((p - mx) * (q - my) for p, q in zip(x, y, strict=True))
    sxx = sum((p - mx) ** 2 for p in x)
    syy = sum((q - my) ** 2 for q in y)
    if sxx == 0 or syy == 0:
        return math.nan  # undefined for a constant series; callers must not read it as 0
    return sxy / math.sqrt(sxx * syy)


def kappa_bootstrap_ci(
    a: Sequence[Hashable],
    b: Sequence[Hashable],
    *,
    confidence: float = 0.95,
    resamples: int = 2000,
    seed: int = 0,
) -> tuple[float, float]:
    """Percentile bootstrap interval for Cohen's kappa, resampling items (deterministic)."""
    if len(a) != len(b) or not a:
        raise ValueError("need two equally long, non-empty rating lists")
    rng = random.Random(seed)  # noqa: S311 - statistics, not security
    n = len(a)
    stats = []
    for _ in range(resamples):
        idx = [rng.randrange(n) for _ in range(n)]
        stats.append(cohen_kappa([a[i] for i in idx], [b[i] for i in idx]))
    stats.sort()
    alpha = (1 - confidence) / 2
    return stats[int(alpha * (resamples - 1))], stats[int((1 - alpha) * (resamples - 1))]
