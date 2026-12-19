"""Paired support, measurement identities and the information available before scoring."""

import json
from itertools import product

import numpy as np
import pandas as pd
import pytest

from transfer import minute as m


def test_bounds_are_sharp_by_enumerating_every_kink():
    for rate, a, b in product([0, 0.1, 1, 4.3], repeat=3):
        lo, hi = m.bounds([rate], [[a, b]])
        candidates = {0, 2 * rate, rate}
        candidates.update(t for t in (a, 2 * rate - b) if 0 <= t <= 2 * rate)
        vals = [(abs(t - a) + abs(2 * rate - t - b)) / 2 for t in candidates]
        assert lo[0] == pytest.approx(min(vals))
        assert hi[0] == pytest.approx(max(vals))
        swapped = m.bounds([rate], [[b, a]])
        np.testing.assert_allclose(swapped, (lo, hi), rtol=0, atol=1e-12)


@pytest.mark.parametrize(
    "x,y",
    [([np.inf], [[0, 1]]), ([1], [[0, np.nan]]), ([1], [[2]]), ([-1], [[0, 0]]), ([1], [[1, -1]])],
)
def test_bounds_reject_bad_inputs(x, y):
    with pytest.raises(ValueError):
        m.bounds(x, y)


def test_wall_minute_excludes_incomplete_or_mixed_phases():
    times = pd.date_range("2020-01-01", periods=300, freq="s")
    data = pd.DataFrame(
        {
            "timestamp": times,
            m.ID: "A",
            "segment_start": times[0],
            "activity": "rest",
            m.TARGET: 1.0,
        }
    )
    data.loc[4, m.ID] = "B"
    data.loc[79, m.TARGET] = np.nan
    data.loc[125, "activity"] = "cycle_low"
    data.loc[181, "segment_start"] = times[181]
    result = m.complete_minutes(data.sample(frac=1, random_state=5))
    assert result.timestamp.tolist() == list(times[-60:])
    assert result.segment_start.unique().tolist() == [times[-60]]
    with pytest.raises(ValueError):
        m.complete_minutes(data.iloc[:-1])
    with pytest.raises(ValueError):
        m.complete_minutes(pd.concat([data, data.tail(1)]))


def test_energy_conversion_and_clock_key():
    times = pd.date_range("2020-01-01", periods=3, freq="min")
    f = pd.DataFrame(
        {
            "window_start": times,
            "window_end": times + np.timedelta64(60, "s"),
            "mifflin_rmr_kcal_day": [1440, 2880, 1440],
            m.ENERGY: 9.0,
            m.FRACTION: 0.4,
        }
    )
    e = pd.Series([4, 2, 0.8], index=times[::-1])
    result = m.switch_energy(f, e)
    assert result[m.ENERGY].tolist() == [0.0, 0.0, 3.0]
    assert result[m.FRACTION].eq(1).all() and f[m.FRACTION].eq(0.4).all()
    assert m.switch_energy(f, e, convention="floor", floor=1)[m.ENERGY].tolist() == [0.0, 1.0, 3.0]
    with pytest.raises(ValueError):
        m.switch_energy(f, e.drop(times[1]))
    with pytest.raises(ValueError):
        m.switch_energy(f.assign(window_end=times + np.timedelta64(30, "s")), e)
    with pytest.raises(ValueError):
        m.switch_energy(f, e, convention="floor")


def test_person_weights_do_not_count_minutes_as_people():
    t = pd.to_datetime(["2020-01-01"] * 3 + ["2020-01-02"])
    rows = pd.DataFrame({m.ID: ["A"] * 3 + ["B"], "window_start": t})
    d = pd.DataFrame({"x": [0, 0, 0, 6], "y": [1, 1, 1, 1]})
    result = m.paired(d, rows, "y")
    assert result["mae"]["x"] == 3
    assert result["vs_y"]["x"] == {"better": 1, "tied": 0, "omit_date": [-1, 5], "delta": 2}
    with pytest.raises(ValueError):
        m.paired(d.iloc[::-1], rows, "y")


def test_later_labels_cannot_enter_any_earlier_fit(monkeypatch):
    t = pd.date_range("2020-01-01", periods=6, freq="D")
    table = pd.DataFrame(1.0, index=range(6), columns=m.FEATURES)
    table[m.ID] = list("abcdef")
    table[m.TARGET] = [1, 2, 3, 4, 5, 6]
    table["window_start"] = t
    table["window_end"] = t + np.timedelta64(60, "s")
    table["activity_family"] = "rest"
    table["apple_hr_missing_fraction"] = 0.0
    total = pd.Series(np.arange(6) + 1.0, index=t)
    total = pd.concat([total, total.shift(1, freq="min")]).sort_index()
    seen = []

    class Model:
        def predict(self, frame):
            assert list(frame) == m.FEATURES and set(frame.index) == {3, 4, 5}
            return frame[m.ENERGY].to_numpy()

    def fit(history, cfg):
        assert history[m.ID].tolist() == list("abc")
        assert history[m.TARGET].max() == 3
        seen.append(history.copy())
        return Model()

    monkeypatch.setattr(m, "fit_model", fit)
    early = m.split(table)
    m.grid(table, table, total, None, early)
    table.loc[~early, m.TARGET] += 123
    m.grid(table, table, total, None, early)
    assert len(seen) == 4
    for i in range(2):
        pd.testing.assert_frame_equal(seen[i], seen[i + 2])
    with pytest.raises(ValueError):
        m.split(table.assign(participant_id=list("abcdea")))


def test_published_envelope_and_matched_panel():
    report = json.loads(m.CHECK.read_bytes())
    a, b = report["minutes"], report["halves"]
    assert a["train"] == {"people": 7, "rows": 146, "dates": 3}
    assert a["all"]["people"] == b["people"] == 10
    assert a["all"]["rows"] * 2 == b["rows"] == 376
    assert a["above_floor"]["rows"] + a["coverage"]["test_at_floor"] == 188
    assert a["with_heart"]["rows"] + a["coverage"]["fitbit_no_hr"] == 188
    assert a["all"]["mae"]["fitbit_raw"] == b["mae"]["min_fitbit_raw"]
    # Check every edge of the paired two-by-two-by-two input comparison.
    scores = a["all"]["mae"]
    for before, after in (
        ("apple", "amount"),
        ("heart", "fixed_mask"),
        ("flag_only", "energy"),
        ("heart_flag", "both"),
    ):
        assert scores[before] - scores[after] > 0.09
    assert a["all"]["vs_apple"]["amount"]["better"] == 6
    assert a["all"]["vs_apple"]["both"]["omit_date"][1] < 0
    assert a["above_floor"]["vs_apple"]["both"]["omit_date"][1] > 0
    assert b["mae"]["apple"] < b["mae"]["min_fitbit_raw"] < b["mae"]["max_fitbit_raw"]
