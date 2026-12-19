"""A paired, calendar-held-out channel swap and sharp bounds for minute-only energy."""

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
from deficitlens.schemas import GROUP_COLUMN as ID
from deficitlens.schemas import TARGET_COLUMN as TARGET
from transfer.forward import FEATURES, align_clock, fit_model, schedule
from transfer.sensors import DIGEST, HR, ROOT

ENERGY = "apple_active_kcal_min"
FRACTION = "apple_energy_observed_fraction"
CHECK = Path(__file__).with_suffix(".json")


def streams(archive):
    folder = "dataset/Fitbit/Physical Activity/"

    def read(prefix):
        files = sorted(
            n
            for n in archive.namelist()
            if n.startswith(folder + prefix + "-") and n.endswith(".json")
        )
        rows = [row for f in files for row in json.loads(archive.read(f))]
        t = pd.to_datetime([row["dateTime"] for row in rows], format="%m/%d/%y %H:%M:%S")
        if t.has_duplicates or t.hasnans or len(t) == 0:
            raise ValueError("Expected one value per Fitbit timestamp")
        return t, [row["value"] for row in rows]

    t, values = read("heart_rate")
    heart = pd.DataFrame({"timestamp": t, "apple_hr_bpm": [r["bpm"] for r in values]})
    t, values = read("calories")
    energy = pd.Series(values, index=t, dtype=float).sort_index()
    if (t.second != 0).any() or not np.isfinite(energy).all() or energy.min() < 0:
        raise ValueError("Invalid minute calories")
    if not np.isfinite(heart.apple_hr_bpm).all() or heart.apple_hr_bpm.min() <= 0:
        raise ValueError("Invalid heart rate")
    return heart.sort_values("timestamp"), energy


def complete_minutes(seconds):
    """Require a full wall minute of unique, on-grid seconds from one participant and phase."""
    if (
        seconds.timestamp.duplicated().any()
        or seconds.timestamp.isna().any()
        or not (seconds.timestamp == seconds.timestamp.dt.floor("s")).all()
    ):
        raise ValueError("Expected distinct whole seconds")
    minutes = seconds.timestamp.dt.floor("min")
    block = seconds.groupby(minutes)
    good = block[TARGET].transform("count").eq(60)
    for col in (ID, "activity", "segment_start"):
        good &= block[col].transform("nunique").eq(1) & block[col].transform("count").eq(60)
    data = seconds.loc[good].copy().sort_values("timestamp")
    data["segment_start"] = minutes.loc[data.index]
    if data.empty or not np.isfinite(data[TARGET]).all():
        raise ValueError("No valid minute panel")
    return data.reset_index(drop=True)


def bounds(rate, y):
    """Sharp interval for the mean absolute loss on two nonnegative half-minute rates."""
    m = np.asarray(rate, dtype=float)
    y = np.asarray(y, dtype=float)
    if (
        m.ndim != 1
        or not m.size
        or y.shape != (m.size, 2)
        or not np.isfinite(y).all()
        or not np.isfinite(m).all()
        or y.min() < 0
        or m.min() < 0
    ):
        raise ValueError("Need one nonnegative rate and two targets per minute")
    # The mean rate fixes the absolute mean residual. A proportional split attains it.
    low = np.abs(m - y.mean(axis=1))
    # A convex loss reaches a maximum at an endpoint of [0, 2m].
    high = np.maximum(np.abs(2 * m - y[:, 0]) + y[:, 1], np.abs(2 * m - y[:, 1]) + y[:, 0]) / 2
    return low, high


def features(seconds, heart, data, duration):
    cfg = data.model_copy(
        update={
            "window_seconds": duration,
            "stride_seconds": duration,
            "minimum_window_coverage": 1.0,
        }
    )
    close = align_clock(seconds, heart, duration, cfg.apple_hr_tolerance_seconds).close
    return (
        window_weee_seconds(seconds.assign(apple_hr_bpm=close), cfg)
        .sort_values("window_start")
        .reset_index(drop=True)
    )


def pair(a, b):
    if len(a) != len(b) or not a.index.equals(b.index):
        raise ValueError("Different panels")
    pd.testing.assert_frame_equal(a.drop(columns=HR), b.drop(columns=HR), check_exact=True)


def switch_energy(apple, minute_totals, *, convention="individual", floor=None):
    if (
        not apple.window_start.dt.second.eq(0).all()
        or not (apple.window_end - apple.window_start).dt.total_seconds().eq(60).all()
    ):
        raise ValueError("Energy swap requires complete wall minutes")
    totals = minute_totals.reindex(apple.window_start).to_numpy()
    if not np.isfinite(totals).all() or (totals < 0).any():
        raise ValueError("Missing or invalid minute calories")
    if convention == "individual":
        rest = apple.mifflin_rmr_kcal_day.to_numpy() / 1440.0
    elif convention == "floor":
        if floor is None or not np.isfinite(floor) or floor < 0:
            raise ValueError("Require an earlier-period baseline")
        rest = float(floor)
    elif convention == "none":
        rest = 0.0
    else:
        raise ValueError("Unknown resting convention")
    result = apple.copy()
    result[ENERGY] = np.maximum(totals - rest, 0)
    # The minute has a published value. Native sample frequency is unknown.
    result[FRACTION] = 1.0
    return result


def split(frame):
    early, _ = next(schedule(frame, False))
    train, test = frame[early], frame[~early]
    if set(train[ID]) & set(test[ID]) or train.window_end.max() > test.window_start.min():
        raise ValueError("Overlap in people or time")
    return early


def mean(x):
    return round(float(np.mean(x)), 6)


def paired(errors, rows, reference):
    if (
        not rows.index.equals(errors.index)
        or not rows.index.is_unique
        or not np.isfinite(errors.to_numpy()).all()
    ):
        raise ValueError("Incomplete paired losses")
    per = errors.groupby(rows[ID]).mean()
    day = rows.groupby(ID).window_start.min().dt.normalize()
    if day.nunique() < 2 or rows[ID].isna().any():
        raise ValueError("Expected multiple test dates")

    def contrast(key):
        delta = per[key] - per[reference]
        deletion = [mean(delta[day != i]) for i in day.unique()]
        return {
            "delta": mean(delta),
            "better": int((delta < -1e-9).sum()),
            "tied": int((delta.abs() <= 1e-9).sum()),
            "omit_date": [min(deletion), max(deletion)],
        }

    return {
        "people": len(per),
        "dates": day.nunique(),
        "rows": len(rows),
        "mae": {k: mean(per[k]) for k in per},
        "vs_" + reference: {k: contrast(k) for k in per if k != reference},
    }


def grid(apple, fb, energy, cfg, early):
    test = apple.loc[~early]
    fit = fit_model(apple.loc[early], cfg)
    left = apple.copy()
    left[HR] = fb[HR]
    joint = switch_energy(left, energy)
    fit_fb = fit_model(joint.loc[early], cfg)

    def predict(data, model=fit):
        return model.predict(data.loc[test.index, FEATURES])

    rate_only = joint.copy()
    rate_only[FRACTION] = apple[FRACTION]
    flag_only = apple.copy()
    flag_only[FRACTION] = 1.0
    amount = apple.copy()
    amount[ENERGY] = joint[ENERGY]
    heart_flag = left.copy()
    heart_flag[FRACTION] = 1.0
    predictions = pd.DataFrame(
        {
            "activity": test.activity_family.map(
                apple.loc[early].groupby("activity_family", observed=True)[TARGET].median()
            ).astype(float),
            "apple_raw": test[ENERGY],
            "apple": predict(apple),
            "heart": predict(left),
            "amount": predict(amount),
            "heart_flag": predict(heart_flag),
            "energy": predict(switch_energy(apple, energy)),
            "both": predict(joint),
            "fixed_mask": predict(rate_only),
            "flag_only": predict(flag_only),
            "fitbit_raw": joint.loc[test.index, ENERGY],
            "retrained": predict(joint, fit_fb),
        },
        index=test.index,
    )
    floor = float(energy.reindex(apple.loc[early, "window_start"]).min())
    above = energy.reindex(test.window_start).to_numpy() > floor
    variants = {}
    for label, values, mode in [
        ("individual", energy, "individual"),
        ("floor", energy, "floor"),
        ("none", energy, "none"),
        ("minute_end", energy.shift(-1, freq="min"), "individual"),
    ]:
        new = switch_energy(left, values, convention=mode, floor=floor)
        pred = predictions[["apple", "activity"]].copy()
        pred["both"] = predict(new)
        pred["fitbit_raw"] = new.loc[test.index, ENERGY]
        variants[label] = paired(pred.sub(test[TARGET], axis=0).abs(), test, "apple")
    errors = predictions.sub(test[TARGET], axis=0).abs()
    # Sensitivity to calorie values recorded without any aligned HR observation.
    selected = fb.loc[test.index, "apple_hr_missing_fraction"] < 1
    return {
        "training_floor": floor,
        "all": paired(errors, test, "apple"),
        "above_floor": paired(errors.loc[above], test.loc[above], "apple"),
        "with_heart": paired(errors[selected], test[selected], "apple"),
        "sensitivity": variants,
    }, joint.loc[test.index, ENERGY].to_numpy()


def half_minutes(apple, fb, early, cfg, rate, minutes):
    if (
        len(apple) != 2 * len(minutes)
        or not np.array_equal(
            apple.window_start.dt.floor("min").to_numpy(),
            np.repeat(minutes.window_start.to_numpy(), 2),
        )
        or not np.array_equal(apple[ID].to_numpy(), np.repeat(minutes[ID].to_numpy(), 2))
    ):
        raise ValueError("Half-minute support mismatch")
    fit = fit_model(apple[early], cfg)
    test = apple[~early]
    y = test[TARGET].to_numpy()
    errors = pd.DataFrame(
        {
            "apple": np.abs(fit.predict(test[FEATURES]) - y),
            "heart": np.abs(fit.predict(fb.loc[test.index, FEATURES]) - y),
            "apple_raw": np.abs(test[ENERGY] - y),
        },
        index=test.index,
    )
    low, high = bounds(rate, y.reshape(-1, 2))
    errors["min_fitbit_raw"] = np.repeat(low, 2)
    errors["max_fitbit_raw"] = np.repeat(high, 2)
    return paired(errors, test, "apple")


def compute(path):
    cfg = load_settings(ROOT / "configs/default.yml")
    if checksum(path, "md5") != DIGEST:
        raise ValueError("Unrecognized WEEE release")
    seconds, _ = load_weee_seconds(path, cfg.data)
    with ZipFile(path) as z:
        _, ah = load_apple_watch_metrics(z)
        fh, energy = streams(z)
    seconds = complete_minutes(seconds)
    apple, fb = [features(seconds, h, cfg.data, 60) for h in (ah, fh)]
    pair(apple, fb)
    early = split(apple)
    if len(apple) != 334 or apple[ID].nunique() != 17:
        raise ValueError("Unexpected support")
    minute, rate = grid(apple, fb, energy, cfg, early)
    aa, ff = [features(seconds, h, cfg.data, 30) for h in (ah, fh)]
    pair(aa, ff)
    early30 = split(aa)
    if not np.array_equal(early30.to_numpy(), np.repeat(early.to_numpy(), 2)) or not np.allclose(
        aa[TARGET].to_numpy().reshape(-1, 2).mean(axis=1), apple[TARGET], rtol=0, atol=1e-10
    ):
        raise ValueError("Unmatched reference or split")
    later = ~early
    minute["train"] = {
        "people": apple[early][ID].nunique(),
        "rows": int(early.sum()),
        "dates": apple[early].window_start.dt.normalize().nunique(),
    }
    minute["coverage"] = {
        "apple_no_hr": int((apple.loc[later, "apple_hr_missing_fraction"] == 1).sum()),
        "fitbit_no_hr": int((fb.loc[later, "apple_hr_missing_fraction"] == 1).sum()),
        "test_at_floor": int(
            (energy.reindex(apple.loc[later, "window_start"]) == minute["training_floor"]).sum()
        ),
    }
    return {
        "source_md5": DIGEST,
        "minutes": minute,
        "halves": half_minutes(aa, ff, early30, cfg, rate, apple),
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    result = compute(Path(os.environ["DEFICITLENS_WEEE_ARCHIVE"]))
    if cli.parse_args().check:
        if result != json.loads(CHECK.read_bytes()):
            raise SystemExit("Minute replay changed.")
    else:
        CHECK.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(result["minutes"]["all"]["mae"], result["halves"]["mae"])
