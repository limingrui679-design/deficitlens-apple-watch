"""Replay Apple-trained models with heart rate from concurrent WEEE devices."""

import argparse
import json
import os
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

from deficitlens.config import load_settings
from deficitlens.data.registry import checksum
from deficitlens.data.weee import load_weee_seconds, window_weee_seconds
from deficitlens.evaluation.benchmark import _calibration_groups
from deficitlens.models.ensemble import GroupStackedRegressor
from deficitlens.schemas import (
    APPLE_ONLY_NUMERIC_FEATURES,
    CATEGORICAL_FEATURES,
    GROUP_COLUMN,
    TARGET_COLUMN,
)

ROOT = Path(__file__).resolve().parents[1]
DIGEST = "23e411c566f1c734e74e23fa76bd1ab0"
KEYS = [GROUP_COLUMN, "activity", "window_start"]
HR = [k for k in APPLE_ONLY_NUMERIC_FEATURES if k.startswith("apple_hr_")]


def zephyr(samples, archive):
    """Nearest timestamp per person; 1 Hz data, no borrowing beyond one second."""
    result = pd.Series(index=samples.index, dtype=float)
    for person, block in samples.groupby(GROUP_COLUMN):
        (name,) = [
            n
            for n in archive.namelist()
            if n.startswith(f"dataset/{person}/ZEPHYR/") and n.endswith("_Summary.csv")
        ]
        with archive.open(name) as f:
            stream = pd.read_csv(f, usecols=["Time", "HR"])
        stream["timestamp"] = pd.to_datetime(stream.Time, format="%d/%m/%Y %H:%M:%S.%f")
        ordered = block.sort_values("timestamp")
        aligned = pd.merge_asof(
            ordered[["timestamp"]],
            stream.sort_values("timestamp"),
            on="timestamp",
            direction="nearest",
            tolerance=pd.Timedelta(seconds=1),
        )
        result.loc[ordered.index] = aligned.HR.to_numpy()
    return result


def panels(path, config):
    if checksum(path, "md5") != DIGEST:
        raise ValueError("Expected the registered WEEE archive")
    seconds, _ = load_weee_seconds(path, config)
    with ZipFile(path) as z:
        streams = {"Wahoo": seconds.wahoo_hr_bpm, "Zephyr": zephyr(seconds, z)}
    panels = {"Apple": window_weee_seconds(seconds, config)}
    # Hold the Apple observation mask fixed to separate availability from BPM changes.
    for name, values in list(streams.items()):
        streams[name + "_masked"] = values.where(seconds.apple_hr_bpm.notna())
    for name, values in streams.items():
        swapped = seconds.assign(apple_hr_bpm=values.where(values > 0))
        frame = window_weee_seconds(swapped, config)
        pd.testing.assert_frame_equal(panels["Apple"].drop(columns=HR), frame.drop(columns=HR))
        panels[name] = frame
    return panels


def partition(groups, index, settings):
    test = groups == np.unique(groups)[index]
    cal = _calibration_groups(
        groups[~test], settings.model.calibration_group_fraction, seed=settings.seed + index * 997
    )
    develop = ~test & ~np.isin(groups, list(cal))
    return develop, test


def predict(frames, settings):
    apple = frames["Apple"]
    groups = apple[GROUP_COLUMN].to_numpy()
    predictions = apple[KEYS].copy()
    predictions["reference"] = apple[TARGET_COLUMN]
    predictions["raw"] = apple.apple_active_kcal_min
    for fold in range(len(np.unique(groups))):
        dev, test = partition(groups, fold, settings)
        model = GroupStackedRegressor(
            model_names=list(settings.model.ensemble_models),
            numeric_features=list(APPLE_ONLY_NUMERIC_FEATURES),
            categorical_features=list(CATEGORICAL_FEATURES),
            inner_group_folds=settings.model.inner_group_folds,
            seed=settings.seed + fold * 10_007,
        ).fit(apple.loc[dev], apple.loc[dev, TARGET_COLUMN].to_numpy(), groups[dev])
        for name, frame in frames.items():
            predictions.loc[test, name] = model.predict(frame.loc[test])
    old = pd.read_csv(
        ROOT / "artifacts/verified/tables/loso_predictions.csv", parse_dates=["window_start"]
    )
    joined = predictions.merge(
        old[[*KEYS, "ensemble", "y_true", "apple_raw"]], on=KEYS, validate="1:1", how="left"
    )
    if len(old) != len(joined):
        raise ValueError("Different participant-window support")
    for a, b in [("reference", "y_true"), ("raw", "apple_raw"), ("Apple", "ensemble")]:
        np.testing.assert_allclose(joined[a], joined[b], atol=1e-5, rtol=0, equal_nan=False)
    return predictions


def score(predictions, suffix=""):
    cols = ["raw", "Apple", "Wahoo" + suffix, "Zephyr" + suffix]
    errors = predictions[cols].sub(predictions.reference, axis=0).abs()
    errors.columns = ["raw", "Apple", "Wahoo", "Zephyr"]
    if not np.isfinite(errors).all().all():
        raise ValueError("Missing error")
    means = errors.groupby(predictions[GROUP_COLUMN]).mean()
    changes = means[["Wahoo", "Zephyr"]].sub(means.Apple, axis=0)
    removed = (changes.sum() - changes) / (len(means) - 1)
    return {
        "windows": len(errors),
        "people": len(means),
        "person_mae": means.mean().round(6).to_dict(),
        "window_mae": errors.mean().round(6).to_dict(),
        "better_than_apple": (changes < 0).sum().to_dict(),
        "drop_one_min_delta": removed.min().round(6).to_dict(),
        "drop_one_max_delta": removed.max().round(6).to_dict(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    settings = load_settings(ROOT / "configs/default.yml")
    frames = panels(Path(os.environ["DEFICITLENS_WEEE_ARCHIVE"]), settings.data)
    pred = predict(frames, settings)
    rates = pd.DataFrame(
        {
            name: f.apple_hr_missing_fraction
            for name, f in frames.items()
            if not name.endswith("_masked")
        }
    )
    out = {
        "weee_md5": DIGEST,
        "features_swapped": HR,
        "windows_with_half_or_more_hr": (rates <= 0.5).sum().to_dict(),
        "all": score(pred),
        "apple_availability": score(pred, "_masked"),
        "masked_extra_missing": {
            k: int((frames[k + "_masked"].apple_hr_missing_fraction > rates.Apple).sum())
            for k in ("Wahoo", "Zephyr")
        },
        "matched": score(pred.loc[(rates <= 0.5).all(axis=1)]),
        "activities": {key: score(block) for key, block in pred.groupby("activity")},
    }
    dest = Path(__file__).with_name("sensors.json")
    if args.check:
        if out != json.loads(dest.read_text()):
            raise ValueError("Aggregate sensor audit changed")
    else:
        dest.write_text(json.dumps(out, indent=2, allow_nan=False) + "\n")
    print(out["all"])


if __name__ == "__main__":
    main()
