"""Guard the temporal split and source clock boundary independently of the data archive."""

import json

import numpy as np
import pandas as pd
import pytest

from deficitlens.schemas import TARGET_COLUMN
from transfer.forward import ROOT, align_clock, schedule, simple_controls


def make_clock(samples, observations):
    base = pd.Timestamp("2021-01-01")

    def stamp(values):
        return base + pd.to_timedelta(values, unit="s")

    return align_clock(
        pd.DataFrame({"timestamp": stamp(samples), "segment_start": base}),
        pd.DataFrame(
            {"timestamp": stamp(observations), "apple_hr_bpm": np.array(observations) + 70}
        ),
        30,
        15,
    )


def test_strict_boundary_fallback_and_tie():
    d = make_clock([30, 29, 22, 28], [30, 14])
    np.testing.assert_equal(d.retrospective.to_numpy(), [100, 100, 84, 100])
    np.testing.assert_equal(d.close.to_numpy(), [100, 84, 84, 84])
    assert d.outside.tolist() == [False, True, False, True]
    assert pd.isna(make_clock([29], [13, 30]).close.iloc[0])


def test_window_reconstruction_can_use_later_seconds_only_inside_window():
    x = make_clock([4, 17, 29], [2, 18, 30])
    y = make_clock([4, 17, 29], [2, 18, 31])
    assert x.close.tolist() == y.close.tolist() == [72, 88, 88]
    assert x.backward.iloc[1] == 72
    assert x.retrospective.iloc[-1] != y.retrospective.iloc[-1]
    with pytest.raises(ValueError, match="non-overlapping"):
        make_clock([3, 3], [2])


def test_direct_reference_all_boundaries():
    samples = list(range(95))
    obs = [0, 5, 18, 30, 34, 37, 70, 83, 94]
    aligned = make_clock(samples, obs)
    for ix in samples:
        for key, cut in (
            ("close", 30 * (ix // 30 + 1)),
            ("retrospective", 999),
            ("backward", ix + 1),
        ):
            choices = [v for v in obs if abs(v - ix) <= 15 and v < cut]
            got = aligned.loc[ix, key]
            if choices:
                assert got == min(choices, key=lambda v: (abs(v - ix), v)) + 70
            else:
                assert pd.isna(got)


def test_date_cohorts_freeze_and_disjoint():
    dates = pd.to_datetime(["2022-02-03", "2022-02-01", "2022-02-02", "2022-02-03", "2022-02-04"])
    df = pd.DataFrame(
        {
            "participant_id": list("abcde"),
            "window_start": dates,
            "window_end": dates + pd.Timedelta(30, unit="s"),
        }
    )
    for update, sizes in [(False, [2, 2]), (True, [2, 4])]:
        splits = list(schedule(df, update))
        assert [int(a.sum()) for a, _ in splits] == sizes
        assert [int(b.sum()) for _, b in splits] == [2, 1]
        for train, test in splits:
            assert df.loc[train, "window_end"].max() <= df.loc[test, "window_start"].min()
    df.loc[4, "participant_id"] = "a"
    with pytest.raises(ValueError, match="multiple dates"):
        list(schedule(df, True))


def test_family_only_is_a_serious_control_without_test_outcomes():
    early = pd.DataFrame(
        {
            "activity_family": ["a", "b", "a"],
            "apple_active_kcal_min": [1, 3, 2],
            TARGET_COLUMN: [1, 4, 9],
        }
    )
    later = pd.DataFrame(
        {"activity_family": ["a", "b", "c"], "apple_active_kcal_min": [40, 60, 0]}, index=[4, 5, 6]
    )
    assert simple_controls(early, later).activity_only.tolist() == [5, 4, 4]


def test_independent_seconds_and_scoring_controls():
    path = ROOT / "transfer" / "forward.json"
    assert path.read_bytes() == (ROOT / "showcase" / "forward.json").read_bytes()
    d = json.loads(path.read_bytes())
    a = json.loads((ROOT / "transfer" / "audit_e4.verified.json").read_bytes())
    z = d["timing"]
    assert z["outside_seconds"] == a["apple_after_window_seconds"] == 398
    assert z["outside_windows"] == a["apple_after_window_windows"] == 136
    assert z["clocks"]["close"]["available_seconds"] == a["close_aligned_seconds"] == 8226
    assert z["clocks"]["backward"]["empty_windows"] == a["apple_all_absent_past_only"]
    assert z["recovered_by_fallback"] == a["close_reassigned_seconds"]
    assert a["hr_feature_cells_verified"] == 6 * 4 * z["windows"]
    for key, sizes in [("frozen", [7, 7, 7, 7]), ("expanding", [7, 11, 14, 15])]:
        r = d[key]
        assert [f["people"] for f in r["train"]] == sizes
        assert r["test_windows"] + r["train"][0]["windows"] == 811
        for name, delta in r["contrasts"].items():
            first, second = name.split("_minus_")
            assert delta["delta"] == pytest.approx(
                r["person_mae"][first] - r["person_mae"][second], abs=1.1e-6
            )
            assert sum(delta[q] for q in ["better", "tied", "worse"]) == r["test_people"] == 10
        assert r["contrasts"]["close_minus_activity_only"]["omit_one_scoring_date"][1] > 0
