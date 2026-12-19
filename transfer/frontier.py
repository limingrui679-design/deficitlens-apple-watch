"""Exact case-deletion sensitivity for the WEEE-to-PAEE cycling multiplier."""

import argparse
import json
import math
import os
from itertools import combinations
from pathlib import Path
from statistics import median

from deficitlens.data.registry import checksum
from deficitlens.evaluation.device_switch import DEVICES, SOURCE_HASH, session_panel
from transfer.replay import SOURCE, ratios


def refits(values, retained):
    """All distinct factors after leaving at least 'retained' source people.

    One or two centre ranks determine the median. Larger subsets can shed their
    outermost pair without changing those ranks, so two adjacent sizes suffice.
    """
    if not 1 <= retained <= len(values) or any(not math.isfinite(x) or x <= 0 for x in values):
        raise ValueError("Expected a valid retention count and positive finite pooled ratios")
    ordered = sorted(values)
    factors = set()
    for k in range(retained, min(retained + 1, len(values)) + 1):
        centre = 1 if k % 2 else 2
        margin = (k - centre) // 2
        candidates = ordered[margin : len(values) - margin]
        for middle in combinations(candidates, centre):
            factors.add(1 / median(middle))
    return sorted(factors)


def frontier(pairs, factors):
    """Minimum corrected minus raw MAE by number of target deletions allowed."""
    if (
        not pairs
        or not factors
        or any(not (math.isfinite(x) and math.isfinite(y) and x >= 0 and y > 0) for x, y in pairs)
    ):
        raise ValueError("Expected paired measurements and candidate factors")
    bounds = [math.inf] * len(pairs)
    for factor in factors:
        # Both methods must retain exactly the same people. The k smallest paired
        # differences minimise their mean over any subset of at least k.
        differences = sorted(abs(x * factor - y) - abs(x - y) for x, y in pairs)
        cumulative = 0.0
        for k, diff in enumerate(differences, 1):
            cumulative += diff
            bounds[-k] = min(bounds[-k], cumulative / k)
    return bounds


def compute(path):
    target, _ = session_panel(path)
    source = [row[0] for row in ratios()]
    matched = [s for s in target if len(s.watches) == len(DEVICES)]
    if (len(source), len(matched)) != (16, 41):
        raise ValueError("Unexpected source or target cohort")
    report = {
        "source_sha256": checksum(SOURCE),
        "target_sha256": SOURCE_HASH,
        "source_n": len(source),
        "unit": "Minimum paired MAE increase, corrected minus raw, kcal/session",
        "index": "Each curve starts at zero target exclusions and ends with one retained person.",
        "source_budgets": [],
    }
    for removed in range(len(source)):
        multipliers = refits(source, len(source) - removed)
        row = {
            "max_removed": removed,
            "distinct_refits": len(multipliers),
            "min_multiplier": round(min(multipliers), 8),
        }
        for label, sessions in [("matched", matched), ("available", target)]:
            results = {}
            for device in DEVICES:
                pairs = [(s.watches[device], s.criterion) for s in sessions if device in s.watches]
                curve = frontier(pairs, multipliers)
                results[device] = {
                    "target_n": len(pairs),
                    "first_win_after_removing": next(
                        (i for i, value in enumerate(curve) if value < 0), None
                    ),
                    "curve": [round(v, 6) for v in curve],
                }
            row[label] = results
        report["source_budgets"].append(row)
    return report


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    report = compute(Path(os.environ["DEFICITLENS_PAIRED_WORKBOOK"]))
    output = Path(__file__).with_suffix(".json")
    if cli.parse_args().check:
        if json.loads(output.read_text()) != report:
            raise ValueError("Case-deletion frontier changed")
    else:
        output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print("Verified all source budgets on matched and available panels.")
