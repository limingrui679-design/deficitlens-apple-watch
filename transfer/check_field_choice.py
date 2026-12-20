"""Independent raw-file check: enumerate all five-person outdoor calibration sets.

Use identical participant splits for calibration and its complement. The fast
algorithm need not enumerate them and is deliberately not imported here.
"""

import argparse
import hashlib
import json
from itertools import combinations
from math import comb
from pathlib import Path
from zipfile import ZipFile

import numpy as np

TASKS = ["overground_walk", "overground_run", "overground_bike", "realworld_walk"]
HERE = Path(__file__).parent


def direct(archive, saved):
    with ZipFile(archive) as z:
        blobs = [z.read(p) for p in sorted(z.namelist()) if "/data/" in p and p.endswith(".json")]
    if len(blobs) != 30 or hashlib.sha256(b"".join(blobs)).hexdigest() != saved["field_sha256"]:
        raise ValueError("Unverified input")
    pairs = np.zeros((30, 4, 2), dtype=np.int64)
    seen = set()
    for i, data in enumerate(blobs):
        rows = json.loads(data)
        (who,) = {row["cur_subj"] for row in rows}
        if who in seen:
            raise ValueError("Repeated participant")
        seen.add(who)
        for row in rows:
            errors = (row.get("AppleWatch_mape"), row.get("Fitbit_mape"))
            if None not in errors:
                pairs[i, TASKS.index(row["cur_exer"])] = [round(x * 1000) for x in errors]
    # 12 is divisible by both three and four. Keep the paired contrasts integer.
    n = np.count_nonzero(np.any(pairs != 0, axis=2), axis=1)
    if sorted(n.tolist()) != [3] * 11 + [4] * 19:
        raise ValueError("Coverage differs")
    weighted = pairs * (12 // n)[:, None, None]
    all_scores = weighted.sum(axis=0)
    groups = np.array(list(combinations(range(30), 5)), dtype=np.int32)
    if len(groups) != comb(30, 5):
        raise ValueError("Incomplete enumeration")
    lab = np.array([0, 1, 0, 0])
    results = {}
    for method in ("mean", "majority"):
        gap = pairs[:, :, 0] - pairs[:, :, 1]
        training = np.sign(gap) if method == "majority" else gap
        votes = training[groups].sum(axis=1)
        use_fitbit = np.where(votes == 0, lab, votes > 0).astype(bool)
        held_in = weighted[groups].sum(axis=1)
        unseen = all_scores - held_in
        apparent = np.where(use_fitbit, held_in[:, :, 1], held_in[:, :, 0]).sum(axis=1)
        test = np.where(use_fitbit, unseen[:, :, 1], unseen[:, :, 0]).sum(axis=1)
        difference = test - unseen[:, :, 0].sum(axis=1)
        expected = next(q for q in saved["all"][method] if q["people_to_select"] == 5)
        for name, total, size in (("apparent", apparent, 5), ("held_out", test, 25)):
            score = round(int(total.sum()) / (len(groups) * 12000 * size), 6)
            if score != expected[name]:
                raise ValueError(f"{method} {name} differs")
        results[method] = {
            key: int(np.count_nonzero(mask))
            for key, mask in [
                ("better", difference < 0),
                ("tied", difference == 0),
                ("worse", difference > 0),
            ]
        }
    return {"five_person_splits": len(groups), "versus_apple_on_same_25": results}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    saved = json.loads((HERE / "field_choice.json").read_text(encoding="utf-8"))
    summary = direct(args.archive, saved)
    path = HERE / "field_choice_five.json"
    payload = json.dumps(summary, indent=2) + "\n"
    if args.check:
        if payload != path.read_text(encoding="utf-8"):
            raise SystemExit("Direct split comparison changed")
    else:
        path.write_text(payload, encoding="utf-8")
    print(summary)


if __name__ == "__main__":
    main()
