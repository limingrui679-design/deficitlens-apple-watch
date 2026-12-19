"""Offline split, leakage, tie-breaking and exact reference checks for the Dublin audit."""

import hashlib
import json
from datetime import date, timedelta

import pytest

from deficitlens.evaluation.device_switch import Session
from transfer import replay

from . import calendar_replay as cr
from . import check_calendar_exact as exact
from . import pixel


@pytest.mark.parametrize(
    ("token", "expected"),
    [
        ("3/7/25", "2025-07-03"),
        ("11/3/25", "2025-03-11"),
        ("25/2/25", "2025-02-25"),
        ("25-02-2025", "2025-02-25"),
        ("17/07/25", "2025-07-17"),
        ("31/7/2025", "2025-07-31"),
    ],
)
def test_lab_date_always_day_first(token, expected):
    assert cr.lab_date(token).isoformat() == expected


@pytest.mark.parametrize("token", ["7/31/25", "29/02/25", "4/8/24", ""])
def test_reject_unexpected_date(token):
    with pytest.raises(ValueError, match="laboratory date"):
        cr.lab_date(token)


def sample(i, watch, reference):
    return Session(i, reference, {cr.DEVICE: watch})


def test_rules_and_tie_order_reproduce_existing_formulas():
    history = [sample(0, 101, 1), sample(1, 120, 2)]
    assert cr.candidates(history, 6, 4) == (6, 24, 0, 1.5)
    assert cr.select([sample(i, 10, 10) for i in range(4)], 1) == 0
    assert cr.select([sample(i, x, 2 * x) for i, x in enumerate([1, 3, 7, 9])], 2) == 1
    assert cr.select([sample(i, x, x + 1) for i, x in enumerate([1, 3, 7, 9])], 3) == 2
    assert cr.select([sample(i, x, 40) for i, x in enumerate([1, 3, 7, 9])], 3) == 3


def test_complete_day_overshoot_and_no_same_day_feedback(monkeypatch):
    days = [date(2025, 2, d) for d in (2, 5, 12, 15)]
    records = [sample(i, i + 1, 5) for i in range(7)]
    blocks = dict(zip(days, [records[:1], records[1:4], records[4:6], records[6:]], strict=True))
    seen = []
    original = cr.select

    def trace(train, multiplier):
        seen.append([r.person for r in train])
        return original(train, multiplier)

    monkeypatch.setattr(cr, "select", trace)
    state, losses = cr.run(dict(reversed(list(blocks.items()))), 3, 4)
    assert seen == [list(range(4)), list(range(6))]
    assert state["calibrated"] == 4 and state["choice"] == "median"
    assert list(losses) == days[2:]
    assert sum(map(len, losses.values())) == 3
    changed = {**blocks, days[2]: [sample(4, 5, 5000), records[5]]}
    updated, new_losses = cr.run(changed, 3, 4)
    assert new_losses[days[2]][1] == losses[days[2]][1]
    assert updated["choices"][days[2]] == state["choices"][days[2]]
    assert new_losses[days[3]][0][4] == losses[days[3]][0][4]


def test_invalid_panel_or_unavailable_future_fails():
    row = sample(1, 42, 43)
    with pytest.raises(ValueError, match="unique"):
        cr.run({1: [row], 2: [row]}, 2, 4)
    with pytest.raises(ValueError, match="later date"):
        cr.run({1: [row, sample(2, 50, 49)]}, 2, 4)
    with pytest.raises(ValueError, match="source file"):
        cr.report(b"unverified")


def test_independent_fractional_reconstruction_on_unseen_fixture(monkeypatch):
    # Deliberately scramble the day ordering. All 30 paired rows have a negative VO2 flag.
    lines = ["participant_id,test_date,include_vo2,cosmed_ee,pixel_ee"]
    for i in reversed(range(34)):
        day = date(2025, 1, 1) + timedelta(days=i % 19)
        watch = "-" if i >= 30 else str(30 + (i * 37) % 114)
        lines.append(f"example{i},{day:%d/%m/%y},n,{70 + (i * 19) % 80},{watch}")
    data = "\n".join(lines).encode()
    monkeypatch.setattr(pixel, "SHA256", hashlib.sha256(data).hexdigest())
    report = cr.report(data)
    path = replay.SOURCE.parents[3] / "transfer/results.json"
    assert exact.verify(data, report, path) == 90
    report["results"][1]["mae"]["rolling"] += 1
    with pytest.raises(ValueError, match="Disagreement"):
        exact.verify(data, report, path)


def test_retained_aggregate_counts_and_common_horizon():
    report = json.loads(cr.FILE.read_text())
    assert report["source_multiplier"] == round(cr.source_factor(), 6)
    assert report["pixel_sha256"] == pixel.SHA256
    assert (report["dates"], report["pairs"]) == (19, 30)
    assert [r["calibrated"] for r in report["results"]] == [5, 10, 22]
    for row in report["results"]:
        assert row["cutoff"] < row["test_start"]
        assert row["test_people"] + row["calibrated"] == 30
        assert sum(row["rolling_day_choices"].values()) == row["test_days"]
        assert sum(row["omit_any_day_initial_choices"].values()) == 19
        assert row["mae"]["frozen"] == row["mae"][row["choice"]]
        assert row["common_tail_mae"]["rolling"] == 20.1875
        assert row["common_tail_mae"]["raw"] == 19.125
        assert row["omit_any_day_rerun"]["rolling_minus_raw"][0] >= 0
