"""Offline behavioral checks. No participant files or network needed."""

import json
from fractions import Fraction
from statistics import median

import numpy as np
import pytest

from transfer.load_steps import replay as study


def fixture():
    rng = np.random.default_rng(39)
    rows = rng.integers(12, 47, (9, 4, 5)).astype(float)
    rows[0, 1, 2] = np.nan
    rows[1, 3, 4] = np.nan
    rows[2, 0, 1] = np.nan
    return rows


def scalar_fit(a, counts, hold, device):
    """Repeated indices, exact rational arithmetic and brute force over all kinks."""
    train = [i for i, count in enumerate(counts) if i != hold for _ in range(count)]
    nload = a.shape[1]

    def centers(channel):
        return [
            median(Fraction(int(a[i, j, channel])) for i in train if np.isfinite(a[i, j, channel]))
            for j in range(nload)
        ]

    y, x = centers(0), centers(device)
    residuals = [
        [
            (int(a[i, j, 0]) - y[j], int(a[i, j, device]) - x[j])
            for j in range(nload)
            if np.isfinite(a[i, j, 0])
        ]
        for i in train
    ]
    candidates = {0, 1}
    for person in residuals:
        for dy, dx in person:
            if dx and 0 < dy / dx < 1:
                candidates.add(dy / dx)

    def loss(b):
        return sum(sum(abs(dy - b * dx) for dy, dx in person) / len(person) for person in residuals)

    beta = min(candidates, key=lambda b: (loss(b), b))
    answer = [
        float(y[j] + beta * (int(a[hold, j, device]) - x[j]))
        if np.isfinite(a[hold, j, device])
        else np.nan
        for j in range(nload)
    ]
    return np.array(y, float), np.array(answer)


@pytest.mark.parametrize("change", [False, True])
def test_bootstrap_predictions_equal_exact_held_out_breakpoint_search(change):
    table = study.panel(fixture(), "KHRX", change)
    counts = np.array([[1] * 9, [2, 1, 0, 0, 2, 1, 1, 0, 2], [3, 2, 1, 1, 1, 0, 0, 1, 0]])
    for test in (0, 1, 4):
        base, pred = study.fit_predict(table, test, counts)
        for j in range(len(counts)):
            for d in range(1, 5):
                y, p = scalar_fit(table, counts[j], test, d)
                np.testing.assert_allclose(base[j, :, 0], y)
                np.testing.assert_allclose(pred[j, :, d - 1], p, equal_nan=True)


def test_a_held_out_reference_and_all_clones_are_hidden():
    table = study.panel(fixture(), "KX", False)
    counts = np.array([[4, 2, 1, 0, 0, 0, 0, 1, 1]])
    predicted = study.fit_predict(table, 0, counts)
    table[0, :, 0] += 10000
    counts[0, 0] = 0
    actual = study.fit_predict(table, 0, counts)
    for one, two in zip(actual, predicted, strict=True):
        np.testing.assert_allclose(one, two, equal_nan=True)


def test_missing_middle_stage_cannot_be_skipped_or_filled():
    data = fixture()
    all_four = study.panel(data, "KHRX", True)
    assert np.isnan(all_four[0, :2, :]).all()
    np.testing.assert_array_equal(all_four[0, 2], data[0, 3] - data[0, 2])
    assert np.isfinite(study.panel(data, "KX", True)[0]).all()


def test_matched_riders_have_equal_weight_even_with_incomplete_stages():
    a = np.full((4, 4, 2), 10.0)
    a[0, 1:, :] = np.nan
    a[0, 0, 1] = 18
    out = study.summarize(a, "K", False, 0)
    assert out["pairs"] == 13
    assert out["devices"]["KPB4L"]["raw"]["mae"] == 2
    assert out["devices"]["KPB4L"]["load_plus_reading"]["mae"] == 0


def test_insufficient_train_support_fails_instead_of_using_the_test_person():
    mask = study.panel(fixture(), "KX", True)
    with pytest.raises(ValueError, match="No training"):
        study.fit_predict(mask, 0, np.array([[9, 0, 0, 0, 0, 0, 0, 0, 0]]))


def test_wrong_file_rejected_before_reading_header():
    with pytest.raises(ValueError, match="digest"):
        study.read_sav(b"$FL2")


def test_replay_bootstrap_is_paired_and_deterministic():
    data = fixture()
    data[:, :, 1] = data[:, :, 0]
    data[:, :, 4] = data[:, :, 1]
    a = study.panel(data, "KX", True)
    result = study.summarize(a, "KX", True, 24)
    assert result == study.summarize(a.copy(), "KX", True, 24)
    watch = result["devices"]["KPB4L"]
    assert watch == result["devices"]["XMB8"]
    assert watch["raw"]["mae"] == watch["load_plus_reading"]["mae"] == 0
    assert watch["raw"]["refit_resample_95"][1] < 0


def test_published_audit_reports_disagreement_and_distinguishes_both_masks():
    summary = json.loads((study.HERE / "results.json").read_text())
    assert summary["source"]["sha256"] == study.SHA256
    assert (summary["draws"], summary["seed"]) == (study.DRAWS, study.SEED)
    for key, device in study.DEVICES.items():
        cells = summary["table_2"][device]
        assert [r["watts"] for r in cells] == list(study.LOADS)
        n, m, sd = study.TABLE[key]
        assert (n, m, sd) == tuple(
            [r[col] for r in cells] for col in ("table_n", "table_mape", "table_sd")
        )
        assert all(r["matches"] == (key in "KX") for r in cells)
    for name, n in (("all_four", [75, 55]), ("table_matched", [77, 57])):
        for key, expected in zip(("stage", "change"), n, strict=True):
            row = summary["panels"][name][key]
            assert row["pairs"] == expected == sum(row["by_load_or_step"])
            assert row["riders"] == 20
            for device in row["devices"].values():
                for rule in device.values():
                    assert sum(rule["riders_better_equal_worse"]) == 20
                    assert abs(rule["mae"] - row["load_only_mae"] - rule["minus_load"]) < 1.1e-6
                assert device["raw"]["refit_resample_95"][0] > 0
                lo, hi = device["load_plus_reading"]["refit_resample_95"]
                assert lo <= 0 <= hi
