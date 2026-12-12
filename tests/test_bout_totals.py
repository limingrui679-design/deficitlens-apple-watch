from datetime import datetime, timedelta

import pytest

from scripts.bout_totals import MODELS, integrate


def record(second: int, activity: str, person: str = "A") -> dict[str, str]:
    t = datetime(2021, 1, 1) + timedelta(seconds=second)
    return {
        **dict.fromkeys(MODELS, "2"),
        "participant_id": person,
        "activity": activity,
        "window_start": t.isoformat(),
    }


def test_phase_boundary_gap_and_person_change_are_not_integrated():
    rows = [
        record(0, "rest"),
        record(30, "rest"),
        record(55, "ride"),
        record(85, "ride"),
        record(200, "ride"),
        record(0, "rest", "B"),
    ]
    bouts = integrate(list(reversed(rows)))
    assert [(r["activity"], r["windows"], r["y_true"]) for r in bouts] == [
        ("rest", 1, 1.0),
        ("ride", 1, 1.0),
    ]


def test_overlapping_windows_in_one_phase_raise():
    with pytest.raises(ValueError):
        integrate([record(0, "ride"), record(20, "ride")])
