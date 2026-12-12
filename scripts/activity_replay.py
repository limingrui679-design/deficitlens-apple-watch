"""Summarise paired held-out errors and interval performance by activity and sampling unit."""

from __future__ import annotations

import csv
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import mean
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
MODELS = ("apple_raw", "cohort_affine", "protocol_met_baseline", "ensemble")
INTERVALS = ("interval", "compact_interval")


def measurements(row: dict[str, str]) -> dict[str, float]:
    target = float(row["y_true"])
    values = {model: abs(float(row[model]) - target) for model in MODELS}
    for interval in INTERVALS:
        lower, upper = (float(row[f"{interval}_{bound}"]) for bound in ("lower", "upper"))
        if upper < lower:
            raise ValueError("Reversed prediction interval")
        values[f"{interval}_coverage"] = float(lower <= target <= upper)
        values[f"{interval}_width"] = upper - lower
    return values


def summarise(rows: list[dict[str, str]]) -> dict[str, Any]:
    persons = defaultdict(list)
    for row in rows:
        persons[row["participant_id"]].append(measurements(row))
    metrics = next(iter(persons.values()))[0].keys()
    return {
        "participants": len(persons),
        "windows": len(rows),
        "window": {
            metric: mean(v[metric] for group in persons.values() for v in group)
            for metric in metrics
        },
        "person": {
            metric: mean(mean(v[metric] for v in group) for group in persons.values())
            for metric in metrics
        },
    }


def main() -> None:
    tables = ROOT / "artifacts/verified/tables"
    with (tables / "loso_predictions.csv").open() as source:
        rows = list(csv.DictReader(source))
    result = {"All activities": summarise(rows)}
    for activity in sorted({row["activity"] for row in rows}):
        result[activity] = summarise([row for row in rows if row["activity"] == activity])
    # Independently reconcile with the project's full evaluation, before publishing.
    with (tables / "model_metrics.csv").open() as source:
        for row in csv.DictReader(source):
            full = result["All activities"]
            if int(row["n"]) != full["windows"] or not math.isclose(
                float(row["mae"]), full["window"][row["model"]], abs_tol=1e-10
            ):
                raise ValueError(f"MAE mismatch for {row['model']}")
    (ROOT / "showcase/activity.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
