"""Independent totals from a rational solve and checks on the transport contract."""

import json
from itertools import combinations

import numpy as np
import pytest

from transfer.rank_bridge import HERE, METHODS, concordance, fit, midranks, predict


def test_reference_and_prediction_ties():
    labels = np.array([2, 2, 3, 5])
    pred = np.array([2, 3, 2, 5], float).reshape(4, 1, 1)
    actual, n = concordance(pred, labels)
    scores = [
        (
            1
            + (int(pred[i, 0, 0] > pred[j, 0, 0]) - int(pred[i, 0, 0] < pred[j, 0, 0]))
            * np.sign(labels[i] - labels[j])
        )
        / 2
        for i, j in combinations(range(4), 2)
        if labels[i] != labels[j]
    ]
    assert n == len(scores) == 5
    assert actual.item() == pytest.approx(np.mean(scores) * 100)
    with pytest.raises(ValueError):
        concordance(pred, np.ones(4))


def test_rank_properties():
    rng = np.random.default_rng(71)
    source = rng.normal(size=(16, 6))
    x = rng.normal(size=(41, 7))
    b = fit(source)
    assert b == fit(source * 2 + 5)
    p = predict(x, b)
    np.testing.assert_allclose(p, predict(np.exp(x), b))
    np.testing.assert_allclose(p[::-1], predict(x[::-1], b))
    np.testing.assert_allclose(
        p[:, :, 2], predict(x.copy() * [1, 1, 1, -1, -1, -1, -1], b)[:, :, 2]
    )
    with pytest.raises(ValueError):
        midranks(np.array([[0.0], [np.nan]]))


def test_paired_matches():
    # Each tuple counts twice the concordant pairs plus prediction ties.
    expected = {
        "Apple": [1079, 1104, 904, 1100, 922],
        "Garmin": [921, 1104, 904, 960, 822],
        "Samsung": [866, 1104, 904, 954, 784],
        "Fitbit": [1052, 1104, 904, 1046, 908],
    }
    results = json.loads((HERE / "rank_results.json").read_bytes())
    assert results["pairs"] == 812 and results["excluded_reference_ties"] == 8
    assert results["double_deletions"] == 16 * 41
    assert results["paired_resamples"] == 2000
    for brand, counts in expected.items():
        rows = results["methods"][brand]
        for k, value in zip(METHODS, counts, strict=True):
            assert rows[k]["concordance"] == round(50 * value / 812, 4)
            assert rows[k]["vs_watch_pp"] == round(50 * (value - counts[0]) / 812, 4)
            assert rows[k]["vs_mass_pp"] == round(50 * (value - counts[1]) / 812, 4)
