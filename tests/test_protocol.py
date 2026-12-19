import json
from fractions import Fraction as F

import numpy as np
import pytest

from transfer.protocol import HERE, aligned_draws, contributions, crossing


def test_ties_and_non_disjoint_participants():
    y = np.array([1, 1, 2, 3, 4, 5])
    group = np.array([0, 0, 0, 1, 1, 1])
    p = np.stack((y, -y, np.zeros(6)), axis=-1)[:, None, :]
    result, count = contributions(p, y, group)
    assert count.tolist() == [5, 9, 2, 3, 14]
    np.testing.assert_array_equal(result[:, 0, 0], 2 * count)
    np.testing.assert_array_equal(result[:, 0, 1], 0)
    np.testing.assert_array_equal(result[:, 0, 2], count)
    with pytest.raises(ValueError, match="No comparable"):
        contributions(p, np.ones_like(y), group)
    with pytest.raises(ValueError, match="align"):
        contributions(p[:-1], y, group)
    with pytest.raises(ValueError, match="Missing"):
        contributions(p, np.array([1, 2, 3, 4, 5, np.nan]), group)


def test_workload_resampling():
    labels = np.array([0, 1, 0, 0, 1])
    draws = aligned_draws(labels)
    assert draws.shape == (4000, 5)
    assert np.all(labels[draws].sum(axis=1) == 2)
    np.testing.assert_array_equal(draws, aligned_draws(labels))


def test_threshold():
    assert crossing(F(1, 420), F(-10, 225)) == "3/59"
    assert crossing(F(0), F(0)) == "all"
    assert crossing(F(1), F(1)) is None
    assert crossing(F(-1), F(-2)) is None


def test_reconciliation():
    data = json.loads((HERE / "protocol.json").read_text())["activities"]
    for task in data.values():
        for row in task.values():
            groups = row["groups"]
            for k in ("mass", "watch", "reference"):
                counts = {g: x["twice_correct"][k] for g, x in groups.items()}
                assert counts["all"] == counts["within"] + counts["between"]
                assert counts["within"] == counts["group_1"] + counts["group_2"]
    cycling = data["Cycling"]["Apple"]
    assert cycling["tie_share"] == "3/59"
    assert cycling["groups"]["within"]["twice_correct"] == {
        "watch": 249,
        "mass": 267,
        "reference": 268,
    }
    assert cycling["groups"]["between"]["twice_correct"] == {
        "watch": 398,
        "mass": 412,
        "reference": 392,
    }
    assert data["Jogging"]["Apple"]["tie_share"] is None
