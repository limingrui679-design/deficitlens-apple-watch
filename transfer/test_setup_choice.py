"""Direct subset enumeration, grouped weights and an isolation test."""

from itertools import combinations

import numpy as np
import pytest

from transfer import setup_choice as sc


def test_reversals():
    values = np.array([4.0, -9.0, 5.0, 0.0, -1.0, 2.0])
    dp = sc.dynamic(9.0, values)
    for k in range(len(values) + 1):
        best = max(9 + sum(s) for m in range(k + 1) for s in combinations(values, m))
        assert sc.upper(9.0, values, k) == best == dp[k]


def test_excluding_wearer_before_choice():
    people = np.repeat(np.arange(6), 4)
    groups = np.tile(np.arange(4), 6)
    loss = np.tile(np.array([[1.0, 2.0], [8.0, 2.0], [3.0, 7.0], [9.0, 0.0]]), (6, 1))
    _, ref = sc.route(people, groups, loss)
    loss[:4, :] = np.array([[1000, 0], [0, 1000], [1000, 0], [0, 1000]])
    _, altered = sc.route(people, groups, loss)
    for budget in sc.BUDGETS:
        assert ref[budget][0] == altered[budget][0] == (0, 1, 0, 1)
    with pytest.raises(ValueError):
        sc.choose(people[:2], groups[:2], loss[:2])


def test_unequal_support():
    person = np.array([0, 1, 1, 1])
    assert np.allclose(sc.trial_weights(person), [0.5, 1 / 6, 1 / 6, 1 / 6])
    loss = np.array([[1.0, 3.0], [2.0, 3.0], [2.0, 3.0], [2.0, 3.0]])
    r = sc.describe(person, loss, np.zeros(4, dtype=int), [(0, 0, 0, 0)] * 2)
    assert r["mae_w"] == 1.5
    assert r["first_reversal_count"] == 4 and r["first_wearer_count"] == 2
    assert r["random_count_at_break_even"] == 4
