"""Recompute the independent Pixel Watch 3 session comparison without retaining raw data."""

import argparse
import csv
import hashlib
import io
import json
import math
import statistics
import urllib.request
from pathlib import Path

REV = "f40a19c56166bec0b5f93c5d9cee96b64483f430"
URL = (
    f"https://raw.githubusercontent.com/rorylambe/googlepixelwatch-validation/{REV}/"
    "VO2max_EnergyExpenditure_data.csv"
)
SHA256 = "36941fc5f630956e644fa80fe0d9907ded1880ddad9d2617af9481bbb440b864"
DOI = "10.1371/journal.pone.0356808"


def pairs(data):
    """The study's inclusion flag applies to VO2max, not energy comparisons."""
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("Unexpected source file")
    records = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
    unique = {row["participant_id"] for row in records}
    if len(unique) != len(records) or len(unique) != 34 or "" in unique:
        raise ValueError("Source counts changed")
    result = []
    for row in records:
        source = row["cosmed_ee"].strip().lower()
        token = row["pixel_ee"].strip().lower()
        if {token, source} & {"-", "no", ""}:
            continue
        criterion, watch = float(source), float(token)
        if not math.isfinite(criterion + watch) or criterion <= 0 or watch < 0:
            raise ValueError("Invalid energy record")
        result.append((criterion, watch))
    if len(result) != 30:
        raise ValueError("Expected 30 complete energy pairs")
    return result


def evaluate(rows):
    """Compute the participant-level device-minus-criterion agreement and omission sensitivity."""
    errors = [p - c for c, p in rows]
    bias = statistics.mean(errors)
    half_width = 1.96 * statistics.stdev(errors)
    absolute = [abs(x) for x in errors]
    return {
        "bias_kcal": bias,
        "loa_lower_kcal": bias - half_width,
        "loa_upper_kcal": bias + half_width,
        "mae_kcal": statistics.mean(absolute),
        "mape_pct": statistics.mean(100 * abs(p - c) / c for c, p in rows),
    }


def report(data):
    rows = pairs(data)
    vals = evaluate(rows)
    expected = {
        "bias_kcal": -8.43,
        "loa_lower_kcal": -72.75,
        "loa_upper_kcal": 55.88,
        "mae_kcal": 26.10,
        "mape_pct": 15.02,
    }
    if {k: round(v, 2) for k, v in vals.items()} != expected:
        raise ValueError("Failed to reproduce published session-energy agreement")
    omitted = [evaluate(rows[:i] + rows[i + 1 :]) for i in range(len(rows))]
    return {
        "doi": DOI,
        "source": URL,
        "sha256": SHA256,
        "enrolled": 34,
        "pairs": len(rows),
        "incomplete_energy_pairs": 34 - len(rows),
        "session_totals": {k: round(v, 6) for k, v in vals.items()},
        "leave_one_person_out_range": {
            k: [round(f(item[k] for item in omitted), 6) for f in (min, max)] for k in vals
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--input", type=Path, help="Use a previously downloaded pinned CSV")
    args = parser.parse_args()
    if args.input:
        contents = args.input.read_bytes()
    else:
        with urllib.request.urlopen(URL, timeout=25) as response:
            contents = response.read()
    result = report(contents)
    dest = Path(__file__).with_suffix(".json")
    if args.check:
        if result != json.loads(dest.read_text()):
            raise ValueError("Aggregate comparison changed")
    else:
        dest.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(result["session_totals"])
