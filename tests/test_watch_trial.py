from itertools import combinations, product

import pytest

from transfer.check_trial import count_lower
from transfer.trial import assignment, mean6, subset_count, switch


def test_null_rank_including_ties():
    for n in range(1, 6):
        for d in product((-2, 0, 1), repeat=n):
            for k in range(n + 1):
                all_sums = list(map(sum, combinations(d, k)))
                for limit in set(all_sums) | {-1, 0, 1}:
                    expected = sum(v <= limit for v in all_sums)
                    assert expected == count_lower(d, k, limit) == subset_count(d, k, limit)


def test_anchor_margin():
    assert not switch((5000, 0), 5)
    assert switch((5001, 0), 5)
    assert not switch((None, 0), 0)
    with pytest.raises(ValueError):
        mean6([])


def test_unobserved_default_cancels():
    a = "overground_walk"
    b = "overground_run"
    c = "realworld_walk"
    d = "overground_bike"
    rows = [{a: (30000, 0), b: (0, 1000), c: (3000, 1000), d: (None, 1000)}, {b: (0, 99999)}]
    r = assignment(rows, a, 0)
    assert (r["switched"], r["anchors"], r["scored"]) == (1, 1, 3)
    assert r["delta"] == -0.25
    assert r["missing_switched"] == [1, 0]
    assert r["full_schedule"][0] == {"cap": 50, "low": -8.333333, "high": 0.0}
    rows[0][a] = (99999, 0)
    assert assignment(rows, a, 0) == r
    rows[0][b] = (20000, 0)
    changed = assignment(rows, a, 0)
    assert changed["delta"] != r["delta"] and changed["switched"] == r["switched"]


def test_aggregate_invariance():
    data = [
        {"overground_run": (1000, 2000), "overground_walk": p} for p in [(1, 2), (0, 2), (9, 2)]
    ]
    assert assignment(data, "overground_walk", 0) == assignment(data[::-1], "overground_walk", 0)
