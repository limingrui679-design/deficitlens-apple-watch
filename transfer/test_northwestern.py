"""Offline tests and aggregate consistency checks. No participant files required."""

import json
from collections import Counter
from datetime import date, time
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from transfer import northwestern as nw


def test_clock_disagreement_and_reset_are_distinct():
    day = date(2020, 1, 1)
    c = pd.DataFrame({"t": [7, 9, 12], "elapsed": [0, 2, 5]})
    assert nw.quality(c, day, day, None) == "kept"
    assert nw.quality(c, day, day, date(2020, 2, 1)) == "date_conflict"
    assert nw.quality(c.assign(elapsed=[0, 2, 0]), day, day, None) == "cart_reset"
    assert nw.quality(c.iloc[[0, 2, 1]], day, day, day) == "cart_reversal"


def test_support_never_borrows_neighboring_breaths():
    t = np.array([2, 8, 14, 20, 22])
    values = np.ones(len(t))
    assert nw.reference(t, values, 1) == (4.0, 21)
    assert nw.reference(t, values, 6) == (0.0, 21)
    assert nw.reference(t, values, 1, 4) is None
    assert nw.reference(t[:-1], values[:-1], 1) is None
    with pytest.raises(ValueError, match="outside"):
        nw.reference(np.array([0, 2, 30]), np.ones(3), 1)
    with pytest.raises(ValueError, match="grid"):
        nw.reference(np.array([0, 2, 2]), np.ones(3), 1)


def test_same_30_seconds_and_units():
    # Two windows with distinct signals and a duplicate breath timestamp.
    t = np.r_[np.arange(60), 0]
    val = np.where(t < 30, 1.0, 2.0)
    cart = pd.DataFrame({"t": t, "litres": val, "mass_relative": 10 * val})
    act = pd.DataFrame({"freedson": val[:60] / 60, "vm3": val[:60] / 30})
    rows = nw.windows(
        cart, act, [(0, 60, "running")], {"mifflin_rmr_kcal_day": 1440, "weight_kg": 100}, Counter()
    )
    assert [r["coverage"] for r in rows] == [30, 30]
    assert [r["target"] for r in rows] == pytest.approx([4, 9])
    assert [r["freedson"] for r in rows] == pytest.approx([1, 2])
    assert [r["vm3"] for r in rows] == pytest.approx([2, 4])


def test_kcal_scale_is_checked_against_independent_counts():
    header = "export\ndate,epoch,axis1,axis2,axis3,kcals\n"
    record = "1/1/2022,01:30:00 PM,100,0,0,"
    a = (header + record + "0.195\n").encode()
    b = (header + record + "0.161\n").encode()
    # 100 counts/s at 100 kg, rounded to the CSV precision
    _, data = nw.wearable(a, b, 100)
    assert data.index.tolist() == [48600]
    with pytest.raises(ValueError, match="unit"):
        nw.wearable(a, (header + record + "9.660\n").encode(), 100)


def test_log_obeys_actual_stop_and_exclusions():
    run = "Running 4 mph on a treadmill"

    def row(start, flag, note):
        return [run, 0, time(start), time(start, 2), 0, time(start, 5), 0, 0, note, flag]

    log = [[], [None] * 9 + ["Include"], row(10, 1, ""), row(11, 0, ""), row(12, 1, "walked")]
    audit = Counter()
    assert nw.periods(log, audit) == [(36000, 36120, "running")]
    assert audit == {"running_flag_excluded": 1, "running_walk_note": 1}


def test_unobserved_fields_stay_missing():
    data = pd.DataFrame(
        [
            {
                "weight_kg": 80,
                "height_cm": 155,
                "age_years": 40,
                "bmi": 33,
                "mifflin_rmr_kcal_day": 1600,
                "sex": "F",
                "activity_family": "rest",
                "target": 9600,
            }
        ]
    )
    panel = nw.features(data, pd.Series([0.0]))
    assert len(panel.columns) == 16 and len(nw.REDUCED) + 2 == 9
    assert "target" not in panel and panel.isna().sum().sum() == 6
    assert panel.apple_hr_missing_fraction.iloc[0] == 1
    assert panel.apple_energy_observed_fraction.iloc[0] == 1


def test_equal_person_weighting():
    rows = pd.DataFrame(
        {
            "target": [0] * 6,
            "person": [1, 1, 2, 1, 1, 2],
            "activity_family": ["rest"] * 3 + ["running"] * 3,
        }
    )
    pred = pd.DataFrame({"raw": [0, 0, 4, 1, 1, 1]})
    assert nw.report(rows, pred)["rest"]["mae"]["raw"] == 2


def test_aggregate_check():
    data = json.loads(Path(__file__).with_name("northwestern.json").read_text())
    a = data["audit"]
    assert a["people"] + a["date_conflict"] + a["cart_reset"] + a["cart_reversal"] == 26
    assert a["attempted"] - a["insufficient_breath_support"] == a["windows"]
    assert a["near_source_profiles"] == 0
    assert data["external_sha256"] == nw.NORTH_SHA and data["source_sha256"] == nw.WEEE_SHA
    for device in nw.ENERGY:
        p = data["device_scores"][device]["primary"]
        assert sum(v["windows"] for v in p.values()) == a["windows"]
        for family in ("rest", "running"):
            q = p[family]
            for method in ("original", "reduced", "activity_median"):
                effect = q["paired"][method + "_minus_raw"]
                delta = q["mae"][method] - q["mae"]["raw"]
                assert delta == pytest.approx(effect["mae_delta"], abs=1.1e-6)
                assert 0 <= effect["people_lower"] <= q["people"]
            checks = data["device_scores"][device]["checks"]
            assert len({checks[f"offset_{k}s"][family]["windows"] for k in (-15, 0, 15)}) == 1
