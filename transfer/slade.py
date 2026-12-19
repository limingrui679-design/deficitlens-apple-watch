"""Evaluate paired watch modes and frozen WEEE power-change slopes in Slade et al. (2021)."""

import argparse
import hashlib
import io
import json
import os
from pathlib import Path

import numpy as np

REVISION = "363f0a59fc1d8cc086be56e7881cd4eedc700e5d"
SHA256 = {
    "met_int": "8a5de35ed8b6100934eeb8de8ef7ce53f99f9e5b5db5594f074c40c793fcdc0e",
    "met_real": "c47e2b814f1a270252eadca1e65108fd1e73f1266b5adfd73a770e441d84f809",
    "true_inds": "274e98e6f42000e0a7c586979c6e396667c8b91ccef39991fa5744e51e2a9218",
    "watch_int": "5fa2a69057b4f57bf15e5df95eb24119074cec0e6e95d72ea7bb54b3db6c506d",
    "watch_as_int": "3e58e55243f7dc8f6ec31283a89ce18f5833864fb898ba689977e9b8d3595a30",
}
# The steady-state assignment in the authors' plots.ipynb reverses the filenames.
WATCHES = {"default": "watch_as_int", "activity_specific": "watch_int"}
ACTIVITIES = ("walking", "running", "stairs", "cycling")
WEEE_MD5 = "23e411c566f1c734e74e23fa76bd1ab0"
BOOTSTRAPS = 20_000
SEED = 20261219
REPORT = Path(__file__).with_suffix(".json")


def lad(person, x, y):
    """Fit y = b*x for b in [0,1] under mean person-level absolute loss."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    if (
        x.ndim != 1
        or x.shape != y.shape
        or x.shape != np.shape(person)
        or not np.isfinite([x, y]).all()
    ):
        raise ValueError("Expected finite paired changes")
    people, inverse, counts = np.unique(person, return_inverse=True, return_counts=True)
    keep = x != 0
    if not keep.any():
        raise ValueError("No nonzero device changes to identify the slope")
    # Zero-x pairs contribute constant loss but still count in each person's denominator.
    ratios = y[keep] / x[keep]
    weights = np.abs(x[keep]) / counts[inverse[keep]]
    order = np.argsort(ratios)
    cumulative = np.cumsum(weights[order])
    midpoint = np.searchsorted(cumulative, cumulative[-1] / 2, side="left")
    estimate = float(ratios[order[midpoint]])
    slope = np.clip(estimate, 0.0, 1.0)
    return {
        "participants": len(people),
        "pairs": len(x),
        "nonzero_pairs": int(keep.sum()),
        "slope": float(slope),
        "unconstrained": estimate,
    }


def source_rows(frame, family):
    """Leave gaps in place and never difference across a phase boundary."""
    import pandas as pd

    rows = frame.loc[(frame.activity_family == family) & (frame.target_coverage == 1)].copy()
    rows["segment"] = rows.window_start - pd.to_timedelta(rows.window_elapsed_seconds, unit="s")
    keys = ["participant_id", "activity", "segment"]
    rows = rows.sort_values([*keys, "window_start"])
    cols = ["apple_active_kcal_min", "ground_truth_total_kcal_min"]
    groups = rows.groupby(keys)
    valid = (rows.window_start - groups.window_start.shift()).dt.total_seconds().eq(30)
    changes = groups[cols].diff().loc[valid].to_numpy() * (4184.0 / 60)
    return rows.loc[valid, "participant_id"].to_numpy(), changes[:, 0], changes[:, 1]


def estimate_source(frame, family):
    person, x, y = source_rows(frame, family)
    fit = lad(person, x, y)
    removed = []
    for i in np.unique(person):
        keep = person != i
        removed.append(lad(person[keep], x[keep], y[keep])["slope"])
    fit["drop_one_slope_range"] = [min(removed), max(removed)]
    return fit


def refit(path):
    """Use WEEE exclusively. Neither device nor outcome from Stanford enters the fit."""
    from deficitlens.config import load_settings
    from deficitlens.data.registry import checksum
    from deficitlens.data.weee import load_weee_seconds, window_weee_seconds
    from transfer.sensors import ROOT

    cfg = load_settings(ROOT / "configs/default.yml").data
    if checksum(path, "md5") != WEEE_MD5 or (cfg.stride_seconds, cfg.window_seconds) != (30, 30):
        raise ValueError("Unexpected WEEE input or grid")
    seconds, _ = load_weee_seconds(path, cfg)
    frame = window_weee_seconds(seconds, cfg)
    if len(frame) != 811:
        raise ValueError("Unexpected WEEE panel")
    return {name: estimate_source(frame, name) for name in ("cycling", "running")}


# Source-only estimates, fixed across the two Stanford watch configurations.
FROZEN = {
    "cycling": {
        "participants": 16,
        "pairs": 265,
        "nonzero_pairs": 207,
        "slope": 0.0,
        "unconstrained": -0.03863491734899774,
        "drop_one_slope_range": [0.0, 0.015592841892742536],
    },
    "running": {
        "participants": 15,
        "pairs": 160,
        "nonzero_pairs": 160,
        "slope": 0.0,
        "unconstrained": -0.04435388716406036,
        "drop_one_slope_range": [0.0, 0.0],
    },
}


def load_target(folder):
    arrays = {}
    for key, digest in SHA256.items():
        data = (folder / f"{key}.npy").read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"Unexpected Slade array: {key}")
        arrays[key] = np.load(io.BytesIO(data), allow_pickle=False)
    mask = arrays["true_inds"].T[:, 1:9]
    if mask.shape != (24, 8) or not np.isin(mask, [0, 1]).all() or mask.sum() != 156:
        raise ValueError("Unexpected support")
    person, condition = np.nonzero(mask)
    reference = arrays["met_real"][person, condition]
    powers = np.stack(
        [arrays[k][person, condition, :360] for k in ("met_int", *WATCHES.values())], axis=1
    )
    if (
        powers.shape != (156, 3, 360)
        or not np.isfinite(powers).all()
        or not np.isfinite(reference).all()
        or not (reference > 0).all()
    ):
        raise ValueError("Invalid trial panel")
    return person, condition // 2, powers, reference


def windows(traces, size, start=0, stop=360):
    """Average within a trial. Index 360 onward is recovery and never enters a window."""
    if not 0 <= start < stop <= 360 or size <= 0 or (stop - start) % size:
        raise ValueError("Incomplete or out-of-bout interval")
    return (
        traces[..., start:stop].reshape(*traces.shape[:-1], (stop - start) // size, size).mean(-1)
    )


def by_person(person, errors):
    """First average the paired trial errors within each person."""
    per_trial = errors.mean(axis=-1)
    return np.stack([per_trial[person == i].mean(axis=0) for i in np.unique(person)])


def interval(delta):
    """A paired percentile bootstrap conditional on the frozen source fit."""
    rng = np.random.default_rng(SEED)
    indices = rng.integers(0, len(delta), size=(BOOTSTRAPS, len(delta)))
    return np.quantile(delta[indices].mean(axis=1), [0.025, 0.975]).round(6).tolist()


def avg(x):
    return round(float(np.mean(x)), 6)


def levels(person, power):
    errors = by_person(person, np.abs(power[:, 1:] - power[:, :1]))
    delta = errors[:, 1] - errors[:, 0]
    return {
        "participants": len(errors),
        "trials": len(power),
        "windows": len(power) * power.shape[-1],
        "default_mae_w": avg(errors[:, 0]),
        "activity_specific_mae_w": avg(errors[:, 1]),
        "specific_minus_default_w": avg(delta),
        "paired_95_w": interval(delta),
        "specific_better_people": int((delta < 0).sum()),
    }


def case_mix(person, family, power):
    """Vary exposure for the only activities with two trials from all 24 people."""
    deltas = []
    for name in ("walking", "cycling"):
        use = family == ACTIVITIES.index(name)
        ids, counts = np.unique(person[use], return_counts=True)
        if not np.array_equal(ids, np.unique(person)) or not (counts == 2).all():
            raise ValueError("Incomplete paired activity panel")
        errors = by_person(person[use], np.abs(power[use, 1:] - power[use, :1]))
        deltas.append(errors[:, 1] - errors[:, 0])
    return crossover(*deltas)


def crossover(walk, bike):
    """Cycling share at equal mean errors. A negative difference favors the specific mode."""
    walk, bike = np.asarray(walk, float), np.asarray(bike, float)
    if (
        walk.ndim != 1
        or len(walk) < 2
        or walk.shape != bike.shape
        or not np.isfinite([walk, bike]).all()
    ):
        raise ValueError("Need paired differences")

    def threshold(a, b):
        return a / (a - b) if a > 0 > b else None

    crossing = threshold(walk.mean(), bike.mean())
    if crossing is None:
        raise ValueError("No walking-to-cycling reversal")
    omissions = []
    for j in range(len(walk)):
        value = threshold(np.delete(walk, j).mean(), np.delete(bike, j).mean())
        if value is not None:
            omissions.append(value)
    grid = []
    for p in (0, 25, 50, 75, 100):
        d = ((100 - p) * walk + p * bike) / 100
        grid.append(
            {
                "cycling_percent": p,
                "specific_minus_default_w": avg(d),
                "paired_95_w": interval(d),
                "specific_better_people": int((d < 0).sum()),
            }
        )
    return {
        "people": len(walk),
        "cycling_share": round(float(crossing), 6),
        "omissions_with_reversal": len(omissions),
        "omit_one_range": [round(float(fn(omissions)), 6) for fn in (min, max)]
        if omissions
        else None,
        "mix_grid": grid,
    }


def changes(person, power, slope):
    # Each difference uses two complete adjacent windows of the same person and trial.
    differences = np.diff(power, axis=-1)
    reference = differences[:, 0]
    results = {}
    for i, label in enumerate(WATCHES, start=1):
        raw = differences[:, i]
        predicted = np.stack([np.zeros_like(raw), raw, slope * raw], axis=1)
        errors = by_person(person, np.abs(predicted - reference[:, None, :]))
        result = {
            "participants": len(errors),
            "trials": len(power),
            "pairs": reference.size,
            "zero_mae_w": avg(errors[:, 0]),
            "raw_mae_w": avg(errors[:, 1]),
            "frozen_mae_w": avg(errors[:, 2]),
        }
        for k, base in enumerate(("zero", "raw")):
            diff = errors[:, 2] - errors[:, k]
            result[f"frozen_minus_{base}_w"] = avg(diff)
            result[f"frozen_minus_{base}_95_w"] = interval(diff)
            result[f"frozen_better_than_{base}_people"] = int((diff < -1e-10).sum())
        results[label] = result
    return results


def compact_fit(fit):
    return {
        family: {
            **r,
            "unconstrained": round(r["unconstrained"], 6),
            "drop_one_slope_range": [round(x, 6) for x in r["drop_one_slope_range"]],
        }
        for family, r in fit.items()
    }


def report(folder, fit):
    person, family, powers, ref = load_target(folder)
    masks = {name: family == i for i, name in enumerate(ACTIVITIES)}
    base = windows(powers, 30)

    def groups(windowed):
        return {
            "all": levels(person, windowed),
            **{name: levels(person[keep], windowed[keep]) for name, keep in masks.items()},
        }

    # The authors use trial weighting and a fixed steady-state reference for this check only.
    mape = {
        name: avg(100 * np.abs(powers[:, i, 180:360].mean(axis=-1) - ref) / ref)
        for i, name in enumerate(WATCHES, start=1)
    }
    return {
        "participants": len(np.unique(person)),
        "trials": len(person),
        "windows": len(person) * 12,
        "valid_trials_per_participant": np.sort(np.bincount(person)).tolist(),
        "groups": groups(base),
        "official_mape_pct": mape,
        "case_mix": {
            f"{duration}s": case_mix(person, family, windows(powers, duration))
            for duration in (30, 60, 180)
        },
        "sensitivity": {
            "first_180s": groups(base[..., :6]),
            "last_180s": groups(base[..., 6:]),
            "60s": groups(windows(powers, 60)),
            "180s": groups(windows(powers, 180)),
        },
        "source_fit": compact_fit(fit),
        "change": {
            name: changes(person[masks[name]], base[masks[name]], spec["slope"])
            for name, spec in fit.items()
        },
        "provenance": {
            "revision": REVISION,
            "sha256": SHA256,
            "weee_md5": WEEE_MD5,
            "bootstraps": BOOTSTRAPS,
            "seed": SEED,
            "watch_arrays": WATCHES,
        },
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--input", type=Path, required=True, help="Directory with the five pinned NPY arrays"
    )
    cli.add_argument("--refit", action="store_true", help="Verify the frozen WEEE fits from source")
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    if args.refit:
        computed = refit(Path(os.environ["DEFICITLENS_WEEE_ARCHIVE"]))
        if compact_fit(computed) != compact_fit(FROZEN):
            raise ValueError("WEEE-only fit differs from the frozen parameters")
    output = report(args.input, FROZEN)
    if args.check:
        if output != json.loads(REPORT.read_text()):
            raise ValueError("Slade replay changed")
    else:
        REPORT.write_text(json.dumps(output, indent=2, allow_nan=False) + "\n")
    print(output["groups"]["all"], output["official_mape_pct"])


if __name__ == "__main__":
    main()
