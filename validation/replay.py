"""Partial identification of the paired error gap under unknown tail lengths."""

import csv
import json
import math
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def parts(r):
    return tuple(float(r[m]) - float(r["y_true"]) for m in ["apple_raw", "ensemble"])


def extrema(base, slope, limit):
    # Paired rates share a single duration. All extrema occur at endpoints or kinks.
    points = {0.0, limit}
    for b, m in zip(base, slope, strict=True):
        if m and 0 < -b / m < limit:
            points.add(-b / m)

    def gain(t):
        a, b = [abs(x + t * y) for x, y in zip(base, slope, strict=True)]
        return a - b

    values = [gain(t) for t in points]
    assert all(min(values) - 1e-9 <= gain(limit * k / 40) <= max(values) + 1e-9 for k in range(41))
    return (min(values), gain(0), gain(limit), max(values))


def split(rows):
    groups = []
    prev = None
    for r in sorted(rows, key=lambda x: (x["participant_id"], x["window_start"])):
        person = r["participant_id"]
        time = datetime.fromisoformat(r["window_start"])
        same = prev and prev[0] == person
        if same:
            step = (time - prev[2]).total_seconds()
            assert step > 0
            groups[-1]["limit"] = min(step, 30) / 60
        if not same or prev[1] != r["activity"] or step != 30:
            groups.append({"person": person, "phase": r["activity"], "rates": [], "limit": 0.5})
        groups[-1]["rates"].append(parts(r))
        prev = person, r["activity"], time
    return groups


def summarise(bouts):
    by = defaultdict(list)
    for b in bouts:
        rates = b["rates"]
        base = [math.fsum(x[i] for x in rates[:-1]) / 2 for i in (0, 1)]
        by[b["person"]].append(extrema(base, rates[-1], b["limit"]))
    per = [[mean(col) for col in zip(*g, strict=True)] for g in by.values()]
    avg = [round(mean(xs), 6) for xs in zip(*per, strict=True)]
    leave = (
        [mean(x[0] for j, x in enumerate(per) if j != i) for i in range(len(per))]
        if len(per) > 1
        else []
    )
    return {
        "bouts": len(bouts),
        "participants": len(per),
        "gain": avg,
        "always_better": sum(x[0] > 0 for x in per),
        "always_worse": sum(x[3] < 0 for x in per),
        "min_after_deletion": round(min(leave), 6) if leave else None,
    }


def compute():
    with (ROOT / "artifacts/verified/tables/loso_predictions.csv").open() as f:
        rows = list(csv.DictReader(f))
    groups = split(rows)
    main = [g for g in groups if len(g["rates"]) >= 2]
    assert len(rows) == 811 and len(main) == 90 and len(groups) == 94
    previous = json.loads((ROOT / "showcase/bout-totals.json").read_text())
    check = defaultdict(list)
    for r in previous:
        check[r["person"]].append(
            abs(r["apple_raw"] - r["y_true"]) - abs(r["ensemble"] - r["y_true"])
        )
    assert abs(mean(map(mean, check.values())) - summarise(main)["gain"][1]) < 1e-6
    key = "All activities"
    return {
        "clipped": sum(g["limit"] < 0.5 for g in groups),
        "rows": [
            {
                "phase": phase,
                "primary": summarise([g for g in main if phase == key or g["phase"] == phase]),
                "expanded": summarise([g for g in groups if phase == key or g["phase"] == phase]),
            }
            for phase in [key, *sorted({g["phase"] for g in main})]
        ],
    }


if __name__ == "__main__":
    import argparse
    import json

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Compare with the committed result")
    args = parser.parse_args()
    out = HERE / "results.json"
    result = json.dumps(compute(), indent=2, allow_nan=False, sort_keys=True) + "\n"
    if args.check:
        if out.read_text() != result:
            raise SystemExit("Results differ from the committed replay")
        print("Reproduced", out.name)
    else:
        out.write_text(result)
