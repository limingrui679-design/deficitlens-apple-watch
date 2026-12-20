"""Rank boundaries, data alignment and invalid input checks for interval prediction."""

import numpy as np
import pandas as pd
import pytest

from deficitlens.models.conformal import (
    MondrianConformalRegressor,
    calibration_order,
    conformal_quantile,
)


def test_exact_rank_against_integer_rational_grid():
    for n in range(1, 101):
        descending = np.arange(n, 0, -1, dtype=float)
        for percent in range(1, 100):
            # Smallest k with at least the requested fraction on the (n+1)-grid.
            k = calibration_order(n, percent / 100)
            target = (n + 1) * (100 - percent)
            assert (k - 1) * 100 < target <= k * 100
            assert conformal_quantile(descending, percent / 100) == min(k, n)


def fit(frame):
    return MondrianConformalRegressor.fit(
        frame,
        np.arange(len(frame), dtype=float),
        np.zeros(len(frame)),
        alpha=0.70,
        group_column="group",
        cluster_column="person",
        minimum_group_samples=2,
    )


def test_same_radius_at_all_levels_when_one_window_per_person():
    table = pd.DataFrame({"person": range(9), "group": "walk"})
    m = fit(table)
    assert m.simultaneous_order == 3
    assert (
        m.global_radius
        == m.group_radii["walk"]
        == m.simultaneous_radius
        == m.cluster_group_radii["walk"]
        == 2
    )
    with pytest.raises(ValueError, match="one prediction"):
        m.predict_interval(table, np.array([0.0]))
    with pytest.raises(ValueError, match="IDs"):
        fit(table.assign(person=["  ", *range(8)]))


@pytest.mark.parametrize("values", [[0, 1, float("nan")], [np.inf], [[1], [2]]])
def test_do_not_silently_shrink_or_flatten_calibration(values):
    with pytest.raises(ValueError, match="finite"):
        conformal_quantile(np.asarray(values), 0.2)


@pytest.mark.parametrize("bad", [[-1], [[2]], [np.inf], [np.nan]])
def test_predict_interval_requires_physical_inputs(bad):
    table = pd.DataFrame({"person": range(9), "group": "walk"})
    m = fit(table)
    with pytest.raises(ValueError, match="finite nonnegative"):
        m.predict_interval(table, np.asarray(bad))
    with pytest.raises(ValueError, match="finite nonnegative"):
        m.predict_simultaneous_interval(np.asarray(bad))
