"""Rebuild the split, choices and deletion ranges using exact fractions and separate code."""

import argparse
import csv
import io
import json
import urllib.request
from collections import Counter
from datetime import date
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
from statistics import median

from . import pixel

NAMES = ("raw", "source_scale", "offset", "median", "frozen", "rolling")


def read(data):
    if sha256(data).hexdigest() != pixel.SHA256:
        raise ValueError("Unexpected Dublin data")
    records = []
    for row in csv.DictReader(io.StringIO(data.decode("utf-8-sig"))):
        if "-" in (row["pixel_ee"], row["cosmed_ee"]):
            continue
        d, m, y = map(int, row["test_date"].replace("-", "/").split("/"))
        records.append(
            (date(y if y > 99 else y + 2000, m, d), Q(row["pixel_ee"]), Q(row["cosmed_ee"]))
        )
    return sorted(records)


def estimate(train, x, scale):
    shift = median([y - w for _, w, y in train])
    constant = median([y for _, _, y in train])
    return [x, x * scale, max(Q(0), x + shift), constant]


def choose(train, scale):
    sums = [Q(0)] * 4
    for k, (_, x, y) in enumerate(train):
        keep = [r for i, r in enumerate(train) if i != k]
        for j, v in enumerate(estimate(keep, x, scale)):
            sums[j] += abs(v - y)
    return sums.index(min(sums))


def independent(records, n, scale):
    # Index n-1 determines the final included day, even when it includes extra people.
    last = records[n - 1][0]
    train = [r for r in records if r[0] <= last]
    frozen = choose(train, scale)
    future = sorted({r[0] for r in records if r[0] > last})
    errors = {}
    updates = []
    for day in future:
        past = [r for r in records if r[0] < day]
        policy = choose(past, scale)
        updates.append(NAMES[policy])
        errors[day] = []
        for d, x, y in records:
            if d != day:
                continue
            initial = estimate(train, x, scale)
            daily = estimate(past, x, scale)
            errors[day].append([abs(v - y) for v in [*initial, initial[frozen], daily[policy]]])
    return errors, NAMES[frozen], Counter(updates)


def average(values):
    cols = list(zip(*values, strict=True))
    return [sum(c) / len(c) for c in cols]


def details(panel):
    return average([r for block in panel.values() for r in block])


def delta(metrics):
    return {
        "frozen_minus_raw": metrics[4] - metrics[0],
        "rolling_minus_raw": metrics[5] - metrics[0],
        "rolling_minus_frozen": metrics[5] - metrics[4],
    }


def verify(data, result, source_table):
    rows = read(data)
    unique = sorted({r[0] for r in rows})
    if (len(rows), len(unique)) != (30, 19):
        raise ValueError("Incorrect complete-case calendar")
    # Use only the frozen multiplier from the existing WEEE artifact (eight decimals).
    scale = json.loads(source_table.read_text(), parse_float=Q)["multipliers"][0]
    checked = 0

    def compare(actual, expected):
        nonlocal checked
        if abs(actual - float(expected)) > 0.000002:
            raise ValueError("Disagreement in independent chronological replay")
        checked += 1

    for n, item in zip([5, 10, 20], result["results"], strict=True):
        panel, first, updates = independent(rows, n, scale)
        if (first, updates) != (item["choice"], item["rolling_day_choices"]):
            raise ValueError("Unexpected strategy choice")
        if rows[n - 1][0].isoformat() != item["cutoff"] or len(panel) != item["test_days"]:
            raise ValueError("Unexpected date split")
        common = {d: b for d, b in panel.items() if d > rows[19][0]}
        for group, scored in [("mae", panel), ("common_tail_mae", common)]:
            for name, value in zip(NAMES, details(scored), strict=True):
                compare(item[group][name], value)
        daymeans = average([average(b) for b in panel.values()])
        for idx in (0, 4, 5):
            compare(item["day_weighted"][NAMES[idx]], daymeans[idx])
        for key, value in delta(details(panel)).items():
            compare(item["delta"][key], value)
        reruns, held, picked = [], [], []
        for d in unique:
            if d in panel:
                held.append(delta(details({k: v for k, v in panel.items() if k != d})))
            other, strategy, _ = independent([r for r in rows if r[0] != d], n, scale)
            picked.append(strategy)
            reruns.append(delta(details(other)))
        if Counter(picked) != item["omit_any_day_initial_choices"]:
            raise ValueError("Unexpected strategy after dropping a day")
        for name, audit in [
            ("omit_scored_day_fixed_predictions", held),
            ("omit_any_day_rerun", reruns),
        ]:
            for key in audit[0]:
                values = [a[key] for a in audit]
                compare(item[name][key][0], min(values))
                compare(item[name][key][1], max(values))
    return checked


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path)
    parser.add_argument(
        "--source", type=Path, default=Path(__file__).resolve().parents[1] / "results.json"
    )
    args = parser.parse_args()
    if args.input:
        data = args.input.read_bytes()
    else:
        with urllib.request.urlopen(pixel.URL, timeout=25) as stream:
            data = stream.read()
    report = json.loads(Path(__file__).with_name("calendar_replay.json").read_text())
    print("Independent aggregate checks:", verify(data, report, args.source))


if __name__ == "__main__":
    main()
