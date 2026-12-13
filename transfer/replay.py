"""Transport one scale factor from measured cycling windows to independent session totals."""

import csv
import hashlib
import itertools
import json
import os
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from random import Random
from statistics import mean, median

from deficitlens.evaluation.device_switch import (
    DEVICES,
    SOURCE_HASH,
    held_out_prediction,
    session_panel,
)

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "artifacts/verified/tables/loso_predictions.csv"


def ratios():
    with SOURCE.open() as f:
        rows = sorted(csv.DictReader(f), key=lambda r: (r["participant_id"], r["window_start"]))
    phases = defaultdict(lambda: defaultdict(list))
    for a, b in itertools.pairwise(rows):
        if a["activity_family"] != "cycling":
            continue
        if (a["participant_id"], a["activity"]) != (b["participant_id"], b["activity"]):
            continue
        length = datetime.fromisoformat(b["window_start"]) - datetime.fromisoformat(
            a["window_start"]
        )
        if length.total_seconds() == 30:
            phases[a["participant_id"]][a["activity"]].append(
                (float(a["y_true"]), float(a["apple_raw"]))
            )

    def ratio(pairs):
        ref, watch = zip(*pairs, strict=True)
        assert sum(ref) > 0 and sum(watch) >= 0
        return sum(watch) / sum(ref)

    records = []
    for g in phases.values():
        if g["cycle_low"] and g["cycle_high"]:
            a, b = g["cycle_low"], g["cycle_high"]
            records.append((ratio(a + b), ratio(a), ratio(b), len(a) + len(b)))
    return records


def factors(s):
    pooled, low, high = [1 / median(x[i] for x in s) for i in range(3)]
    # Move only as far as supported by both activity intensities.
    cautious = median([1, low, high])
    return pooled, low, high, cautious


def estimate(device, rows, f):
    return [abs(s.watches[device] * f - s.criterion) for s in rows]


def small_panel(device, paired, factor):
    """A post-hoc safeguard. Only the calibration subset can choose the rule."""
    rng = Random(20261214)

    def compare(train, person):
        raw = person.watches[device]
        _, local, constant = held_out_prediction(train, raw, device, device)
        return [abs(person.criterion - z) for z in (raw, raw * factor, local, constant)]

    results = []
    for budget in (5, 10, 20):
        means = []
        selected = [0] * 4
        for _ in range(300):
            people = rng.sample(paired, len(paired))
            train, test = people[:budget], people[budget:]
            assert {r.person for r in test}.isdisjoint(r.person for r in train)
            internal = [compare(train[:i] + train[i + 1 :], r) for i, r in enumerate(train)]
            risk = [sum(col) for col in zip(*internal, strict=True)]
            choice = min(range(4), key=risk.__getitem__)
            selected[choice] += 1
            losses = [compare(train, r) for r in test]
            scores = [sum(col) / len(test) for col in zip(*losses, strict=True)]
            means.append([*scores, scores[choice]])
        results.append(
            {
                "budget": budget,
                "selected": selected,
                "mae": [round(mean(col), 5) for col in zip(*means, strict=True)],
                "better_than_raw": sum(m[-1] < m[0] for m in means),
            }
        )
    return results


def compute(args):
    source = ratios()
    frozen = factors(source)
    nonzero = [s for s in source if min(s[:3]) > 0]
    reduced = factors(nonzero)
    deleted = [factors(source[:i] + source[i + 1 :]) for i in range(len(source))]
    target, counts = session_panel(Path(os.environ["DEFICITLENS_PAIRED_WORKBOOK"]))
    paired = [s for s in target if len(s.watches) == len(DEVICES)]
    assert len(paired) == 41 and len(source) > 10
    boots = defaultdict(list)
    rng = Random(20261214)
    # A participant is one resampling unit, including both phases or all four watches.
    for _ in range(3000):
        f = factors(rng.choices(source, k=len(source)))
        test = rng.choices(paired, k=len(paired))
        for d in DEVICES:
            raw = sum(estimate(d, test, 1))
            for i in (0, 3):
                boots[d, i].append((raw - sum(estimate(d, test, f[i]))) / len(test))
    out = []
    for d in DEVICES:
        raw = estimate(d, paired, 1)
        errs = [raw] + [estimate(d, paired, v) for v in frozen]
        # Label-using comparators only. They are never used to choose the transfer factor.
        fitted, naive = [], []
        for i, r in enumerate(paired):
            _, local, constant = held_out_prediction(
                paired[:i] + paired[i + 1 :], r.watches[d], d, d
            )
            fitted.append(abs(local - r.criterion))
            naive.append(abs(constant - r.criterion))
        errs.extend([fitted, naive])
        more = [t for t in target if d in t.watches]
        diagnostics = []
        for i in (0, 3):
            active = errs[i + 1]
            pairdiff = [x - y for x, y in zip(raw, active, strict=True)]
            ranges = [mean(raw) - mean(estimate(d, paired, q[i])) for q in deleted]
            original = mean(estimate(d, more, 1))
            band = sorted(boots[d, i])
            diagnostics.append(
                {
                    "gain": round(mean(pairdiff), 5),
                    "improved": sum(x > 0 for x in pairdiff),
                    "refit_range": [round(func(ranges), 5) for func in (min, max)],
                    "bootstrap": [round(band[j], 5) for j in (75, 2924)],
                    "positive_only_gain": round(
                        mean(raw) - mean(estimate(d, paired, reduced[i])), 5
                    ),
                    "available_n": len(more),
                    "available_gain": round(original - mean(estimate(d, more, frozen[i])), 5),
                }
            )
        out.append(
            {
                "device": d,
                "calibration": small_panel(d, paired, frozen[0]),
                "mae": [round(mean(g), 5) for g in errs],
                "median": [round(median(g), 5) for g in errs],
                "sensitivity": diagnostics,
            }
        )
    return {
        "source_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        "target_sha256": SOURCE_HASH,
        "complete_source": len(source),
        "intervals": sum(s[3] for s in source),
        "positive_only": len(nonzero),
        "sensitivity_factors": [round(z, 8) for z in reduced],
        "multipliers": [round(z, 8) for z in frozen],
        "target": counts,
        "methods": [
            "Raw",
            "Combined",
            "Low effort",
            "High effort",
            "Consensus",
            "Local offset",
            "Local median",
        ],
        "rows": out,
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)

    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    value = compute(args)
    path = Path(__file__).resolve().parent / "results.json"
    body = json.dumps(value, indent=2, allow_nan=False) + "\n"
    if args.check:
        if json.loads(path.read_text()) != value:
            raise ValueError("Computed results differ from the archive")
    else:
        path.write_text(body)
    print("Verified", len(value["rows"]), "comparisons")
