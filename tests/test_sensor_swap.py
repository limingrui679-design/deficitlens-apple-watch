"""Regression checks for the held-out heart-rate substitutions."""

import json
from io import BytesIO
from zipfile import ZipFile

import numpy as np
import pandas as pd
import pytest

from deficitlens.config import load_settings
from transfer.sensors import HR, ROOT, partition, score, zephyr


def test_same_clock_different_people_and_unmatched_timestamp():
    rows = pd.DataFrame(
        {
            "participant_id": ["P01", "P02", "P01"],
            "timestamp": pd.to_datetime(["2021-12-03 14:01:00"] * 2 + ["2021-12-03 14:02:00"]),
        }
    )
    with ZipFile(BytesIO(), "w") as archive:
        for person, rate in [("P01", 120), ("P02", 90)]:
            archive.writestr(
                f"dataset/{person}/ZEPHYR/T_Summary.csv",
                f"Time,HR\n03/12/2021 14:01:00.445,{rate}\n",
            )
        readings = zephyr(rows, archive)
    np.testing.assert_allclose(readings, [120, 90, np.nan])


def test_apple_only_development_never_contains_test_people():
    settings = load_settings(ROOT / "configs/default.yml")
    groups = np.repeat([f"P{i:02}" for i in range(17)], 3)
    seen = np.zeros(len(groups), int)
    for index in range(17):
        train, test = partition(groups, index, settings)
        assert len(set(groups[train])) == 12
        assert set(groups[test]) == {f"P{index:02}"}
        assert set(groups[train]).isdisjoint(groups[test])
        seen += test
    assert np.all(seen == 1)


def test_equal_person_not_equal_window_and_drop_one_sign():
    frame = pd.DataFrame(
        {
            "participant_id": ["a", "a", "b"],
            "reference": [1, 1, 1],
            "raw": [1, 1, 1],
            "Apple": [1, 1, 4],
            "Zephyr": [2, 2, 1],
            "Wahoo": [4, 4, 1],
        }
    )
    result = score(frame)
    assert result["person_mae"]["Apple"] == 1.5
    assert result["window_mae"]["Apple"] == 1
    assert result["drop_one_min_delta"]["Zephyr"] == -3
    assert result["drop_one_max_delta"]["Zephyr"] == 1
    frame.loc[1, "Wahoo"] = np.nan
    with pytest.raises(ValueError, match="Missing error"):
        score(frame)


def test_archived_sensor_panel_matches_original_support():
    report = json.loads((ROOT / "transfer/sensors.json").read_text())
    assert len(HR) == 6 and report["features_swapped"] == HR
    assert report["all"]["people"] == 17
    assert report["masked_extra_missing"] == {"Wahoo": 0, "Zephyr": 0}
    assert report["apple_availability"]["windows"] == report["all"]["windows"]
    assert report["all"]["person_mae"]["Zephyr"] < report["all"]["person_mae"]["Apple"]
    assert (
        report["apple_availability"]["person_mae"]["Zephyr"] > report["all"]["person_mae"]["Apple"]
    )
    assert (
        report["all"]["windows"] == sum(r["windows"] for r in report["activities"].values()) == 811
    )
    original = pd.read_csv(ROOT / "artifacts/verified/tables/loso_predictions.csv")
    for label, source in [("raw", "apple_raw"), ("Apple", "ensemble")]:
        e = (original.y_true - original[source]).abs().groupby(original.participant_id).mean()
        assert report["all"]["person_mae"][label] == pytest.approx(e.mean(), abs=1e-5)
