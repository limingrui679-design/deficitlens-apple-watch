"""Exhaustive small-cohort tests for participant-level laboratory transfer."""

import json
from itertools import combinations
from statistics import mean

import pytest

from transfer.field_choice import OUT, TASKS, choices, local, milli


@pytest.mark.parametrize("default", [False, True])
def test_exact_tie_and_held_out_counts(default):
    other = (-7, -3, -3, 0, 3, 7, 9)
    focal = 3
    budgets = tuple(range(8))
    value = choices(other, focal, default, False, budgets)

    def apple(total):
        return total > 0 or (total == 0 and default)

    for m in budgets:
        direct = [
            sum(apple(sum(c) + slack) for c in combinations(other, m)) for slack in (-m, 0, m)
        ]
        leak = sum(apple(sum(c) + focal) for c in combinations(other, m - 1)) if m else 0
        assert value[m] == (*direct, leak)


@pytest.mark.parametrize("vote", [False, True])
def test_all_activities_travel_together(vote):
    walk, free, run, bike = TASKS
    panel = [
        {walk: (20, 90), bike: (20, 40), run: (96, 61)},
        {walk: (21, 12), free: (17, 67)},
        {run: (80, 15), bike: (21, 28), walk: (10, 15), free: (5, 30)},
        {walk: (30, 17), run: (19, 34)},
        {free: (46, 13), bike: (47, 25), run: (9, 44)},
    ]
    lab = {
        "tasks": {
            name: {"choice": "Fitbit" if name == "Jogging" else "Apple"} for name in TASKS.values()
        }
    }
    fast = local(panel, lab, vote, tuple(range(len(panel))))
    for n, row in enumerate(fast):
        signed = []
        apparent = []
        for selected in combinations(range(len(panel)), n):
            policy = {}
            for task in TASKS:
                gaps = [panel[i][task][1] - panel[i][task][0] for i in selected if task in panel[i]]
                total = sum(1 if v > 0 else -1 for v in gaps) if vote else sum(gaps)
                policy[task] = int(total < 0 or (total == 0 and task == run))
            scores = [
                mean(pair[policy[task]] for task, pair in person.items()) / 1000 for person in panel
            ]
            signed.append(mean(v for i, v in enumerate(scores) if i not in selected))
            if n:
                apparent.append(mean(scores[i] for i in selected))
        assert row["held_out"] == pytest.approx(mean(signed), abs=0.00000051)
        if n:
            assert row["apparent"] == pytest.approx(mean(apparent), abs=0.00000051)
        else:
            assert row["apparent"] is None


def test_malformed_and_ineligible_inputs():
    for value in [-1, float("inf"), 0.00002]:
        with pytest.raises(ValueError):
            milli(value)
    with pytest.raises(ValueError, match="outside"):
        choices((5, 4), 2, True, False, (3,))


def test_release_units_and_no_reference_budget():
    x = json.loads(OUT.read_text(encoding="utf-8"))
    assert x["all"]["people"] == 30 and x["all"]["pairs"] == 109
    assert x["complete"]["people"] == 19 and x["complete"]["pairs"] == 76
    for cohort in [x["all"], x["complete"]]:
        for rule in ["majority", "mean"]:
            assert cohort[rule][0]["held_out"] == cohort["fixed"]["lab_activity"]
            for point in cohort[rule]:
                lo, hi = point["rounding_envelope"]
                assert lo <= point["held_out"] <= hi
