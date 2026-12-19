"""Test a frozen ranking model in a third lab. Only aggregate comparisons leave memory."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from openpyxl import load_workbook

from transfer.rank_bridge import HERE, METHODS, checksum, concordance, predict

SOURCE = "ef9ef6dd4fe955cba15707411953e3d181573d468595697f273a0e936bbe8e4b"
CARD = "2147c39bfd3bb1577eeec3f3e494efcf7bb57524afdbfd9e6d38fa5bc09a35d0"
BOUTS = (
    "Typing",
    "Dishwasher",
    "Sweeping",
    "Stairs",
    "Walking",
    "Load Carriage",
    "Cycling",
    "Jogging",
)
WATCHES = ("Apple", "Fitbit")
SEED = 2017248
REPS = 4000


def panels(path):
    if checksum(path) != SOURCE:
        raise ValueError("Unexpected Bath workbook")
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        groups, names, *rows = book.active.values
    finally:
        book.close()
    people = [r for r in rows if r[0] is not None]
    if len(people) != 30 or len({r[0] for r in people}) != len(people):
        raise ValueError("Expected 30 unique people")
    for i, name in enumerate(BOUTS):
        start = 22 + i * 7
        if groups[start] != f"{name} (kcal)" or names[start : start + 4] != (
            "Cosmed",
            "Band",
            "Fitbit",
            "Apple",
        ):
            raise ValueError(f"Invalid activity block: {name}")
        indexes = (4, 3, 1, start + 3, start + 2, start)
        matched = [
            [row[j] for j in indexes]
            for row in people
            if all(isinstance(row[j], (int, float)) for j in indexes)
        ]
        a = np.asarray(matched, dtype=float)
        if not np.isfinite(a).all() or np.min(a) < 0:
            raise ValueError("Unexpected measurement")
        yield name, a[:, :-1], a[:, -1]


def paired(x, y, model):
    """Recompute all ranks for each participant resample, preserving both devices."""
    n = len(y)
    point, count = concordance(predict(x, model), y)

    def compare(positions):
        values, _ = concordance(predict(x[positions], model), y[positions])
        return values[..., METHODS.index("reference"), None] - values[..., :2]

    rng = np.random.default_rng(SEED)
    boot = np.concatenate([compare(rng.integers(0, n, size=(100, n))) for _ in range(REPS // 100)])
    idx = np.arange(n)
    jack = compare(np.array([idx[idx != j] for j in idx]))
    info = {}
    for j, watch in enumerate(WATCHES):
        info[watch] = {"agreement_pct": dict(zip(METHODS, point[j].round(4).tolist(), strict=True))}
        for k, base in enumerate(METHODS[:2]):
            info[watch]["vs_" + base] = dict(
                gain_pp=round(float(point[j, METHODS.index("reference")] - point[j, k]), 4),
                interval_95_pp=np.quantile(boot[:, j, k], [0.025, 0.975]).round(4).tolist(),
                deletion_range_pp=np.array([jack[:, j, k].min(), jack[:, j, k].max()])
                .round(4)
                .tolist(),
            )
    return dict(people=n, pairs=int(count), **info)


def replay(path):
    frozen = HERE / "rank_fits.json"
    if checksum(frozen) != CARD:
        raise ValueError("Frozen WEEE coefficients changed")
    model = json.loads(frozen.read_text())["full"]
    return dict(
        workbook_sha256=SOURCE,
        model_sha256=CARD,
        source="https://doi.org/10.15125/BATH-00248",
        primary="Cycling",
        seed=SEED,
        participant_resamples=REPS,
        activities={name: paired(x, y, model) for name, x, y in panels(path)},
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = replay(args.workbook)
    file = HERE / "bath.json"
    if args.check:
        if json.loads(file.read_text()) != result:
            raise SystemExit("Bath results differ")
    else:
        file.write_text(json.dumps(result, indent=2) + "\n")
    print("Cycling", result["activities"]["Cycling"])
