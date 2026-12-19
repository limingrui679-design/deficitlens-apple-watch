"""Chronological wrist replay with explicit observation cutoffs, on paired WEEE windows."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

from deficitlens.config import load_settings
from deficitlens.data.registry import checksum
from deficitlens.data.weee import load_apple_watch_metrics, load_weee_seconds, window_weee_seconds
from deficitlens.models.baselines import cohort_affine_fit, cohort_affine_predict, protocol_met
from deficitlens.models.ensemble import GroupStackedRegressor
from deficitlens.schemas import (
    APPLE_ONLY_NUMERIC_FEATURES,
    CATEGORICAL_FEATURES,
    GROUP_COLUMN,
    TARGET_COLUMN,
)
from transfer.e4 import align
from transfer.sensors import DIGEST, HR, KEYS, ROOT

CLOCKS = ("retrospective", "close", "backward")
FEATURES = [*APPLE_ONLY_NUMERIC_FEATURES, *CATEGORICAL_FEATURES]


def align_clock(seconds, heart, window_seconds, tolerance):
    """Return three alignments. A reading on the right boundary belongs to the next window."""
    if not heart.timestamp.is_unique or not seconds.timestamp.is_unique:
        raise ValueError("Expected non-overlapping recording instants")
    length = pd.Timedelta(window_seconds, unit="s")
    observations = heart.rename(columns={"timestamp": "read_at"}).sort_values("read_at")
    ordered = seconds[["timestamp", "segment_start"]].sort_values("timestamp")
    span = ordered.timestamp - ordered.segment_start
    if span.min() < pd.Timedelta(0):
        raise ValueError("Observation outside its activity")
    ordered["left"] = ordered.segment_start + (span // length) * length
    ordered["end"] = ordered.left + length

    def match(direction):
        return pd.merge_asof(
            ordered,
            observations,
            left_on="timestamp",
            right_on="read_at",
            tolerance=pd.Timedelta(tolerance, unit="s"),
            direction=direction,
        ).set_axis(ordered.index)

    near = match("nearest")
    prev = match("backward")
    after = near.read_at >= near.end
    if (prev.read_at > prev.timestamp).any() or (
        near.read_at.where(~after, prev.read_at) >= near.end
    ).any():
        raise ValueError("Cutoff violated")
    out = near[["left", "end"]].copy()
    out["future"] = near.read_at > near.timestamp
    out["outside"] = after
    out["retrospective"] = near.apple_hr_bpm
    out["close"] = near.apple_hr_bpm.where(~after, prev.apple_hr_bpm)
    out["backward"] = prev.apple_hr_bpm
    return out.reindex(seconds.index)


def make_panels(path, config):
    if checksum(path, "md5") != DIGEST or config.stride_seconds != config.window_seconds:
        raise ValueError("Unexpected source or window grid")
    seconds, _ = load_weee_seconds(path, config)
    with ZipFile(path) as z:
        _, heart = load_apple_watch_metrics(z)
        second_sensor = align(seconds, z)
    info = align_clock(seconds, heart, config.window_seconds, config.apple_hr_tolerance_seconds)
    pd.testing.assert_series_equal(
        info.retrospective, seconds.apple_hr_bpm, check_names=False, check_exact=True
    )
    frames = {}
    for clock in CLOCKS:
        for fill in (False, True):
            stream = info[clock].fillna(second_sensor) if fill else info[clock]
            frame = window_weee_seconds(seconds.assign(apple_hr_bpm=stream), config)
            if frames:
                pd.testing.assert_frame_equal(
                    frame.drop(columns=HR),
                    frames["retrospective"].drop(columns=HR),
                    check_exact=True,
                )
            frames[clock + ("_fill" if fill else "")] = frame
    reference = frames["retrospective"]
    source = reference[KEYS].merge(
        pd.read_csv(
            ROOT / "artifacts/verified/tables/loso_predictions.csv", parse_dates=["window_start"]
        )[KEYS],
        how="outer",
        validate="1:1",
        indicator=True,
    )
    if len(source) != 811 or not source["_merge"].eq("both").all():
        raise ValueError("Different window support")
    tag = seconds[[GROUP_COLUMN, "activity"]].assign(window_start=info.left)
    keep = pd.MultiIndex.from_frame(tag).isin(pd.MultiIndex.from_frame(reference[KEYS]))
    logged = info.loc[keep]
    audit = {
        "seconds": len(logged),
        "windows": len(reference),
        "after_sample": int(logged.future.sum()),
        "outside_seconds": int(logged.outside.sum()),
        "outside_windows": int(logged.loc[logged.outside, "left"].nunique()),
        "recovered_by_fallback": int((logged.outside & logged.close.notna()).sum()),
        "clocks": {
            c: {
                "available_seconds": int(logged[c].notna().sum()),
                "empty_windows": int((frames[c].apple_hr_missing_fraction == 1).sum()),
            }
            for c in CLOCKS
        },
    }
    return frames, audit


def schedule(frame, expanding):
    """Day blocks prevent a subject or a later trial from entering training early."""
    dates = frame.window_start.dt.normalize()
    days = sorted(dates.unique())
    if (
        frame.groupby(GROUP_COLUMN).window_start.apply(lambda z: z.dt.normalize().nunique()) != 1
    ).any():
        raise ValueError("Participant spans multiple dates")
    offset = len(days) // 2
    if offset < 1 or dates.isna().any():
        raise ValueError("Insufficient dated observations")
    for pos in range(offset, len(days)):
        train = dates < days[pos if expanding else offset]
        test = dates == days[pos]
        if frame.loc[train, "window_end"].max() > frame.loc[test, "window_start"].min():
            raise ValueError("Session overlap across split")
        yield train, test


def fit_model(frame, settings):
    labels = frame[TARGET_COLUMN].to_numpy()
    model = GroupStackedRegressor(
        model_names=list(settings.model.ensemble_models),
        numeric_features=list(APPLE_ONLY_NUMERIC_FEATURES),
        categorical_features=list(CATEGORICAL_FEATURES),
        inner_group_folds=settings.model.inner_group_folds,
        seed=settings.seed,
    )
    model.fit(frame[FEATURES], labels, frame[GROUP_COLUMN].to_numpy())
    return model


def summarize(output):
    errors = output.drop(columns=[GROUP_COLUMN, "day", "target"]).sub(output.target, axis=0).abs()
    if not output.index.is_unique or not np.isfinite(errors.to_numpy()).all():
        raise ValueError("Each window must receive every prediction exactly once")
    group = output[GROUP_COLUMN]
    per = errors.groupby(group).mean()
    dates = output.groupby(GROUP_COLUMN).day.first()
    comparisons = {}
    for first, second in [
        ("close", "raw"),
        ("close", "affine"),
        ("close", "activity_only"),
        ("close", "activity_affine"),
        ("close", "retrospective"),
        ("close_fill", "close"),
        ("backward", "close"),
        ("backward_fill", "backward"),
    ]:
        delta = per[first] - per[second]
        drop = [float(delta[dates != day].mean()) for day in dates.unique()]
        comparisons[first + "_minus_" + second] = {
            "delta": round(float(delta.mean()), 6),
            "better": int((delta < -1e-9).sum()),
            "tied": int((delta.abs() <= 1e-9).sum()),
            "worse": int((delta > 1e-9).sum()),
            "omit_one_scoring_date": [round(min(drop), 6), round(max(drop), 6)],
        }
    return {
        "test_days": int(dates.nunique()),
        "test_people": len(per),
        "test_windows": len(output),
        "person_mae": per.mean().round(6).to_dict(),
        "window_mae": errors.mean().round(6).to_dict(),
        "contrasts": comparisons,
    }


def simple_controls(earlier, later):
    """Control for knowing the broad activity even when the watch adds little."""
    result = pd.DataFrame(
        index=later.index, columns=["activity_only", "activity_affine"], dtype=float
    )
    for family, block in later.groupby("activity_family", observed=True):
        history = earlier[earlier.activity_family == family]
        if history.empty:
            history = earlier
        result.loc[block.index, "activity_only"] = history[TARGET_COLUMN].median()
        coeff = cohort_affine_fit(history, history[TARGET_COLUMN].to_numpy())
        result.loc[block.index, "activity_affine"] = cohort_affine_predict(block, *coeff)
    return result


def replay(frames, settings, expanding):
    master = frames["close"]
    batches = []
    training = []
    fits = {}
    for j, (train, test) in enumerate(schedule(master, expanding)):
        earlier = master.loc[train]
        later = master.loc[test]
        training.append({"people": earlier[GROUP_COLUMN].nunique(), "windows": len(earlier)})
        part = later[[GROUP_COLUMN]].copy()
        part["day"] = j
        part["raw"] = later.apple_active_kcal_min
        part["met"] = protocol_met(later)
        affine = cohort_affine_fit(earlier, earlier[TARGET_COLUMN].to_numpy())
        part["affine"] = cohort_affine_predict(later, *affine)
        part = part.join(
            simple_controls(earlier, later[["activity_family", "apple_active_kcal_min"]])
        )
        for mode in CLOCKS:
            if expanding or j == 0:
                fits[mode] = fit_model(frames[mode].loc[train], settings)
            # Same Apple fit, same people, change only the channel at scoring time.
            for key in (mode, mode + "_fill"):
                part[key] = fits[mode].predict(frames[key].loc[test, FEATURES])
        part["target"] = later[TARGET_COLUMN]
        batches.append(part)
    return {"train": training, **summarize(pd.concat(batches))}


def compute(path):
    settings = load_settings(ROOT / "configs/default.yml")
    frames, audit = make_panels(path, settings.data)
    return {
        "source_md5": DIGEST,
        "timing": audit,
        "frozen": replay(frames, settings, False),
        "expanding": replay(frames, settings, True),
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true")
    result = compute(Path(os.environ["DEFICITLENS_WEEE_ARCHIVE"]))
    dst = Path(__file__).with_suffix(".json")
    if ap.parse_args().check:
        if json.loads(dst.read_bytes()) != result:
            raise SystemExit("Forward replay changed.")
    else:
        dst.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(result["timing"], result["frozen"]["person_mae"], result["expanding"]["person_mae"])
