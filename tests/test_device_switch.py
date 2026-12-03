"""Regression checks for held-out-person, cross-brand session calibration."""

import csv
import json
import os
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest

from deficitlens.evaluation import device_switch as sw


def test_whole_person_holdout_and_error_direction():
    rows = [
        sw.Session(i, float(v), {"A": float(v + 5), "B": float(v + 10)})
        for i, v in enumerate([5, 10, 20, 40])
    ]
    preds = sw.replay(rows, "A", "B")
    assert [p.transferred for p in preds] == [10, 15, 25, 45]
    assert [p.target_fitted for p in preds] == [5, 10, 20, 40]
    changed = rows.copy()
    changed[0] = replace(rows[0], criterion=555, watches={"A": 818, "B": 15})
    alternate = sw.replay(changed, "A", "B")[0]
    assert replace(alternate, observed=preds[0].observed) == preds[0]
    score = sw.compare(rows, "A", "B")
    assert score["improved"] == 4
    assert score["drop_person_min_gain"] == score["mean_gain_over_raw"] == 5
    assert sw.held_out_prediction(rows, 1, "A", "B")[:2] == (0, 0)


def test_bad_cohort_or_release_fails(tmp_path):
    r = sw.Session(1, 100, {"A": 115})
    for rows in ([r], [r, r]):
        with pytest.raises(ValueError, match="unique"):
            sw.replay(rows, "A", "A")
    f = tmp_path / "raw.xlsx"
    f.write_bytes(b"wrong release")
    with pytest.raises(ValueError, match="checksum"):
        sw.session_panel(f)


def test_partial_measurements_keep_their_own_pair(tmp_path, monkeypatch):
    columns = {"Participant": [1, 2, 3, 4, 5, 58], "K5 (Cal)": [7, 10, 12, 18, None, 20]}
    for j, device in enumerate(sw.DEVICES):
        columns[f"{device} (Cal)"] = [6 + j, 12 + j, 13 + j, 19 + j, 10, 20]
    columns["Apple (Cal)"][0] = None
    f = tmp_path / "example.xlsx"
    pd.DataFrame(columns).to_excel(f, index=False)
    monkeypatch.setattr(sw, "SOURCE_HASH", sw.checksum(f))
    sessions, counts = sw.session_panel(f)
    assert counts["with_all_four"] == 3 and counts["with_criterion"] == 4
    result = sw.analyse(sessions)
    lookup = {(v["panel"], v["source"], v["target"]): v["participants"] for v in result}
    assert lookup["four_device", "Garmin", "Samsung"] == 3
    assert lookup["available_pair", "Garmin", "Samsung"] == 4
    assert lookup["available_pair", "Apple", "Samsung"] == 3
    p = tmp_path / "results"
    with patch("sys.argv", ["device_switch", str(f), "--output", str(p)]):
        sw.main()
    assert json.loads((p / "device_switch_counts.json").read_text()) == counts
    assert len(list(csv.DictReader((p / "device_switch.csv").read_text().splitlines()))) == 32


def reference_errors(data, source, target):
    """Independently compute every leave-one-out median by masking the full NumPy matrix."""
    k5 = data["K5 (Cal)"].to_numpy(dtype=float)
    x = data[target].to_numpy(dtype=float)
    idx = np.arange(len(k5))
    train = idx[:, None] != idx

    def train_median(values):
        return np.nanmedian(np.where(train, values, np.nan), axis=1)

    migrated = np.maximum(0, x + train_median(k5 - data[source].to_numpy(dtype=float)))
    native = np.maximum(0, x + train_median(k5 - x))
    errs = [np.abs(p - k5) for p in (x, migrated, native, train_median(k5))]
    return errs, migrated - k5


@pytest.mark.integration
def test_two_independent_reconstructions_match_every_published_result():
    path = os.environ.get("DEFICITLENS_PAIRED_WORKBOOK")
    if not path:
        pytest.skip("Pass a public PAEE workbook to run the full cross-device audit")
    f = Path(path)
    raw = pd.read_excel(f)
    raw.columns = raw.columns.str.strip()
    raw = raw[raw["Participant"] != 58]
    snapshot = Path(__file__).parents[1] / "artifacts/verified/tables"
    with (snapshot / "device_switch.csv").open() as stream:
        expected = list(csv.DictReader(stream))
    records, counts = sw.session_panel(f)
    assert counts == json.loads((snapshot / "device_switch_counts.json").read_text())
    reports = sw.analyse(records)
    keys = {(r["panel"], r["source"], r["target"]) for r in expected}
    assert len(reports) == len(expected) == len(keys) == 32
    metrics = ("raw_mae", "transferred_mae", "target_fitted_mae", "no_watch_mae")
    for published, report in zip(expected, reports, strict=True):
        for k, v in report.items():
            if isinstance(v, str):
                assert published[k] == v
            else:
                assert float(published[k]) == pytest.approx(v, abs=9e-9, rel=0)
        source, target = [f"{published[k]} (Cal)" for k in ("source", "target")]
        cols = (
            [f"{d} (Cal)" for d in sw.DEVICES]
            if published["panel"] == "four_device"
            else [source, target]
        )
        data = raw.dropna(subset=["K5 (Cal)", *cols])
        errors, signed = reference_errors(data, source, target)
        gain = errors[0] - errors[1]
        assert len(data) == int(published["participants"])
        independent = dict(zip(metrics, [np.mean(e) for e in errors], strict=True))
        independent.update(
            mean_gain_over_raw=gain.mean(),
            median_transfer_bias=np.median(signed),
            improved=np.sum(gain > 0),
            tied=np.sum(gain == 0),
            worsened=np.sum(gain < 0),
        )
        influence = []
        for i in data.index:
            error, _ = reference_errors(data.drop(i), source, target)
            influence.append(np.mean(error[0] - error[1]))
        independent.update(drop_person_min_gain=min(influence), drop_person_max_gain=max(influence))
        for k, value in independent.items():
            assert float(published[k]) == pytest.approx(value, abs=9e-9, rel=0)
