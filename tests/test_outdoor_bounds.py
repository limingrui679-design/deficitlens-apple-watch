"""Independent tests using known directions, repeated observations and missing riders."""

from itertools import product
from statistics import mean

import pytest

from transfer.outdoors import ROUNDING, bounds, floor_delta


def test_extrema_allow_different_signs_for_each_rider():
    c = 4.25614
    errors = [0, 4.32, 21, 83, 100]
    scores = [
        mean(abs(c * (100 + s * e) - 100) for s, e in zip(signs, errors, strict=True))
        for signs in product([-1, 1], repeat=len(errors))
    ]
    lower, upper = zip(*(bounds(e, c) for e in errors), strict=True)
    assert (min(scores), max(scores)) == pytest.approx((mean(lower), mean(upper)))


def test_aggregated_absolute_error_does_not_need_a_common_sign():
    for c in [1.0, 1.3, 4.25614]:
        for ratios in product([0, 0.01, 0.6, 1, 1.2, 2.4], repeat=3):
            lo, hi = bounds(mean(abs(x - 1) * 100 for x in ratios), c)
            actual = mean(100 * abs(c * x - 1) for x in ratios)
            assert lo - 1e-9 <= actual <= hi + 1e-9


def test_exact_rounded_bound_matches_explicit_search_and_worst_missing_value():
    c = 2.0
    values = [0.0, 49.9999, 73.2]
    options = []
    for e in values:
        options.append(
            [
                abs(c * (100 + sign * m) - 100) - m
                for m in (max(0, e - ROUNDING), e + ROUNDING, 50)
                if abs(m - e) <= ROUNDING + 1e-9
                for sign in (-1, 1)
            ]
        )
    options.append([abs(c * x - 100) - abs(x - 100) for x in range(301)])
    assert floor_delta(values, c, 1) == pytest.approx(min(mean(v) for v in product(*options)))


@pytest.mark.parametrize(("e", "c"), [(-1, 2), (float("nan"), 1), (1, 0), (0, float("inf"))])
def test_invalid(e, c):
    with pytest.raises(ValueError):
        floor_delta([e], c)
