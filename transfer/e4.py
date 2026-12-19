"""Replay the original Apple stack with synchronized Empatica E4 wrist heart rate."""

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
from deficitlens.schemas import GROUP_COLUMN
from transfer.sensors import DIGEST, HR, ROOT, predict

METHODS = ["raw", "Apple", "E4", "E4_masked", "E4_fill"]
REPEATS = 20_000
SEED = 20260820


def align(samples, archive):
    """Map the E4's native one-second UTC clock to the same person's exact timestamps."""
    result = pd.Series(index=samples.index, dtype=float)
    for person, block in samples.groupby(GROUP_COLUMN):
        with archive.open(f"dataset/{person}/E4/HR.csv") as f:
            epoch = float(f.readline())
            hz = float(f.readline())
            if hz != 1.0 or not epoch.is_integer():
                raise ValueError("Expected a 1 Hz E4 stream starting on a UTC second")
            bpm = np.loadtxt(f, ndmin=1)
        if bpm.ndim != 1 or not np.isfinite(bpm).all() or (bpm <= 0).any():
            raise ValueError("Expected a single column of positive, finite E4 heart rates")
        start = pd.to_datetime(epoch, unit="s", utc=True).tz_localize(None)
        clock = pd.date_range(start, periods=len(bpm), freq="s")
        result.loc[block.index] = block.timestamp.map(pd.Series(bpm, index=clock))
    if result.isna().any():
        raise ValueError("Incomplete E4 overlap with WEEE seconds")
    return result


def panels(path, config):
    if checksum(path, "md5") != DIGEST:
        raise ValueError("Expected the registered WEEE archive")
    seconds, _ = load_weee_seconds(path, config)
    with ZipFile(path) as archive:
        bpm = align(seconds, archive)
    apple = window_weee_seconds(seconds, config)
    frames = {"Apple": apple}
    for name, values in [
        ("E4", bpm),
        ("E4_masked", bpm.where(seconds.apple_hr_bpm.notna())),
        ("E4_fill", seconds.apple_hr_bpm.fillna(bpm)),
    ]:
        frame = window_weee_seconds(seconds.assign(apple_hr_bpm=values), config)
        pd.testing.assert_frame_equal(
            apple.drop(columns=HR), frame.drop(columns=HR), check_exact=True
        )
        frames[name] = frame
    for name in ("E4", "E4_fill"):
        np.testing.assert_array_equal(frames[name].apple_hr_missing_fraction, 0)
    np.testing.assert_array_equal(
        frames["E4_masked"].apple_hr_missing_fraction, apple.apple_hr_missing_fraction
    )
    return frames


def contrasts(means):
    """Resample complete paired person-level error vectors, never individual windows."""
    changes = means[["E4", "E4_masked", "E4_fill"]].sub(means.Apple, axis=0)
    changes["E4_minus_masked"] = means.E4 - means.E4_masked
    changes["E4_minus_fill"] = means.E4 - means.E4_fill
    differences = changes.to_numpy()
    n = len(means)
    draws = np.random.default_rng(SEED).integers(0, n, size=(REPEATS, n))
    intervals = np.quantile(differences[draws].mean(axis=1), [0.025, 0.975], axis=0)
    return {
        key: {
            "delta": round(float(changes[key].mean()), 6),
            "better": int((changes[key] < -1e-10).sum()),
            "tied": int((changes[key].abs() <= 1e-10).sum()),
            "paired_95": intervals[:, j].round(6).tolist(),
        }
        for j, key in enumerate(changes)
    }


def score(pred, *, paired=False):
    errors = pred[METHODS].sub(pred.reference, axis=0).abs()
    if errors.empty or not np.isfinite(errors.to_numpy()).all():
        raise ValueError("Expected complete paired predictions")
    means = errors.groupby(pred[GROUP_COLUMN]).mean()
    result = {
        "people": len(means),
        "windows": len(pred),
        "person_mae": means.mean().round(6).to_dict(),
    }
    if paired:
        result["window_mae"] = errors.mean().round(6).to_dict()
        result["contrasts"] = contrasts(means)
    return result


def support(missing):
    if not missing.between(0, 1).all():
        raise ValueError("Invalid Apple heart-rate coverage")
    return {
        "none": missing == 1,
        "below_half": (missing < 1) & (missing > 0.5),
        "half_to_partial": (missing <= 0.5) & (missing > 0),
        "complete": missing == 0,
    }


def matched_coverage(pred, masks):
    """Compare no vs full Apple HR in the same person and activity phase, where possible."""
    index = [pred[GROUP_COLUMN], pred.activity]
    errors = pred[["Apple", "E4"]].sub(pred.reference, axis=0).abs()
    deltas = errors.E4 - errors.Apple
    pairs = pd.DataFrame(
        {label: deltas.where(masks[label]).groupby(index).mean() for label in ("none", "complete")}
    ).dropna()
    if pairs.empty:
        return {"people": 0, "person_phases": 0}
    means = pairs.groupby(level=0).mean()
    return {
        "people": len(means),
        "person_phases": len(pairs),
        "E4_minus_Apple": means.mean().round(6).to_dict(),
    }


def summarize(pred, missing):
    masks = support(missing)
    if not pred.index.equals(missing.index):
        raise ValueError("Panel indices do not match")
    # Boundary cases make the two missingness controls independently testable.
    for key, comparisons in [
        ("none", [("E4_masked", "Apple"), ("E4_fill", "E4")]),
        ("complete", [("E4_masked", "E4"), ("E4_fill", "Apple")]),
    ]:
        for a, b in comparisons:
            np.testing.assert_allclose(
                pred.loc[masks[key], a], pred.loc[masks[key], b], atol=1e-10, rtol=0
            )
    return {
        "weee_md5": DIGEST,
        "features_swapped": HR,
        "bootstrap": {"unit": "person", "repeats": REPEATS, "seed": SEED},
        "all": score(pred, paired=True),
        "apple_hr_coverage": {key: score(pred.loc[m]) for key, m in masks.items()},
        "matched_coverage": matched_coverage(pred, masks),
        "activities": {label: score(rows) for label, rows in pred.groupby("activity")},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    settings = load_settings(ROOT / "configs/default.yml")
    frames = panels(Path(os.environ["DEFICITLENS_WEEE_ARCHIVE"]), settings.data)
    pred = predict(frames, settings)
    result = summarize(pred, frames["Apple"].apple_hr_missing_fraction)
    path = Path(__file__).with_suffix(".json")
    if args.check:
        if result != json.loads(path.read_text()):
            raise ValueError("E4 replay changed")
    else:
        path.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(result["all"])


if __name__ == "__main__":
    main()
