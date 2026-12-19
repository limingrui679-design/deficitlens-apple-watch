"""Replay the recorded and reconstructed BMI contracts on the same WEEE observations."""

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
from deficitlens.data.weee import (
    load_apple_watch_metrics,
    load_protocol,
    load_weee_seconds,
    protocol_intervals,
    window_weee_seconds,
)
from deficitlens.schemas import GROUP_COLUMN as ID
from deficitlens.schemas import TARGET_COLUMN as Y
from transfer.forward import FEATURES, align_clock, fit_model, schedule, simple_controls
from transfer.profile.clock import check_schedule, schedule_grid
from transfer.sensors import DIGEST, HR, KEYS, ROOT, partition

DEST = Path(__file__).with_name("results.json")
BMI = "bmi"
BASE = "reported"
TOL = 1e-8


def calculated(frame):
    """Clinical BMI formula, without display rounding or correction of the source."""
    keys = ["height_cm", "weight_kg", BMI]
    if not np.isfinite(frame[keys]).all().all() or (frame[keys] <= 0).any().any():
        raise ValueError("Positive, finite profile measurements required")
    if frame.groupby(ID)[keys].nunique().gt(1).any().any():
        raise ValueError("Profile changed within participant")
    return frame.weight_kg / (frame.height_cm / 100).pow(2)


def profile(frame):
    rows = frame.drop_duplicates(ID)
    delta = (calculated(frame).loc[rows.index] - rows.bmi).abs()
    return {
        "people": len(rows),
        "within_0.05": int((delta <= 0.05).sum()),
        "over_0.5": int((delta > 0.5).sum()),
        "largest_absolute_difference": round(float(delta.max()), 6),
        "median_absolute_difference": round(float(delta.median()), 6),
    }


def scenarios(frame):
    """Feature perturbations only. No trial labels, test statistics, or cohort-fitted proxies."""
    if not frame.index.is_unique or frame[ID].isna().any():
        raise ValueError("Invalid pairing")
    original = frame.loc[:, FEATURES].copy()
    derived = original.assign(bmi=calculated(frame))
    missing = original.copy()
    missing[HR] = np.nan
    missing["apple_hr_missing_fraction"] = 1.0
    return {
        BASE: original,
        "derived_at_entry": derived,
        "rounded_at_entry": derived.assign(bmi=derived.bmi.round(1)),
        "large_differences_only": original.assign(
            bmi=original.bmi.mask((derived.bmi - original.bmi).abs() > 0.5, derived.bmi)
        ),
        "hr_unavailable": missing,
        "fat_unavailable": original.assign(body_fat_pct=np.nan),
        "combined_stress": missing.assign(body_fat_pct=np.nan, bmi=derived.bmi),
    }


def isolate(frame, train, test):
    people = frame[ID]
    if (train & test).any() or set(people[train]) & set(people[test]):
        raise ValueError("Participant overlap")
    if not train.any() or not test.any():
        raise ValueError("Empty partition")
    if not set(FEATURES).isdisjoint({Y, ID, "window_start", "protocol_met", "protocol_speed"}):
        raise ValueError("Outcome or design column in estimator")


def predict(frame, settings, *, chronological, independent=None):
    """Change only BMI for the refit. The other perturbations use the original frozen model."""
    variants = scenarios(frame)
    rebuilt = frame.assign(bmi=variants["derived_at_entry"].bmi)
    people = frame[ID].to_numpy()
    if chronological:
        earlier, _ = next(schedule(frame, False))
        plans = [(earlier, ~earlier)]
    else:
        plans = [partition(people, i, settings) for i in range(len(np.unique(people)))]
    outputs = []
    for i, (train, test) in enumerate(plans):
        isolate(frame, train, test)
        if (
            chronological
            and frame.loc[train, "window_end"].max() > frame.loc[test, "window_start"].min()
        ):
            raise ValueError("A later trial entered the frozen fit")
        if not chronological and (
            len(set(people[train])),
            len(set(people[test])),
            len(set(people[~(train | test)])),
        ) != (12, 1, 4):
            raise ValueError("Unexpected development, test or calibration allocation")
        cfg = settings.model_copy(update={"seed": settings.seed + i * 10_007})
        model = fit_model(frame.loc[train], cfg)
        part = pd.DataFrame(index=frame.index[test])
        for name, features in variants.items():
            part[name] = model.predict(features.loc[test])
        if independent is not None:
            if not chronological or not frame[KEYS].equals(independent[KEYS]):
                raise ValueError("Schedule pairing failed")
            new = independent[FEATURES]
            part["scheduled_entry"] = model.predict(new.loc[test])
            part["scheduled_raw"] = new.loc[test, "apple_active_kcal_min"]
            uniform = fit_model(
                new.loc[train].assign(**{Y: frame.loc[train, Y], ID: frame.loc[train, ID]}), cfg
            )
            part["scheduled_both"] = uniform.predict(new.loc[test])
            merged = new.assign(bmi=rebuilt.bmi)
            part["scheduled_plus_derived_entry"] = model.predict(merged.loc[test])
            joint = fit_model(
                merged.loc[train].assign(**{Y: frame.loc[train, Y], ID: frame.loc[train, ID]}), cfg
            )
            part["scheduled_plus_derived_both"] = joint.predict(merged.loc[test])
        refit = fit_model(rebuilt.loc[train], cfg)
        part["derived_both"] = refit.predict(variants["derived_at_entry"].loc[test])
        part["raw"] = frame.loc[test, "apple_active_kcal_min"]
        part["family_median"] = simple_controls(
            frame.loc[train], frame.loc[test, ["activity_family", "apple_active_kcal_min"]]
        ).activity_only
        outputs.append(part)
    result = pd.concat(outputs, verify_integrity=True).sort_index()
    if (not chronological and len(result) != len(frame)) or not np.isfinite(
        result.to_numpy()
    ).all():
        raise ValueError("Incomplete forecast coverage")
    return result


def compare(scores, frame):
    if not scores.index.equals(frame.index) or not frame.index.is_unique:
        raise ValueError("Windows differ")
    losses = scores.sub(frame[Y], axis=0).abs()
    if not np.isfinite(losses.to_numpy()).all():
        raise ValueError("Invalid paired loss")
    person = losses.groupby(frame[ID]).mean()
    days = frame.groupby(ID).window_start.first().dt.normalize()
    if (
        days.nunique() < 2
        or frame.window_start.isna().any()
        or frame.groupby(ID)
        .window_start.apply(lambda times: times.dt.normalize().nunique())
        .ne(1)
        .any()
    ):
        raise ValueError("Need multiple scoring dates")

    def contrast(a, b):
        diff = person[a] - person[b]
        dropped = [diff[days != day].mean() for day in days.unique()]
        return {
            "delta": round(float(diff.mean()), 6),
            "omit_date": [round(float(v), 6) for v in (min(dropped), max(dropped))],
            "better": int((diff < -TOL).sum()),
            "tied": int((diff.abs() <= TOL).sum()),
            "worse": int((diff > TOL).sum()),
        }

    change = scores.sub(scores[BASE], axis=0).abs()
    grid_comparisons = {}
    if "scheduled_raw" in scores:
        grid_comparisons = {
            k: contrast(k, "scheduled_raw")
            for k in scores
            if k.startswith("scheduled_") and k != "scheduled_raw"
        }
    return {
        "windows": len(scores),
        "versus_scheduled_raw": grid_comparisons,
        "people": len(person),
        "dates": int(days.nunique()),
        "person_mae": person.mean().round(6).to_dict(),
        "window_mae": losses.mean().round(6).to_dict(),
        "versus_reported": {k: contrast(k, BASE) for k in scores if k != BASE},
        "versus_family_median": {
            k: contrast(k, "family_median") for k in scores if k != "family_median"
        },
        "versus_raw": {k: contrast(k, "raw") for k in scores if k != "raw"},
        "change_from_reported": {
            k: {
                "windows_over_0.1": int((change[k] > 0.1).sum()),
                "maximum_abs": round(float(change[k].max()), 6),
            }
            for k in scores
            if k not in {BASE, "raw", "family_median"}
        },
    }


def summarise_hr(frame):
    absent = frame.apple_hr_missing_fraction
    return {
        "empty": int((absent == 1).sum()),
        "partial": int(((absent > 0) & (absent < 1)).sum()),
        "complete": int((absent == 0).sum()),
        "people_always_empty": int((absent.groupby(frame[ID]).min() == 1).sum()),
    }


def panels(path, settings):
    cfg = settings.data
    if checksum(path, "md5") != DIGEST or cfg.stride_seconds != 30 or cfg.window_seconds != 30:
        raise ValueError("Expected pinned WEEE and 30-second grid")
    seconds, _ = load_weee_seconds(path, cfg)
    with ZipFile(path) as z:
        energy, heart = load_apple_watch_metrics(z)
        protocol = load_protocol(z)
    clock = align_clock(seconds, heart, 30, cfg.apple_hr_tolerance_seconds)
    pd.testing.assert_series_equal(
        clock.retrospective, seconds.apple_hr_bpm, check_names=False, check_exact=True
    )
    original = window_weee_seconds(seconds, cfg)
    close = window_weee_seconds(seconds.assign(apple_hr_bpm=clock.close), cfg)
    pd.testing.assert_frame_equal(
        original.drop(columns=HR), close.drop(columns=HR), check_exact=True
    )
    ends = {
        (str(row.Participant), phase.activity): phase.end
        for _, row in protocol.iterrows()
        for phase in protocol_intervals(row)[0]
    }
    tag = seconds[[ID, "activity"]].assign(window_start=clock.left)
    keep = pd.MultiIndex.from_frame(tag).isin(pd.MultiIndex.from_frame(original[KEYS]))
    if seconds.timestamp.duplicated().any():
        raise ValueError("Overlapping participant clocks")
    spans = seconds.groupby(ID).timestamp.agg(["min", "max"]).sort_values("min")
    gap = float((spans["min"] - spans["max"].shift(1)).dt.total_seconds().min())
    if gap <= 2 * cfg.apple_hr_tolerance_seconds:
        raise ValueError("Heart-rate tolerance could bridge participants")
    scheduled = sum(
        int(
            (
                min(x.window_end, ends[(x.participant_id, x.activity)]) - x.window_start
            ).total_seconds()
        )
        for x in original.itertuples()
    )
    if scheduled < int(keep.sum()):
        raise ValueError("Unexpected timestamps")
    independent, diagnosis = check_schedule(
        close, schedule_grid(protocol), energy, heart, seconds, cfg
    )
    if (
        scheduled != diagnosis["scheduled_seconds_for_scored_windows"]
        or int(keep.sum()) != diagnosis["reference_rows_for_scored_windows"]
    ):
        raise ValueError("Support accounting mismatch")
    future_folds = 0
    for i in range(original[ID].nunique()):
        train, test = partition(original[ID].to_numpy(), i, settings)
        future_folds += int(
            original.loc[train, "window_end"].max() > original.loc[test, "window_start"].min()
        )
    return (
        original,
        close,
        independent,
        {
            "development_folds_including_later_data": future_folds,
            "protocol_only_clock": diagnosis,
            "retained_seconds": int(keep.sum()),
            "scheduled_in_phase_seconds": scheduled,
            "seconds_clipped_by_protocol_end": len(original) * 30 - scheduled,
            "in_phase_seconds_without_reference_row": scheduled - int(keep.sum()),
            "short_windows": int(
                (
                    original.window_end
                    > pd.Series(
                        [ends[(x.participant_id, x.activity)] for x in original.itertuples()]
                    )
                ).sum()
            ),
            "minimum_interparticipant_gap_seconds": int(gap),
            "retrospective_hr": summarise_hr(original),
            "close_hr": summarise_hr(close),
            "matches_at_or_after_window_end": int(clock.loc[keep].outside.sum()),
            "windows_using_later_hr": int(clock.loc[keep & clock.outside, "left"].nunique()),
            "energy_coverage_below_one": int((original.apple_energy_observed_fraction < 1).sum()),
        },
    )


def confirm_original(frame, scores):
    old = pd.read_csv(
        ROOT / "artifacts/verified/tables/loso_predictions.csv", parse_dates=["window_start"]
    )
    if len(scores) != len(old) or not scores.index.equals(frame.index):
        raise ValueError("Unexpected evaluation support")
    joined = frame[KEYS].merge(old, on=KEYS, validate="1:1", how="left", sort=False)
    for a, b in [
        (frame[Y], joined.y_true),
        (scores.raw, joined.apple_raw),
        (scores[BASE], joined.ensemble),
    ]:
        np.testing.assert_allclose(a, b, atol=1e-5, rtol=0, equal_nan=False)


def run(path):
    settings = load_settings(ROOT / "configs/default.yml")
    original, close, independent, clock = panels(path, settings)
    first, _ = next(schedule(close, False))
    late = close.loc[~first]
    forecast = predict(close, settings, chronological=True, independent=independent)
    future = compare(forecast, late)
    anchor = json.loads((ROOT / "transfer/forward.json").read_text())["frozen"]["person_mae"]
    for a, b in ((BASE, "close"), ("family_median", "activity_only"), ("raw", "raw")):
        np.testing.assert_allclose(future["person_mae"][a], anchor[b], atol=1e-5, rtol=0)
    results = {
        "weee_md5": DIGEST,
        "profiles": {
            "all": profile(original),
            "early": profile(close.loc[first]),
            "later": profile(late),
        },
        "timing": clock,
        "forward_close": future,
    }
    print(future["person_mae"], flush=True)
    estimated = predict(original, settings, chronological=False)
    confirm_original(original, estimated)
    results["retrospective_loso"] = compare(estimated, original)
    if len(original) != 811 or len(late) != 449 or late[ID].nunique() != 10:
        raise ValueError("Unexpected reference population")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--input", type=Path, default=os.environ.get("DEFICITLENS_WEEE_ARCHIVE"))
    args = parser.parse_args()
    if not args.input:
        parser.error("Set DEFICITLENS_WEEE_ARCHIVE or --input")
    report = run(args.input)
    if args.check:
        if json.loads(DEST.read_text()) != report:
            raise ValueError("Profile audit differs from archived results")
    else:
        DEST.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(report["retrospective_loso"]["person_mae"])
