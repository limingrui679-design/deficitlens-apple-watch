"""Independent contract tests; fixtures have no relationship to study participants."""

import json

import numpy as np
import pandas as pd
import pytest

from deficitlens.config import DataConfig, load_settings
from transfer.profile import replay as r
from transfer.profile.clock import COVERAGE, ENERGY, SENSOR, check_schedule, overlay, sample


def tiny():
    values = {key: [1.0] * 4 for key in r.FEATURES}
    t = pd.to_datetime(["2000-01-01", "2000-01-02", "2000-01-03", "2000-01-04"])
    values.update(
        {
            r.ID: list("abcd"),
            r.Y: [1.0, 2.0, 3.0, 4.0],
            "weight_kg": [80.0, 65.0, 85.0, 70.0],
            "height_cm": [200.0] * 4,
            "age_years": [20.0] * 4,
            "bmi": [20.0, 16.28, 19.0, 18.0],
            "sex": ["male"] * 4,
            "activity_family": ["rest"] * 4,
            "activity": ["sit"] * 4,
            "window_start": t,
            "window_end": t + np.timedelta64(30, "s"),
        }
    )
    return pd.DataFrame(values)


def test_feature_lineage_and_masks():
    d = tiny()
    old = d.copy()
    q = r.scenarios(d)
    pd.testing.assert_frame_equal(d, old)
    assert len(set(r.FEATURES)) == 16
    assert len(SENSOR) == 8
    assert not ({r.ID, r.Y, "protocol_met", "activity", "window_start"} & set(r.FEATURES))
    assert r.calculated(d).tolist() == [20, 16.25, 21.25, 17.5]
    assert q["large_differences_only"].bmi.tolist() == [20, 16.28, 21.25, 18]
    assert r.profile(d)["within_0.05"] == 2
    assert r.profile(d)["over_0.5"] == 1
    for name in ("derived_at_entry", "rounded_at_entry", "large_differences_only"):
        pd.testing.assert_frame_equal(q[name].drop(columns="bmi"), q[r.BASE].drop(columns="bmi"))
    assert q["fat_unavailable"].body_fat_pct.isna().all()
    assert q["hr_unavailable"].apple_hr_missing_fraction.eq(1).all()
    assert q["hr_unavailable"][r.HR].isna().sum().sum() == 5 * len(d)
    assert q["combined_stress"].bmi.equals(q["derived_at_entry"].bmi)


@pytest.mark.parametrize("value", [0, -3, np.inf, np.nan])
def test_profiles_require_consistent_positive_inputs(value):
    d = tiny()
    with pytest.raises(ValueError, match="finite"):
        r.calculated(d.assign(height_cm=value))
    with pytest.raises(ValueError, match="changed"):
        r.calculated(d.assign(participant_id="shared"))
    with pytest.raises(ValueError, match="overlap"):
        r.isolate(
            d.assign(participant_id="shared"),
            np.array([1, 1, 0, 0], bool),
            np.array([0, 0, 1, 1], bool),
        )


def test_chronological_target_poisoning_and_source_isolation(monkeypatch):
    seen = []

    def fake_model(frame, cfg):
        seen.append(set(frame[r.ID]))
        assert frame[r.Y].tolist() == [1, 2]

        class Rule:
            def predict(self, features):
                assert list(features) == r.FEATURES
                return features.bmi.to_numpy()

        return Rule()

    monkeypatch.setattr(r, "fit_model", fake_model)
    cfg = load_settings(r.ROOT / "configs/default.yml")
    d = tiny()
    a = r.predict(d, cfg, chronological=True, independent=d)
    d.loc[2:, r.Y] = [np.nan, 1e10]
    b = r.predict(d, cfg, chronological=True, independent=d)
    pd.testing.assert_frame_equal(a, b)
    assert seen == [{"a", "b"}] * 8
    assert a.index.tolist() == [2, 3]
    assert a["family_median"].tolist() == [1.5, 1.5]
    with pytest.raises(ValueError, match="Schedule pairing"):
        r.predict(d, cfg, chronological=True, independent=d.iloc[::-1])


def test_clock_is_independent_of_reference_and_rejects_end_hr():
    template = tiny().iloc[:1]
    start = template.window_start.iat[0]
    times = pd.date_range(start, periods=30, freq="s")
    grid = pd.DataFrame({r.ID: "a", "activity": "sit", "timestamp": times, "segment_start": start})
    # Missing second 28 in the reference clock. A reading on 30 cannot enter this window.
    heart = pd.DataFrame(
        {"timestamp": [times[19], start + np.timedelta64(30, "s")], "apple_hr_bpm": [90.0, 190.0]}
    )
    energy = pd.DataFrame(
        {"timestamp": [times[1], times[28]], "apple_active_kcal_second": [0.1, 0.25]}
    )
    cfg = DataConfig()
    observations = sample(grid, energy, heart, cfg)
    assert observations.hr.dropna().eq(90).all()
    old, _ = overlay(template, observations.drop(28))
    assert old[ENERGY].iat[0] == pytest.approx(0.2)
    assert old[COVERAGE].iat[0] == pytest.approx(1 / 29)
    new, status = check_schedule(old, grid, energy, heart, grid.drop(28), cfg)
    assert new[ENERGY].iat[0] == pytest.approx(0.7)
    assert new[COVERAGE].iat[0] == pytest.approx(2 / 30)
    assert status["windows_with_changed_inputs"] == 1
    labels_changed = template.assign(ground_truth_active_kcal_min=-999, apple_hr_mean=910)
    other, _ = overlay(labels_changed, observations)
    pd.testing.assert_frame_equal(new, other)
    assert r.Y not in other
    with pytest.raises(ValueError, match="unique"):
        overlay(template, pd.concat([observations, observations]))
    with pytest.raises(ValueError, match="missing"):
        overlay(tiny(), observations)


def test_pairing_and_equal_person_weight():
    d = tiny().iloc[[0, 0, 1, 2]].reset_index(drop=True)
    # One person contributes two rows. Equal-person and pooled means must differ.
    scores = pd.DataFrame({k: [1.0, 1.0, 5.0, 6.0] for k in [r.BASE, "family_median", "raw"]})
    scores["probe"] = d[r.Y]
    out = r.compare(scores, d)
    assert out["person_mae"][r.BASE] == 2
    assert out["window_mae"][r.BASE] == 1.5
    assert out["versus_reported"]["probe"]["omit_date"] == [-3.0, -1.5]
    with pytest.raises(ValueError, match="differ"):
        r.compare(scores.iloc[::-1], d)
    with pytest.raises(ValueError, match="Invalid"):
        r.compare(scores.assign(raw=np.nan), d)


def test_published_checks_match_independent_anchors():
    doc = json.loads(r.DEST.read_text())
    timing = doc["timing"]
    forward = json.loads((r.ROOT / "transfer/forward.json").read_text())
    reference = pd.read_csv(r.ROOT / "artifacts/verified/tables/loso_predictions.csv")
    assert doc["weee_md5"] == forward["source_md5"] == r.DIGEST
    assert timing["windows_using_later_hr"] == forward["timing"]["outside_windows"] == 136
    assert timing["matches_at_or_after_window_end"] == forward["timing"]["outside_seconds"] == 398
    assert timing["minimum_interparticipant_gap_seconds"] > 30
    assert timing["development_folds_including_later_data"] == 16
    assert timing["scheduled_in_phase_seconds"] - timing["retained_seconds"] == 34
    assert (
        timing["seconds_clipped_by_protocol_end"] + timing["scheduled_in_phase_seconds"] == 811 * 30
    )
    assert timing["protocol_only_clock"]["windows_with_changed_inputs"] == 13
    assert doc["profiles"]["all"]["over_0.5"] == 2
    for key in ["retrospective", "close"]:
        hr = timing[key + "_hr"]
        assert hr["empty"] == forward["timing"]["clocks"][key]["empty_windows"]
        assert hr["empty"] + hr["partial"] + hr["complete"] == 811
    loso = doc["retrospective_loso"]
    for model, ref in [(r.BASE, "ensemble"), ("raw", "apple_raw")]:
        loss = (reference[ref] - reference.y_true).abs()
        assert loso["person_mae"][model] == pytest.approx(
            loss.groupby(reference.participant_id).mean().mean(), abs=1e-5
        )
        assert loso["window_mae"][model] == pytest.approx(loss.mean(), abs=1e-5)
    later = doc["forward_close"]
    assert later["person_mae"][r.BASE] == forward["frozen"]["person_mae"]["close"]
    assert later["versus_scheduled_raw"]["scheduled_plus_derived_both"]["better"] == 10
    assert later["versus_scheduled_raw"]["scheduled_plus_derived_both"]["omit_date"][1] < 0
    assert later["versus_family_median"]["scheduled_plus_derived_both"]["omit_date"][1] > 0
    assert later["versus_reported"]["derived_both"]["delta"] > 0
    assert loso["versus_reported"]["derived_both"]["delta"] < 0
    for section in [loso, later]:
        for k, v in section["versus_reported"].items():
            assert sum(v[t] for t in ["better", "worse", "tied"]) == section["people"]
            assert v["delta"] == pytest.approx(
                section["person_mae"][k] - section["person_mae"][r.BASE], abs=1.1e-6
            )
        for k in (r.BASE, "derived_at_entry", "derived_both", "large_differences_only"):
            assert section["versus_raw"][k]["omit_date"][1] < 0
