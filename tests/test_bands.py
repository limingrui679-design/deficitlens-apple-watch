"""Independent combinatorial checks, source-free tests and a no-leakage test."""

import itertools
import json
import math

import pytest

from transfer.bands import ARMS, DEST, evaluate, rank_support, scores, summarize


def test_exact_joint_chance_by_placement_of_test_ranks():
    for n in range(1, 11):
        for future in range(1, 4):
            placements = list(itertools.combinations(range(n + future), future))
            for k in range(1, n + 1):
                # Merge labeled positions and scan to the kth calibration observation.
                def covered(test, order=k, count=n + future):
                    train = [i for i in range(count) if i not in test]
                    return max(test) < train[order - 1]

                assert rank_support(n, future, k) == sum(map(covered, placements)) / len(placements)
    with pytest.raises(ValueError):
        rank_support(8, 2, 9)


def test_changing_test_outcomes_cannot_change_cutoff_or_width():
    pool = [(scores([i], [0], False), scores([i], [0], False)) for i in range(10)]
    original = evaluate(pool, (1, 2), 8)
    for i in (1, 2):
        pool[i] = (scores([1000], [0], False), scores([1000], [0], False))
    new = evaluate(pool, (1, 2), 8)
    assert new["cutoff"] == original["cutoff"] == 9
    assert new["width"] == original["width"] == 9
    assert new["people"] == 0 and original["people"] == 2
    for pair, k in [((1, 1), 1), ((1, 11), 2), ((1, 2), 9)]:
        with pytest.raises(ValueError):
            evaluate(pool, pair, k)
    with pytest.raises(ValueError):
        scores([math.nan], [0], True)


def test_ties_keep_boundary_values_and_sensor_shift_can_break_symmetry():
    a = scores([2, 8], [2, 2], True)
    b = scores([2, 9], [2, 2], True)
    ties = summarize([(a, a)] * 10, 1)
    shift = summarize([(a, b)] * 10, 8)
    assert ties["both"] == 45 and ties["last"]["width"] == 8
    assert shift["both"] == 0 and shift["last"]["hits"] == 2
    with pytest.raises(ValueError):
        summarize([], 1)


def test_all_replay_results_follow_rank_and_width_constraints():
    data = json.loads(DEST.read_bytes())
    assert data["order90"] == 9 and data["calibration_windows"] == 335
    for arms in data["results"].values():
        assert set(arms) == set(ARMS)
        for name, ranks in arms.items():
            assert len(ranks) == 8
            ordered = [ranks[str(i)] for i in range(1, 9)]
            for record in ordered:
                assert record["pairs"] == 45 and record["windows"] == 449 * 9
                assert record["last"]["windows"] == 114
                assert (
                    record["width_range"][0] - 1e-6
                    <= record["width"]
                    <= record["width_range"][1] + 1e-6
                )
            for key in ("width", "hits", "people", "cutoff"):
                seq = [r["last"][key] for r in ordered]
                assert seq == sorted(seq)
            if name != "switch":
                for k, record in enumerate(ordered, 1):
                    assert record["both"] >= k * (k + 1) // 2
                    assert record["individuals"] >= 10 * k
    assert data["results"]["constant"]["apple"]["8"]["last"]["hits"] == 109
