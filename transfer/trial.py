"""Would choosing a watch on one paired activity improve the rest of a wearer's day?"""

import argparse
import json
from bisect import bisect_right
from collections import defaultdict
from itertools import combinations
from math import comb
from pathlib import Path

from transfer.field_choice import TASKS, milli
from transfer.outdoors import COMMIT, DIGEST, NAMES, records

OUT = Path(__file__).with_suffix(".json")
MARGINS = (0, 5, 10, 20)
CAPS = (50, 100, 200)
# Six makes every mean over one, two or three observed targets integral.
SCALE = 6000


def read(path):
    people = {}
    for rows in records(path):
        (key,) = {r["cur_subj"] for r in rows}
        if key in people:
            raise ValueError("Duplicate wearer")
        tasks = {}
        for r in rows:
            name = r["cur_exer"]
            if name not in TASKS or name in tasks:
                raise ValueError("Unknown or repeated task")
            tasks[name] = tuple(None if r.get(f) is None else milli(r[f]) for f in NAMES.values())
        people[key] = tasks
    if len(people) != 30:
        raise ValueError("Incomplete roster")
    return list(people.values())


def switch(pair, margin):
    """A strict margin on the measured anchor. No calibration, no switch."""
    a, b = pair
    return a is not None and b is not None and a - b > 1000 * margin


def subset_count(deltas, k, observed):
    """Count assignments at least as good as the measured one, including all ties."""
    if not 0 <= k <= len(deltas):
        raise ValueError("Invalid assignment size")
    a, b = deltas[: len(deltas) // 2], deltas[len(deltas) // 2 :]
    count = 0
    for i in range(max(0, k - len(b)), min(len(a), k) + 1):
        right = sorted(map(sum, combinations(b, k - i)))
        count += sum(bisect_right(right, observed - sum(s)) for s in combinations(a, i))
    return count


def mean6(values):
    if not values or 6 % len(values):
        raise ValueError("Need one to three paired target activities")
    return sum(values) * (6 // len(values))


def assignment(sample, anchor, margin):
    alternative = []
    groups = defaultdict(list)
    missing = [0, 0]
    signed_known = 0
    available = 0
    anchors = 0
    for tasks in sample:
        lead = tasks.get(anchor, (None, None))
        anchors += int(None not in lead)
        take = switch(lead, margin)
        alternative.append(take)
        test = {k: tasks.get(k, (None, None)) for k in TASKS if k != anchor}
        paired = {k: t for k, t in test.items() if None not in t}
        available += len(paired)
        for name, choice in [
            ("apple", lambda _: 0),
            ("fitbit", lambda _: 1),
            ("bath", lambda k: int(k == "overground_run")),
            ("trial", lambda _, v=int(take): v),
        ]:
            groups[name].append(mean6([t[choice(k)] for k, t in paired.items()]))
        # Fill each missing cell only once. The default and the trial coincide
        # for non-switchers, including when the common result is unobserved.
        if take:
            for a, b in test.values():
                signed_known += (b or 0) - (a or 0)
                missing[0] += int(a is None)
                missing[1] += int(b is None)
    n = len(sample)
    if n < 2:
        raise ValueError("Insufficient wearers")
    diffs = [b - a for a, b in zip(groups["apple"], groups["fitbit"], strict=True)]
    picked = [d if flag else 0 for d, flag in zip(diffs, alternative, strict=True)]
    total = sum(picked)
    k = sum(alternative)
    scale = SCALE * n
    avg = {name: round(sum(v) / scale, 6) for name, v in groups.items()}
    deletion = [(total - x) / ((n - 1) * SCALE) for x in picked]
    bounds = []
    for cap in CAPS:
        bounds.append(
            dict(
                cap=cap,
                low=round((signed_known - 1000 * cap * missing[0]) / (3000 * n), 6),
                high=round((signed_known + 1000 * cap * missing[1]) / (3000 * n), 6),
            )
        )
    return dict(
        anchor=anchor,
        margin=margin,
        people=n,
        anchors=anchors,
        switched=k,
        scored=available,
        planned=3 * n,
        errors=avg,
        delta=round(total / scale, 6),
        wins=sum(d < 0 for d in picked),
        ties=picked.count(0),
        losses=sum(d > 0 for d in picked),
        drop_one=[round(min(deletion), 6), round(max(deletion), 6)],
        shuffled=dict(
            choices=comb(n, k),
            at_least_as_good=subset_count(diffs, k, total),
            mean_delta=round(sum(diffs) * k / (scale * n), 6),
        ),
        missing_switched=missing,
        full_schedule=bounds,
    )


def analyze(sample):
    return [assignment(sample, a, m) for a in TASKS for m in MARGINS]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("outdoor", type=Path)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    panel = read(args.outdoor)
    complete = [p for p in panel if len(p) == 4 and all(None not in y for y in p.values())]
    report = {
        "commit": COMMIT,
        "digest": DIGEST,
        "all": analyze(panel),
        "complete": analyze(complete),
    }
    if args.check:
        if report != json.loads(OUT.read_text()):
            raise SystemExit("Watch transfer changed")
    else:
        OUT.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report["all"][0]))


if __name__ == "__main__":
    main()
