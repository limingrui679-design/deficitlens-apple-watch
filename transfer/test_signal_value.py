"""Offline regression checks and small independent oracles for the matched-input audit."""

import json
from itertools import permutations

import numpy as np
import pandas as pd
import pytest

from transfer import signal_value as sv

REPORT = json.loads((sv.HERE / "signal_value.json").read_text())


def fixture():
    rows = pd.DataFrame(
        {
            sv.ID: [1, 1, 1, 2, 2, 3],
            sv.TARGET: [1.0, 3.0, 2.0, 0.0, 5.0, 8.0],
            "activity_family": ["running"] * 6,
            "activity": ["low", "low", "high", "high", "high", "high"],
            "sex": ["a"] * 6,
            **{col: [1.0, 1.0, 1.0, 2.0, 2.0, 3.0] for col in sv.PROFILE},
        },
        index=[13, 5, 4, 2, 0, 1],
    )
    pred = pd.DataFrame(
        {"full": [2.0, 4.0, 1.0, 6.0, 1.0, 8.0], "profile": [2.0, 2.0, 2.0, 1.0, 1.0, 7.0]},
        index=rows.index,
    )
    return rows, pred


def test_input_contract_and_replay_recipe():
    recipe = REPORT["recipe"]
    assert recipe["group_folds"] == 4 and recipe["seed"] == 20260820
    assert recipe["models"] == sv.LEARNERS
    arms = recipe["inputs"]
    assert arms == {k: [*v, *sv.CATEGORIES] for k, v in sv.ARMS.items()}
    p, c, e, f = map(lambda k: set(arms[k]), ("profile", "coverage", "energy", "full"))
    assert [len(p), len(c), len(e), len(f)] == [8, 10, 11, 16]
    assert p < c < e < f
    assert p == {
        "weight_kg",
        "height_cm",
        "bmi",
        "age_years",
        "mifflin_rmr_kcal_day",
        "body_fat_pct",
        "sex",
        "activity_family",
    }
    assert c - p == {"apple_hr_missing_fraction", "apple_energy_observed_fraction"}
    assert e - c == {"apple_active_kcal_min"}
    assert all(x.startswith("apple_hr_") for x in f - e)
    assert REPORT["sources"] == {"weee": sv.nw.WEEE_SHA, "northwestern": sv.nw.NORTH_SHA}


@pytest.mark.parametrize("stratum", ["activity_family", "activity"])
def test_displaced_loss_matches_all_permutations(stratum):
    rows, pred = fixture()
    found = sv.displaced_loss(rows, pred.full, [sv.ID, stratum])
    for _, block in rows.groupby([sv.ID, stratum]):
        trial = np.array(list(permutations(pred.full.loc[block.index])))
        exact = np.abs(trial - block[sv.TARGET].to_numpy()).mean(axis=0)
        np.testing.assert_allclose(found.loc[block.index], exact)
    assert found.loc[1] == 0  # singleton


def test_lost_context_and_misaligned_predictions_fail():
    rows, pred = fixture()
    with pytest.raises(ValueError, match="Unmatched"):
        sv.score(rows, pred.iloc[::-1])
    rows.loc[5, "bmi"] = 90
    with pytest.raises(ValueError, match="Context varies"):
        sv.score(rows, pred)
    with pytest.raises(ValueError, match="Too few"):
        sv.fit_arms(rows, 1)


def test_equal_people_and_fixed_fit_omission():
    rows, pred = fixture()
    rows["window_start"] = pd.to_datetime(["2020-04-01"] * 5 + ["2020-04-02"])
    report = sv.score(rows, pred)["all"]
    # Per-person full losses are 1, 5, 0. Profile losses are 2/3, 5/2, 1.
    assert report["mae"]["full"] == 2.0
    assert report["per_window_mae"]["full"] == round(13 / 6, 6)
    result = report["full_minus"]["profile"]
    assert result["wins"] == 1 and result["ties"] == 0
    assert result["difference"] == round((1 / 3 + 2.5 - 1) / 3, 6)
    assert result["omit_person"] == [round(-1 / 3, 6), round((1 / 3 + 2.5) / 2, 6)]
    assert result["omit_day"] == [-1.0, round((1 / 3 + 2.5) / 2, 6)]


def test_external_model_never_uses_test_labels_or_hr():
    rows, pred = fixture()
    rows["person"] = rows[sv.ID]
    inputs = sv.nw.features(rows, pred.full)
    assert sv.TARGET not in inputs and sv.ID not in inputs
    assert inputs[sv.FLAGS].eq(1.0).all().all()
    assert (
        inputs[["body_fat_pct", *(set(sv.ARMS["full"]) - set(sv.ARMS["energy"]))]]
        .isna()
        .all()
        .all()
    )
    assert inputs.equals(sv.nw.features(rows.assign(**{sv.TARGET: -8}), pred.full))
    assert "stage_shuffle" not in sv.score(rows, pred, external=True)["running"]["mae"]


def test_cross_check_full_predictions_from_existing_release():
    archived = pd.read_csv(sv.TABLES / "loso_predictions.csv")
    panels = REPORT["panels"]
    for name, section in panels["heldout"].items():
        block = archived if name == "all" else archived[archived.activity_family == name]
        assert len(block) == section["windows"]
        assert block[sv.ID].nunique() == section["people"]
        for key, field in (("raw", "apple_raw"), ("full", "ensemble")):
            errors = (block.y_true - block[field]).abs()
            assert section["mae"][key] == round(errors.groupby(block[sv.ID]).mean().mean(), 6)
            assert section["per_window_mae"][key] == round(errors.mean(), 6)
    later = json.loads((sv.HERE / "forward.json").read_text())["frozen"]
    assert panels["later"]["all"]["mae"]["full"] == later["person_mae"]["close"]
    outside = json.loads((sv.HERE / "northwestern.json").read_text())["device_scores"]
    for rule in sv.nw.ENERGY:
        assert set(panels[rule]) == {"running", "rest"}
        for group, metrics in panels[rule].items():
            old = outside[rule]["primary"][group]
            assert old["mae"]["original"] == metrics["mae"]["full"]
            assert old["mae"]["raw"] == metrics["mae"]["raw"]
            assert old["mae"]["activity_median"] == metrics["mae"]["median"]
            assert (old["people"], old["windows"]) == (metrics["people"], metrics["windows"])
            for k in ("median", "profile", "coverage"):
                assert metrics["mae"][k] == panels["freedson"][group]["mae"][k]
    for sections in panels.values():
        for section in sections.values():
            assert set(section["full_minus"]) == set(section["mae"]) - {"full"}
            for ref, stats in section["full_minus"].items():
                assert stats["wins"] + stats["ties"] <= section["people"]
                assert stats["difference"] == pytest.approx(
                    section["mae"]["full"] - section["mae"][ref], abs=1.5e-6
                )
                assert stats["omit_person"][0] <= stats["difference"] <= stats["omit_person"][1]


def test_training_budget_and_feature_boundaries(monkeypatch):
    records = []

    class Probe:
        def __init__(self, names, features, categories, folds, seed):
            assert folds == 4 and seed == 71 and names == sv.LEARNERS
            self.features = features + categories

        def fit(self, x, y, people):
            records.append((list(x), list(y), list(people)))
            return self

    monkeypatch.setattr(sv, "GroupStackedRegressor", Probe)
    rows, _ = fixture()
    rows.loc[4, sv.ID] = 4
    for k in sv.ALL_NUMERIC:
        if k not in rows:
            rows[k] = 1.0
    sv.fit_arms(rows.assign(secret_label="hidden"), 71)
    assert records == [
        (cols + sv.CATEGORIES, list(rows[sv.TARGET]), list(rows[sv.ID]))
        for cols in sv.ARMS.values()
    ]


def test_recover_training_only_medians_without_refitting():
    """The strongest simple rival can be rebuilt using only public saved labels and splits."""
    archive = pd.read_csv(sv.TABLES / "loso_predictions.csv", parse_dates=["window_start"])
    diagnostics = json.loads((sv.TABLES / "fold_diagnostics.json").read_text())
    errors = []
    for record in diagnostics:
        subject = record["held_out_participant"]
        keep = ~archive[sv.ID].isin([subject, *record["calibration_participants"]])
        training = archive.loc[keep]
        test = archive.loc[archive[sv.ID] == subject]
        medians = training.groupby("activity_family").y_true.median()
        assert training[sv.ID].nunique() == 12
        residual = test.activity_family.map(medians) - test.y_true
        errors.append(residual.abs())
    held = REPORT["panels"]["heldout"]
    archive["loss"] = pd.concat(errors).reindex(archive.index)
    assert archive.loss.notna().all()
    for activity, section in held.items():
        block = archive if activity == "all" else archive[archive.activity_family == activity]
        person = block.groupby(sv.ID).loss.mean()
        assert round(person.mean(), 6) == section["mae"]["median"]
    dates = archive.window_start.dt.normalize()
    ordered = sorted(dates.unique())
    early = archive.loc[dates < ordered[3]]
    later = archive.loc[dates >= ordered[3]]
    lookup = early.groupby("activity_family").y_true.median()
    loss = (later.activity_family.map(lookup) - later.y_true).abs()
    assert not set(early[sv.ID]) & set(later[sv.ID])
    assert (
        round(loss.groupby(later[sv.ID]).mean().mean(), 6)
        == REPORT["panels"]["later"]["all"]["mae"]["median"]
    )
