"""Can unsigned published errors rule out transporting the fixed cycling multiplier?"""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
from statistics import mean
from zipfile import ZipFile

from deficitlens.data.registry import checksum
from deficitlens.evaluation.device_switch import SOURCE_HASH, session_panel
from transfer.frontier import refits
from transfer.replay import SOURCE, factors, ratios

COMMIT = "90e00c2bcc1660ab7d608d70e5dbc56dfe04b810"
DIGEST = "af81fa7be12fccd2a194c707d6aa9895fcd4ce9576946a95a09c7036808edcf1"
NAMES = {"Apple": "AppleWatch_mape", "Fitbit": "Fitbit_mape"}
ROUNDING = 0.0005  # Percentage points, not a proportion.


def records(path):
    """Verify source contents rather than GitHub's ZIP compression or header."""
    with ZipFile(path) as archive:
        files = sorted(n for n in archive.namelist() if "/data/" in n and n.endswith(".json"))
        if len(files) != 30 or any(archive.getinfo(n).file_size > 4096 for n in files):
            raise ValueError("Unexpected participant file layout")
        payloads = [archive.read(n) for n in files]
    if hashlib.sha256(b"".join(payloads)).hexdigest() != DIGEST:
        raise ValueError("Unrecognised Harvard Slade Lab data release")
    return [json.loads(raw) for raw in payloads]


def load(path):
    """Keep only paired or single cycling errors for the original comparison."""
    panel = []
    people = set()
    for rows in records(path):
        (person,) = {r["cur_subj"] for r in rows}
        if person in people:
            raise ValueError("Repeated participant")
        people.add(person)
        ride = [r for r in rows if r["cur_exer"] == "overground_bike"]
        if ride:
            (row,) = ride
            panel.append({k: row[v] for k, v in NAMES.items() if row.get(v) is not None})
    return panel, len(people)


def bounds(error, c):
    """Triangle and reverse triangle inequalities, with errors in percent."""
    if not (math.isfinite(error) and error >= 0 and math.isfinite(c) and c >= 1):
        raise ValueError("Expected nonnegative MAPE and an upward multiplier")
    return abs(c * error - 100 * (c - 1)), c * error + 100 * (c - 1)


def floor_delta(errors, c, missing=0):
    """Worst case for the raw watch. Allow rounding and arbitrary missing MAPE."""
    if not errors or not isinstance(missing, int) or missing < 0:
        raise ValueError("Need observed errors and a nonnegative missing count")
    # The V-shaped lower envelope minus raw error is minimised at its vertex.
    bounds(0, c)
    kink = 100 * (1 - 1 / c)
    total = -missing * kink
    for e in errors:
        bounds(e, c)
        x = min(e + ROUNDING, max(e - ROUNDING, kink))
        total += bounds(x, c)[0] - x
    return total / (len(errors) + missing)


def reveal(rows, watch, c):
    """Mask the signs in the earlier workbook, then check each known result."""
    observed = []
    for session in rows:
        if watch not in session.watches:
            continue
        ratio = session.watches[watch] / session.criterion
        lo, hi = bounds(100 * abs(ratio - 1), c)
        actual = 100 * abs(c * ratio - 1)
        if not lo - 1e-8 <= actual <= hi + 1e-8:
            raise ValueError("An observed corrected error fell outside its bounds")
        observed.append((lo, actual, hi))
    return {
        "n": len(observed),
        "lower_actual_upper": [round(mean(col), 5) for col in zip(*observed, strict=True)],
    }


def compute(path, workbook):
    panel, count = load(path)
    source = ratios()
    frozen = factors(source)[0]
    reference, _ = session_panel(workbook)
    candidates = refits([x[0] for x in source], 8)
    paired = [row for row in panel if len(row) == 2]
    report = {
        "outdoor_commit": COMMIT,
        "ordered_payloads_sha256": DIGEST,
        "weee_sha256": checksum(SOURCE),
        "paee_sha256": SOURCE_HASH,
        "devices": {},
        "input_participants": count,
        "cycling_rows": len(panel),
        "paired": len(paired),
        "multiplier": round(frozen, 8),
        "distinct_source_refits": len(candidates),
        "source_min_retained": 8,
        "units": "MAPE in percent, differences in percentage points",
    }
    for name in NAMES:
        full = [row[name] for row in panel if name in row]
        matched = [row[name] for row in paired]
        if any(not 0 <= x <= 100 for x in full):
            raise ValueError("Outdoor two-sign interpretation requires errors up to 100%")
        low, high = zip(*(bounds(x, frozen) for x in matched), strict=True)
        sensitivity = [
            min(floor_delta(matched, c) for c in refits([x[0] for x in source], retained))
            for retained in range(len(source), 7, -1)
        ]
        report["devices"][name] = {
            "paired_min_delta_by_source_exclusions_0_to_8": [round(x, 5) for x in sensitivity],
            "available": len(full),
            "paired_raw": round(mean(matched), 5),
            "paired_bounds": [round(mean(low), 5), round(mean(high), 5)],
            "paired_min_delta_pp": round(floor_delta(matched, frozen), 5),
            "all_available_min_delta_pp": round(floor_delta(full, frozen), 5),
            "all_30_min_delta_pp": round(floor_delta(full, frozen, count - len(full)), 5),
            "paired_best_refit_floor_pp": round(
                min(floor_delta(matched, c) for c in candidates), 5
            ),
            "individual_raw_wins_guaranteed": sum(floor_delta([e], frozen) > 0 for e in matched),
            "prior_lab_unmask": reveal(reference, name, frozen),
        }
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = compute(args.archive, Path(os.environ["DEFICITLENS_PAIRED_WORKBOOK"]))
    output = Path(__file__).with_suffix(".json")
    if args.check:
        if json.loads(output.read_text()) != result:
            raise SystemExit("Outdoor transport bounds changed")
    else:
        output.write_text(json.dumps(result, indent=2) + "\n")
