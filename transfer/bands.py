"""What can eight calibration people tell us about the next two?

Run with the snapshot environment. Only aggregate counts and width estimates leave the replay.
"""

from __future__ import annotations

import argparse
import json
import os
from itertools import combinations
from math import comb
from pathlib import Path

import numpy as np

from deficitlens.models.conformal import calibration_order
from transfer.forward import (
    FEATURES,
    GROUP_COLUMN,
    TARGET_COLUMN,
    fit_model,
    load_settings,
    make_panels,
    schedule,
    simple_controls,
)
from transfer.sensors import DIGEST, ROOT

DEST = ROOT / "showcase/bands.json"
ARMS = {
    "raw": ("raw", "raw"),
    "activity": ("activity_only", "activity_only"),
    "apple": ("close", "close"),
    "switch": ("close", "close_fill"),
    "paired": ("close_fill", "close_fill"),
}


def rank_support(n, future, rank):
    """Probability all future ranks precede the kth calibration rank without ties."""
    if min(future, rank) < 1 or rank > n:
        raise ValueError("A positive horizon and a finite calibration rank are required")
    return comb(rank + future - 1, future) / comb(n + future, future)


def scores(y, prediction, scaled):
    y, p = np.asarray(y, dtype=float), np.asarray(prediction, dtype=float)
    if (
        y.shape != p.shape
        or y.ndim != 1
        or not y.size
        or not np.isfinite([y, p]).all()
        or min(y.min(), p.min()) < 0
    ):
        raise ValueError("Energy rates must be finite, nonnegative, aligned vectors")
    scale = 1 + p if scaled else np.ones_like(p)
    return np.abs(y - p) / scale, p, scale


def evaluate(pool, held, rank):
    """Choose the cutoff from calibration people only. Test every window of each new person."""
    if len(set(held)) != len(held) or not held or not set(held) <= set(range(len(pool))):
        raise ValueError("Missing or repeated person")
    calibration = sorted(
        float(first[0].max()) for j, (first, _) in enumerate(pool) if j not in held
    )
    if not 1 <= rank <= len(calibration):
        raise ValueError("No finite cutoff")
    q = calibration[rank - 1]
    full = hits = windows = 0
    widths = []
    for j in held:
        errors, pred, scale = pool[j][1]
        hits += int((errors <= q).sum())
        full += int(errors.max() <= q)
        windows += len(errors)
        radius = q * scale
        widths.append(float(np.mean(radius + np.minimum(radius, pred))))
    return dict(
        cutoff=round(q, 7),
        people=full,
        windows=windows,
        hits=hits,
        width=round(float(np.mean(widths)), 7),
    )


def summarize(pool, rank):
    if len(pool) != 10:
        raise ValueError("Expected ten people after the fit cutoff")
    pairs = list(combinations(range(len(pool)), 2))
    rows = [evaluate(pool, pair, rank) for pair in pairs]
    # Independent rank test: count strictly lower calibration scores for each
    # test maximum instead of computing the cutoff. Equality counts as a hit.
    for pair, row in zip(pairs, rows, strict=True):
        checked = sum(
            sum(
                float(p[0][0].max()) < float(pool[i][1][0].max())
                for t, p in enumerate(pool)
                if t not in pair
            )
            < rank
            for i in pair
        )
        if checked != row["people"]:
            raise ArithmeticError("The two rank checks disagree")
    return dict(
        last=rows[-1],
        pairs=len(rows),
        both=sum(r["people"] == 2 for r in rows),
        individuals=sum(r["people"] for r in rows),
        hits=sum(r["hits"] for r in rows),
        windows=sum(r["windows"] for r in rows),
        width=round(float(np.mean([r["width"] for r in rows])), 6),
        width_range=[min(r["width"] for r in rows), max(r["width"] for r in rows)],
    )


def freeze(path):
    config = load_settings(ROOT / "configs/default.yml")
    panels, _ = make_panels(path, config.data)
    frame = panels["close"]
    plans = list(schedule(frame, False))
    earlier = frame.loc[plans[0][0]]
    later = frame.loc[~plans[0][0]]
    days = [list(frame.loc[mask, GROUP_COLUMN].unique()) for _, mask in plans]
    people = [person for day in days for person in day]
    if (
        len(FEATURES) != 16
        or len(earlier) != 362
        or len(later) != 449
        or sum(int(mask.sum()) for _, mask in plans) != len(later)
        or len(set(people)) != 10
        or set(earlier[GROUP_COLUMN]) & set(people)
        or [len(day) for day in days] != [4, 3, 1, 2]
    ):
        raise ValueError("The historical split has changed")
    model = fit_model(earlier, config)
    points = simple_controls(earlier, later[["activity_family", "apple_active_kcal_min"]])[
        ["activity_only"]
    ]
    points["raw"] = later.apple_active_kcal_min
    for stream in ("close", "close_fill"):
        points[stream] = model.predict(panels[stream].loc[later.index, FEATURES])
    original = json.loads((ROOT / "transfer/forward.json").read_bytes())["frozen"]["person_mae"]
    for key in points:
        error = (
            (points[key] - later[TARGET_COLUMN]).abs().groupby(later[GROUP_COLUMN]).mean().mean()
        )
        if round(float(error), 6) != original[key]:
            raise ValueError(
                f"{key} drifted from the locked model. Check the Python 3.12 snapshot."
            )
    return [
        (later.loc[ix, TARGET_COLUMN].to_numpy(), points.loc[ix])
        for name in people
        for ix in [later[GROUP_COLUMN] == name]
    ]


def compute(path):
    blocks = freeze(path)
    results = {}
    for scaled in (False, True):
        methods = {}
        for name, (fit_key, test_key) in ARMS.items():
            pool = [
                (scores(y, p[fit_key], scaled), scores(y, p[test_key], scaled)) for y, p in blocks
            ]
            methods[name] = {str(k): summarize(pool, k) for k in range(1, 9)}
        results["scaled" if scaled else "constant"] = methods
    return dict(
        source_md5=DIGEST,
        fit_people=7,
        fit_windows=362,
        calibration_people=8,
        calibration_windows=sum(len(x[0]) for x in blocks[:8]),
        test_people=2,
        order90=calibration_order(8, 0.1),
        support={str(k): [round(rank_support(8, h, k), 8) for h in (1, 2)] for k in range(1, 9)},
        results=results,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    options = cli.parse_args()
    data = compute(Path(os.environ["DEFICITLENS_WEEE_ARCHIVE"]))
    text = json.dumps(data, indent=2, allow_nan=False) + "\n"
    if options.check:
        if text != DEST.read_text():
            raise SystemExit("Interval results changed")
    else:
        DEST.write_text(text)
    print("Matched four frozen point estimates, 80 designs and 3,600 held-out pairs.")
