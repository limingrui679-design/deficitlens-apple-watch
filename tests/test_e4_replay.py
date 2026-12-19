"""Offline checks for paired wrist substitutions and their uncertainty."""

import json
from io import BytesIO
from zipfile import ZipFile

import numpy as np
import pandas as pd
import pytest

from transfer.e4 import (
    DIGEST,
    HR,
    REPEATS,
    ROOT,
    align,
    matched_coverage,
    score,
    summarize,
    support,
)


def test_native_clock_matches_person_and_second_even_out_of_order():
    rows = pd.DataFrame(
        {
            "participant_id": ["P01", "P02", "P01"],
            "timestamp": pd.to_datetime([1001, 1000, 1000], unit="s"),
        },
        index=[5, 2, 8],
    )
    with ZipFile(BytesIO(), "w") as archive:
        archive.writestr("dataset/P01/E4/HR.csv", "1000.000000\n1.0\n77.6\n81.2\n")
        archive.writestr("dataset/P02/E4/HR.csv", "1000\n1\n90\n")
        np.testing.assert_allclose(align(rows, archive), [81.2, 90, 77.6])
        rows.loc[2, "timestamp"] = pd.to_datetime(1_000_001, unit="ms")
        with pytest.raises(ValueError, match="overlap"):
            align(rows, archive)


@pytest.mark.parametrize("data", ["0\n2\n75", "0.5\n1\n80", "0\n1\n0", "0\n1\nnan"])
def test_invalid_native_rate_or_readings_fail_closed(data):
    rows = pd.DataFrame({"participant_id": ["P01"], "timestamp": [pd.Timestamp(0)]})
    with ZipFile(BytesIO(), "w") as archive:
        archive.writestr("dataset/P01/E4/HR.csv", data)
        with pytest.raises(ValueError):
            align(rows, archive)


def test_paired_resampling_respects_person_weight_and_sign():
    pred = pd.DataFrame(
        {
            "participant_id": ["a", "a", "b"],
            "reference": [0, 0, 0],
            "raw": [0, 0, 0],
            "Apple": [2, 2, 6],
            "E4": [1, 1, 9],
            "E4_masked": [2, 2, 6],
            "E4_fill": [1, 1, 5],
        }
    )
    report = score(pred, paired=True)
    assert report["person_mae"]["Apple"] == 4
    assert report["window_mae"]["Apple"] == pytest.approx(10 / 3, abs=1e-6)
    assert report["contrasts"]["E4"] == {
        "delta": 1,
        "better": 1,
        "tied": 0,
        "paired_95": [-1, 3],
    }
    assert report["contrasts"]["E4_masked"]["tied"] == 2
    assert report["contrasts"]["E4_fill"]["paired_95"] == [-1, -1]
    pred.loc[0, "E4"] = np.nan
    with pytest.raises(ValueError, match="complete paired"):
        score(pred)


def test_only_within_person_phase_pairs_receive_weight():
    pred = pd.DataFrame(
        {
            "participant_id": ["a", "a", "a", "a", "b", "b", "b", "c"],
            "activity": ["sit", "sit", "run", "run", "sit", "sit", "run", "sit"],
            "reference": [0] * 8,
            "Apple": [2] * 8,
            "E4": [1, 4, 3, 6, 0, 3, 90, 100],
        }
    )
    masks = support(pd.Series([1, 0, 1, 0, 1, 0, 1, 0]))
    assert matched_coverage(pred, masks) == {
        "people": 2,
        "person_phases": 3,
        "E4_minus_Apple": {"none": -1, "complete": 2},
    }


def test_coverage_bins_and_hybrid_predictions_at_boundaries():
    missing = pd.Series([1, 0.51, 0.5, 0])
    masks = support(missing)
    assert [list(m[m].index) for m in masks.values()] == [[0], [1], [2], [3]]
    with pytest.raises(ValueError, match="coverage"):
        support(pd.Series([np.nan]))
    pred = pd.DataFrame(
        {
            "participant_id": ["a"] * 4,
            "activity": ["sit"] * 4,
            "reference": [0] * 4,
            "raw": [3] * 4,
            "Apple": [1] * 4,
            "E4": [2] * 4,
            "E4_masked": [1, 2, 2, 2],
            "E4_fill": [2, 2, 2, 1],
        }
    )
    assert summarize(pred, missing)["all"]["windows"] == 4
    pred.loc[3, "E4_fill"] = 2
    with pytest.raises(AssertionError):
        summarize(pred, missing)


def test_published_support_and_contrasts_match_the_existing_apple_benchmark():
    report = json.loads((ROOT / "transfer/e4.json").read_text())
    assert report["weee_md5"] == DIGEST
    assert report["features_swapped"] == HR and len(HR) == 6
    assert report["bootstrap"]["repeats"] == REPEATS == 20_000
    original = pd.read_csv(ROOT / "artifacts/verified/tables/loso_predictions.csv")
    total = report["all"]
    assert total["people"] == original.participant_id.nunique() == 17
    assert total["windows"] == len(original) == 811
    for label, column in [("raw", "apple_raw"), ("Apple", "ensemble")]:
        errors = (original.y_true - original[column]).abs()
        expected = errors.groupby(original.participant_id).mean().mean()
        assert total["person_mae"][label] == pytest.approx(expected, abs=1e-6)
    for key in ("activities", "apple_hr_coverage"):
        rows = report[key].values()
        assert sum(r["windows"] for r in rows) == total["windows"]
    bins = report["apple_hr_coverage"]
    assert bins["none"]["windows"] == 469
    assert bins["complete"]["windows"] == 220
    assert total["contrasts"]["E4"]["better"] == 9
    assert total["contrasts"]["E4_fill"]["better"] == 12
    low, high = total["contrasts"]["E4_masked"]["paired_95"]
    assert low < 0 < high
    diff = report["matched_coverage"]["E4_minus_Apple"]
    assert diff["none"] < 0 < diff["complete"]
