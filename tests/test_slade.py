"""Small, offline checks of pairing, aggregation, frozen transfer and source provenance."""

import json

import numpy as np
import pandas as pd
import pytest

from transfer import slade as s


def test_lad_weights_both_people_and_change_magnitudes():
    # A wins on row count, B on change magnitude after weighting both people equally.
    p = np.array([0, 0, 0, 0, 1])
    x = np.array([1, 1, 1, 0, -2])
    y = np.array([0, 0, 0, 7, -1])
    fit = s.lad(p, x, y)
    assert fit["nonzero_pairs"] == 4
    assert fit["slope"] == 0.5
    # Removing zero-x pairs from the person denominator would change this optimum.
    assert s.lad([0, 0, 1], [3, 0, 2], [0, 3, 2])["slope"] == 1
    assert s.lad([0], [1], [-1])["slope"] == 0
    assert s.lad([0], [1], [2])["slope"] == 1
    with pytest.raises(ValueError, match="nonzero"):
        s.lad([0], [0], [1])
    with pytest.raises(ValueError, match="finite"):
        s.lad([0], [1], [np.nan])


def test_source_excludes_gaps_partial_labels_and_cross_phase_or_person_pairs():
    frame = pd.DataFrame(
        {
            "participant_id": [0] * 7 + [1, 1],
            "activity": ["high"] * 4 + ["low"] * 5,
            "activity_family": ["running"] * 8 + ["cycling"],
            "target_coverage": [1, 1, 0.9, 1, 1, 1, 1, 1, 1],
            "window_start": pd.date_range("2021-01-01", periods=9, freq="30s", tz="UTC"),
            "window_elapsed_seconds": [0, 30, 60, 90, 120, 0, 30, 60, 90],
            "apple_active_kcal_min": [1, 3, 4, 5, 6, 10, 9, 5, 4],
            "ground_truth_total_kcal_min": [1, 2, 3, 4, 5, 6, 3, 8, 9],
        }
    )
    person, x, y = s.source_rows(frame.iloc[::-1], "running")
    np.testing.assert_array_equal(person, [0, 0])
    np.testing.assert_allclose(x, np.array([2, -1]) * 4184 / 60)
    np.testing.assert_allclose(y, np.array([1, -3]) * 4184 / 60)


def test_levels_average_first_and_weight_people_not_pooled_windows():
    # Alternating errors cancel within each window. Recovery cannot affect any MAE.
    traces = np.zeros((3, 3, 540))
    traces[..., 360:] = 1000
    traces[:, 2, :360] = np.tile([-1, 1], 180)
    traces[:, 1, :360] = np.array([0, 2, 7])[:, None]
    power = s.windows(traces, 30)
    assert power.shape == (3, 3, 12)
    result = s.levels(np.array([0, 0, 1]), power)
    assert result["default_mae_w"] == 4
    assert result["activity_specific_mae_w"] == 0
    assert result["paired_95_w"] == [-7, -1]
    with pytest.raises(ValueError, match="interval"):
        s.windows(traces, 30, 180, 540)


def test_changes_are_within_trials_and_pair_both_comparators():
    power = np.array(
        [[[0, 1, 2], [0, 2, 4], [3, 3, 3]], [[90, 91, 92], [90, 92, 94], [100, 100, 100]]]
    )
    result = s.changes(np.array([0, 0]), power, 0.5)
    assert result["default"]["pairs"] == 4
    assert result["default"]["frozen_mae_w"] == 0
    assert result["default"]["frozen_minus_raw_95_w"] == [-1, -1]
    assert result["activity_specific"]["frozen_minus_zero_95_w"] == [0, 0]


def test_rejects_changed_array_before_loading(tmp_path):
    (tmp_path / "met_int.npy").write_bytes(b"unexpected")
    with pytest.raises(ValueError, match="Unexpected Slade array"):
        s.load_target(tmp_path)


def test_frozen_support_mode_mapping_and_no_change_outcome():
    report = json.loads(s.REPORT.read_text())
    assert report["provenance"]["watch_arrays"] == {
        "default": "watch_as_int",
        "activity_specific": "watch_int",
    }
    assert report["official_mape_pct"] == {"default": 43.283427, "activity_specific": 25.218449}
    assert (report["participants"], report["trials"], report["windows"]) == (24, 156, 1872)
    assert report["groups"]["walking"]["paired_95_w"][0] > 0
    assert report["groups"]["all"]["paired_95_w"][1] < 0
    assert report["source_fit"] == s.compact_fit(s.FROZEN)
    for name, pairs in (("cycling", 528), ("running", 264)):
        assert report["source_fit"][name]["slope"] == 0
        for mode in s.WATCHES:
            row = report["change"][name][mode]
            assert row["pairs"] == pairs
            assert row["zero_mae_w"] == row["frozen_mae_w"]
            assert row["frozen_minus_zero_95_w"] == [0, 0]


def test_equal_error_mix_uses_paired_differences():
    d = s.crossover([1, 3], [-6, -6])
    assert d["cycling_share"] == 0.25
    assert d["mix_grid"][1]["specific_minus_default_w"] == 0
    assert d["mix_grid"][1]["specific_better_people"] == 1
    with pytest.raises(ValueError, match="reversal"):
        s.crossover([1, 1], [3, 2])
    with pytest.raises(ValueError, match="paired"):
        s.crossover([1, 1], [-3])
    with pytest.raises(ValueError, match="Incomplete"):
        s.case_mix(np.array([1, 1, 1, 1]), np.array([0, 0, 0, 3]), np.ones((4, 3, 12)))


def test_crossover_agrees_with_activity_results():
    data = json.loads(s.REPORT.read_text())
    for label, mix in data["case_mix"].items():
        groups = data["groups"] if label == "30s" else data["sensitivity"][label]
        a, b = [groups[k]["specific_minus_default_w"] for k in ("walking", "cycling")]
        assert mix["cycling_share"] == pytest.approx(a / (a - b), abs=1e-6)
        for cell in mix["mix_grid"]:
            p = cell["cycling_percent"] / 100
            assert cell["specific_minus_default_w"] == pytest.approx(
                a * (1 - p) + b * p, abs=1.1e-6
            )
