"""Finite counterexamples and independent enumeration without participant data."""

import json
from itertools import product

import numpy as np
import pandas as pd
import pytest

from transfer import minute as m
from transfer import split_envelope as se


@pytest.mark.parametrize("slope", [-0.5, 0.0, 0.5, 1.0])
def test_exhaustive_piecewise_oracle(slope):
    # The test function's jumps, clipping and target crossings are all multiples of 1/8.
    # Enumerate the lattice and both one-sided limits directly without using any solver cuts.
    costs = list(product((0.0, 1.0, 2.0, 4.0), (0.0, 0.25, 1.0, 2.0), (0.0, 0.5, 1.5)))
    sums, ref1, ref2 = np.array(costs).T
    y = np.column_stack([ref1, ref2])
    cuts = np.array([1 / 8, 3 / 8, 9 / 8])

    def direct(index, left, right):
        p = slope * left + 0.5 - (left > 0.125) * 1.25 + (left > 0.375) * 2.0
        q = slope * right - 0.25 + (right > 0.375) * 0.5 + (right > 1.125) * 1.25
        return np.column_stack([p, q])

    low, high, _, gap = se.solve(sums, y, cuts, slope, direct)
    assert gap < se.TOL
    for i, (total, a, b) in enumerate(costs):
        losses = []
        for index in range(int(8 * total) + 1):
            for offset in (-1e-10, 0, 1e-10):
                x = index / 8 + offset
                if not 0 <= x <= total:
                    continue
                z = total - x
                left = slope * x + (0.5 if x <= 0.125 else (-0.75 if x <= 0.375 else 1.25))
                right = slope * z + (-0.25 if z <= 0.375 else (0.25 if z <= 1.125 else 1.5))
                losses.append((abs(max(0, left) - a) + abs(max(0, right) - b)) / 2)
        assert low[i] == pytest.approx(min(losses), abs=1e-9)
        assert high[i] == pytest.approx(max(losses), abs=1e-9)


def test_binary32_thresholds_use_rounding_cells():
    raw = np.array([0.03, 0.99, 1.0, 1.5, 1.50000008, 18.123456])
    cuts = se.tree_cuts(raw)
    assert np.all(np.nextafter(cuts, -np.inf).astype(np.float32).astype(float) <= raw)
    assert np.all(np.nextafter(cuts, np.inf).astype(np.float32).astype(float) > raw)


@pytest.mark.parametrize(
    "total, cuts",
    [(-1, []), (1, [1]), (2, [1]), (1, [0.25, 0.75]), (1, [np.nan]), (np.inf, []), (1, [0.0])],
)
def test_axis_fail_closed(total, cuts):
    with pytest.raises(ValueError):
        se.partition([total], cuts)


def test_witness_rejects_missing_splits():
    def unreported_step(index, left, right):
        return np.column_stack([left + (left > 0.75), right])

    with pytest.raises(ValueError, match="interior witness"):
        se.solve([1.0], [[0.0, 1.0]], [], 1.0, unreported_step)


def test_real_stack_encloses_independent_predictions():
    # Build a new stack from toy features, predict the full grid directly with sklearn.
    rng = np.random.default_rng(920)
    train = pd.DataFrame(rng.uniform(0, 3, (144, len(m.FEATURES))), columns=m.FEATURES)
    train["sex"] = np.tile(["M", "F"], 72)
    train["activity_family"] = np.tile(["rest", "running", "cycling"], 48)
    train[m.TARGET] = np.abs(0.3 + 2 * np.sin(train[m.ENERGY] * 4))
    train[m.ID] = np.repeat(np.arange(6), 24)
    model = m.fit_model(train, m.load_settings(m.ROOT / "configs/default.yml"))
    frame = train.iloc[:6].copy()
    y = frame[m.TARGET].to_numpy().reshape(-1, 2)
    sums = np.array([0.0, 1.8, 4.1])
    cuts, slope, et, hgb = se.geometry(model)
    assert et > 0 and hgb > 0
    low, high, _, _ = se.solve(sums, y, cuts, slope, se.oracle(model, frame))
    probe = np.linspace(0, 1, 2001)
    for k, s in enumerate(sums):
        grid = frame.iloc[2 * k + np.tile([0, 1], len(probe))][m.FEATURES].copy()
        grid[m.ENERGY] = np.column_stack([probe * s, s - probe * s]).ravel()
        loss = np.abs(model.predict(grid).reshape(-1, 2) - y[k]).mean(axis=1)
        assert low[k] <= loss.min() + se.TOL
        assert high[k] >= loss.max() - se.TOL
        assert low[k] >= loss.min() - 0.01
        assert high[k] <= loss.max() + 0.01


def test_published_comparisons_have_common_support_and_ambiguous_sign():
    report = json.loads(se.REPORT.read_bytes())
    published = json.loads(m.CHECK.read_bytes())["halves"]
    assert report["source_md5"] == m.DIGEST
    assert report["train_halves"] == 292
    assert report["test_halves"] == published["rows"]
    assert report["zero_minutes"] == 56
    assert report["witness_tolerance"] == se.TOL
    assert set(report["panels"]) == {"reported", "original_mask"}
    for panel in report["panels"].values():
        assert panel["people"] == published["people"]
        assert panel["dates"] == published["dates"]
        assert panel["rows"] * 2 == published["rows"]
        assert panel["witness_within_tolerance"]
        vals = panel["mae"]
        assert vals["apple"] == published["mae"]["apple"]
        assert 0 < vals["lower"] < vals["equal"] < vals["apple"] < vals["upper"]
        assert panel["vs_apple"]["lower"]["omit_date"][1] < 0
        assert panel["vs_apple"]["upper"]["omit_date"][0] > 0
