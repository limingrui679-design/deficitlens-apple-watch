"""Recalculate trial scores and assignment ranks from verified outdoor rows."""

import argparse
import json
from decimal import Decimal
from math import comb, isclose
from pathlib import Path

from transfer.outdoors import COMMIT, DIGEST, records

FIELDS = ("AppleWatch_mape", "Fitbit_mape")
KEYS = ("overground_walk", "realworld_walk", "overground_run", "overground_bike")


def count_lower(values, k, limit):
    """Count k-subsets by prefix recursion, pruning with attainable endpoint sums."""
    prefix = [0]
    for value in sorted(values):
        prefix.append(prefix[-1] + value)

    def visit(size, want, ceiling):
        if want > size or prefix[want] > ceiling:
            return 0
        if prefix[size] - prefix[size - want] <= ceiling:
            return comb(size, want)
        return visit(size - 1, want, ceiling) + visit(
            size - 1, want - 1, ceiling - prefix[size] + prefix[size - 1]
        )

    return visit(len(values), k, limit)


def verify(raw, row):
    anchor = row["anchor"]
    people = len(raw)
    slots = [key for key in KEYS if key != anchor]
    known = []
    changes = []
    assigned = []
    scores = {k: [] for k in ["apple", "fitbit", "bath", "trial"]}
    tags = {"anchors": 0, "scored": 0, "planned": 3 * people, "people": people}
    for person in raw:
        a, b = person.get(anchor, [None, None])
        both = a is not None and b is not None
        tags["anchors"] += int(both)
        take = both and a > b + row["margin"] * 1000
        assigned.append(take)
        trials = [(t, person[t]) for t in slots if t in person and None not in person[t]]
        tags["scored"] += len(trials)
        for name, x in scores.items():
            total = 0
            for t, pair in trials:
                which = {
                    "apple": 0,
                    "fitbit": 1,
                    "bath": int(t == "overground_run"),
                    "trial": int(take),
                }
                total += pair[which[name]]
            x.append(total * (6 // len(trials)))
        changes.append(scores["fitbit"][-1] - scores["apple"][-1])
        if take:
            known.extend(person.get(t, [None, None]) for t in slots)
    realized = [a - b for a, b in zip(scores["trial"], scores["apple"], strict=True)]
    total = sum(realized)
    k = sum(assigned)
    tags.update(
        switched=k,
        wins=sum(v < 0 for v in realized),
        ties=realized.count(0),
        losses=sum(v > 0 for v in realized),
    )
    assert all(row[key] == v for key, v in tags.items())

    def close(value, test):
        assert isclose(value, test, abs_tol=5.01e-7, rel_tol=0), (value, test)

    for name, x in scores.items():
        close(row["errors"][name], sum(x) / (people * 6000))
    close(row["delta"], total / (6000 * people))
    drops = [
        sum(v for i, v in enumerate(realized) if i != j) / (6000 * (people - 1))
        for j in range(people)
    ]
    close(row["drop_one"][0], min(drops))
    close(row["drop_one"][1], max(drops))
    control = row["shuffled"]
    assert control["choices"] == comb(people, k)
    assert control["at_least_as_good"] == count_lower(changes, k, total)
    close(control["mean_delta"], sum(changes) * k / (6000 * people**2))
    assert row["missing_switched"] == [sum(p[i] is None for p in known) for i in (0, 1)]
    assert [p["cap"] for p in row["full_schedule"]] == [50, 100, 200]
    for case in row["full_schedule"]:
        for direction in ("low", "high"):
            fill = case["cap"] * 1000

            def difference(a, b, d=direction, cap=fill):
                if a is None:
                    a = cap if d == "low" else 0
                if b is None:
                    b = cap if d == "high" else 0
                return b - a

            close(case[direction], sum(difference(*pair) for pair in known) / (3000 * people))


def main():
    if not __debug__:
        raise SystemExit("Run without -O")
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("path", type=Path)
    args = cli.parse_args()
    data = json.loads(Path(__file__).with_name("trial.json").read_text())
    assert data["commit"] == COMMIT and data["digest"] == DIGEST
    raw = []
    for group in records(args.path):
        measurements = {
            r["cur_exer"]: [
                None if r.get(k) is None else int(Decimal(str(r[k])) * 1000) for k in FIELDS
            ]
            for r in group
        }
        assert len(measurements) == len(group)
        raw.append(measurements)
    full = [p for p in raw if all(k in p and None not in p[k] for k in KEYS)]
    assert (len(raw), len(full)) == (30, 19)
    for label, panel in [("all", raw), ("complete", full)]:
        assert [(q["anchor"], q["margin"]) for q in data[label]] == [
            (key, m) for key in KEYS for m in [0, 5, 10, 20]
        ]
        for row in data[label]:
            verify(panel, row)
    print("32 anchor settings, 96 bounded schedules and all assignment ranks match.")


if __name__ == "__main__":
    main()
