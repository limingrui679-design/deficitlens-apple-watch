"""Integrate paired laboratory windows without bridging interruptions."""

from __future__ import annotations

import argparse
import csv
import json
import math
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODELS = ("y_true", "apple_raw", "cohort_affine", "protocol_met_baseline", "ensemble")
HALF_MINUTE = timedelta(seconds=30)


def segments(rows: list[dict[str, str]]) -> list[list[dict[str, str]]]:
    """Keep same-activity intervals whose full duration is confirmed by the next timestamp."""
    bouts: list[list[dict[str, str]]] = []
    ordered = sorted(rows, key=lambda row: (row["participant_id"], row["window_start"]))
    previous: datetime | None = None
    last_person = last_activity = ""
    for row in ordered:
        start = datetime.fromisoformat(row["window_start"])
        person, activity = row["participant_id"], row["activity"]
        if (
            person == last_person
            and previous is not None
            and (
                start <= previous or (activity == last_activity and start - previous < HALF_MINUTE)
            )
        ):
            raise ValueError("Duplicate or overlapping windows for one participant")
        if (
            person != last_person
            or activity != last_activity
            or previous is None
            or start - previous != HALF_MINUTE
        ):
            bouts.append([])
        bouts[-1].append(row)
        last_person, last_activity, previous = person, activity, start
        # A subsequent start in the same phase certifies 30 s of phase time.
    return [bout[:-1] for bout in bouts if len(bout) >= 2]


def integrate(rows: list[dict[str, str]]) -> list[dict[str, object]]:
    result: list[dict[str, object]] = []
    ids: dict[str, int] = defaultdict(int)
    for group in segments(rows):
        person = group[0]["participant_id"]
        ids[person] += 1
        rates = {m: [float(row[m]) for row in group] for m in MODELS}
        if not all(math.isfinite(v) for window in rates.values() for v in window):
            raise ValueError("Missing paired rate")
        result.append(
            {
                "id": f"{person}-{ids[person]:02d}",
                "person": person,
                "activity": group[0]["activity"],
                "windows": len(group),
                **{m: round(0.5 * math.fsum(v), 8) for m, v in rates.items()},
            }
        )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    with (ROOT / "artifacts/verified/tables/loso_predictions.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != 811 or len({r["participant_id"] for r in rows}) != 17:
        raise ValueError("Unexpected source cohort")
    out = json.dumps(integrate(rows), separators=(",", ":"), allow_nan=False) + "\n"
    target = ROOT / "showcase/bout-totals.json"
    if args.write:
        target.write_text(out)
    elif target.read_text() != out:
        raise ValueError("Bout totals differ from the archived predictions")


if __name__ == "__main__":
    main()
