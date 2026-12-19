"""Independent small-sample exhaustive tests for both case-deletion axes."""

import json
from itertools import combinations
from pathlib import Path
from statistics import mean, median

import pytest

from transfer.frontier import frontier, refits
from transfer.replay import ratios

BASE = Path(__file__).resolve().parents[1]


def subsets(seq, start):
    for size in range(start, len(seq) + 1):
        yield from combinations(seq, size)


def test_every_reachable_median_for_16_people():
    values = [v[0] for v in ratios()]
    expected = set()
    for n in range(16, 0, -1):
        expected.update(1 / median(s) for s in combinations(values, n))
        assert refits(values, n) == sorted(expected)


def test_optimised_bound_matches_joint_brute_force_with_ties_and_zero_readings():
    values = [0.8, 0.25, 0.35, 0.8, 1.45, 2]
    target = [(3, 4), (0, 7), (3, 4), (2, 4), (7, 3)]
    for n in range(1, 7):
        bounds = frontier(target, refits(values, n))
        for k in range(1, 6):
            expected = min(
                mean(abs(x / median(s) - y) - abs(x - y) for x, y in t)
                for s in subsets(values, n)
                for t in subsets(target, k)
            )
            assert bounds[len(target) - k] == pytest.approx(expected)


def test_invalid_panels_fail_closed():
    with pytest.raises(ValueError):
        refits([0, 1], 1)
    with pytest.raises(ValueError):
        refits([1, 2], 0)
    with pytest.raises(ValueError):
        frontier([(float("nan"), 4)], [1])


def test_frontier_agrees_with_original_errors_and_display():
    report = json.loads((BASE / "transfer/frontier.json").read_text())
    original = json.loads((BASE / "transfer/results.json").read_text())
    html = (BASE / "showcase/transfer.html").read_text().split('id="case-deletion"')[1]
    for key in ("source_sha256", "target_sha256"):
        assert report[key] == original[key]
    rows = report["source_budgets"]
    assert [r["max_removed"] for r in rows] == list(range(16))
    for result in original["rows"]:
        d = result["device"]
        raw, corrected = result["mae"][:2]
        assert rows[0]["matched"][d]["curve"][0] == pytest.approx(corrected - raw, abs=2e-5)
        assert f"+{rows[8]['matched'][d]['curve'][10]:.2f}" in html
        for label in ["matched", "available"]:
            prev = None
            for row in rows:
                values = row[label][d]
                curve = values["curve"]
                assert len(curve) == values["target_n"]
                assert sorted(curve, reverse=True) == curve
                if prev is not None:
                    assert all(x <= y for x, y in zip(curve, prev, strict=True))
                prev = curve
    assert rows[8]["matched"]["Fitbit"]["first_win_after_removing"] == 18
    assert rows[8]["matched"]["Fitbit"]["curve"][17] > 0
    assert rows[8]["matched"]["Fitbit"]["curve"][18] < 0
