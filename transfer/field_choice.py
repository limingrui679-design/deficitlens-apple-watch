"""Transfer a device choice from Bath to the field and price local reuse bias.

One split selects a set of *people* for local calibration. All of each person's
activities travel together. Linearity lets us integrate every subset by
marginalizing a single activity at a time, without assuming independent bouts.
"""

import argparse
import json
from functools import lru_cache
from math import comb, isfinite
from pathlib import Path
from statistics import mean

import numpy as np

from transfer.bath import SOURCE, panels
from transfer.outdoors import COMMIT, DIGEST, NAMES, records

OUT = Path(__file__).with_suffix(".json")
TASKS = {
    "overground_walk": "Walking",
    "realworld_walk": "Walking",
    "overground_run": "Jogging",
    "overground_bike": "Cycling",
}
MODELS = ("Apple", "Fitbit")
BUDGETS = (0, 1, 3, 5, 10, 15, 20, 25)


def lab_policy(path):
    """Select on Bath alone. The global option gives each lab task equal weight."""
    by_task = {}
    for task, x, y in panels(path):
        if task not in TASKS.values():
            continue
        if len(y) != 30 or np.min(y) <= 0:
            raise ValueError("Check Bath reference panel")
        losses = np.abs(x[:, -2:] / y[:, None] - 1) * 100
        point = losses.mean(axis=0)
        by_task[task] = {
            "n": len(y),
            "mape": [round(float(v), 6) for v in point],
            "choice": MODELS[int(np.argmin(point))],
        }
    if set(by_task) != set(TASKS.values()):
        raise ValueError("Incomplete task map")
    global_loss = [mean(q["mape"][i] for q in by_task.values()) for i in range(2)]
    return {"single": MODELS[int(np.argmin(global_loss))], "tasks": by_task}


def milli(e):
    if (
        not isinstance(e, (int, float))
        or not isfinite(e)
        or e < 0
        or abs(e * 1000 - round(e * 1000)) > 1e-7
    ):
        raise ValueError("Expected errors on the release's 0.001 percentage point grid")
    return round(e * 1000)


def field_panel(path):
    people = {}
    for rows in records(path):
        (person,) = {row["cur_subj"] for row in rows}
        if person in people:
            raise ValueError("Repeated wearer file")
        tasks = {}
        seen = set()
        for row in rows:
            task = row["cur_exer"]
            if task in seen or task not in TASKS:
                raise ValueError("Unexpected or repeated activity")
            seen.add(task)
            if all(row.get(k) is not None for k in NAMES.values()):
                tasks[task] = tuple(milli(row[NAMES[watch]]) for watch in MODELS)
        if not tasks:
            raise ValueError("No paired observation")
        people[person] = tasks
    return list(people.values())


def half_sums(values):
    """Sorted arrays of all sums, grouped by subset size. Duplicate sums retain their mass."""
    out = [np.array([0], dtype=np.int64)]
    for value in values:
        out = [
            out[0],
            *(np.concatenate((a, b + value)) for a, b in zip(out[1:], out[:-1], strict=True)),
            out[-1] + value,
        ]
    return [np.sort(x) for x in out]


@lru_cache(maxsize=2048)
def choices(others, focal, fallback, vote, budgets):
    """Count choices of Apple for an unseen person and for that same person reused in fitting.

    The values are Fitbit error minus Apple error. Missing pairs abstain.
    Ties in either local rule retain the lab's activity choice.
    """
    split = len(others) // 2
    left, right = half_sums(others[:split]), half_sums(others[split:])
    n = len(others)
    out = {}
    # At equality, count Apple only when Bath also chose it.
    side = "left" if fallback else "right"
    for m in budgets:
        if not 0 <= m <= n:
            raise ValueError("Need at least one person outside calibration")
        counts = np.zeros(3, dtype=np.int64)
        reused = 0
        # One unit of uncertainty per matched pair from rounding two errors.
        # Counting even missing pairs in this allowance is conservative.
        width = 0 if vote else m
        margins = np.array([-width, 0, width], dtype=np.int64)
        for j, a in enumerate(left):
            for k in (m - j, m - j - 1):
                if not 0 <= k < len(right):
                    continue
                b = right[k]
                x, y = (a, b) if a.size <= b.size else (b, a)
                if j + k == m:
                    thresholds = -x[:, None] - margins
                    counts += (y.size - np.searchsorted(y, thresholds, side=side)).sum(axis=0)
                else:
                    reused += int((y.size - np.searchsorted(y, -x - focal, side=side)).sum())
        out[m] = (*[int(v) for v in counts], reused)
    return out


def local(panel, lab, vote, budgets):
    """Test averages are per person first. The calibration average is a diagnostic only."""
    n = len(panel)
    parts = {m: [] for m in budgets}
    for task, source in TASKS.items():
        losses = [person.get(task) for person in panel]
        fallback = lab["tasks"][source]["choice"] == "Apple"

        def contrast(pair, by_vote=vote):
            if pair is None:
                return 0
            gap = pair[1] - pair[0]
            if by_vote and abs(gap) <= 1:
                raise ValueError("A rounded result could change a vote")
            return (1 if gap > 0 else -1) if by_vote else gap

        gaps = tuple(map(contrast, losses))
        for i, pair in enumerate(losses):
            if pair is None:
                continue
            rest = tuple(sorted(gaps[:i] + gaps[i + 1 :]))
            decisions = choices(rest, gaps[i], fallback, vote, budgets)
            weight = 1 / (1000 * n * len(panel[i]))
            for m, (few, main, many, leak) in decisions.items():

                def loss(apple, size=m, values=pair, total=n):
                    return values[1] + (values[0] - values[1]) * apple / comb(total - 1, size)

                extremes = (loss(few), loss(many))
                parts[m].append(
                    weight
                    * np.array(
                        [
                            loss(main),
                            min(extremes) - 0.5,
                            max(extremes) + 0.5,
                            loss(leak, m - 1) if m else 0,
                        ]
                    )
                )
    result = []
    for m, values in parts.items():
        test, low, high, reused = map(float, np.sum(values, axis=0))
        result.append(
            {
                "people_to_select": m,
                "subsets": comb(n, m),
                "held_out": round(test, 6),
                "rounding_envelope": [
                    float(np.floor(low * 1e6) / 1e6),
                    float(np.ceil(high * 1e6) / 1e6),
                ],
                "apparent": round(reused, 6) if m else None,
                "optimism_pp": round(test - reused, 6) if m else None,
            }
        )
    return result


def score(panel, lab):
    plans = {watch: dict.fromkeys(TASKS, watch) for watch in MODELS}
    plans["lab_activity"] = {k: lab["tasks"][s]["choice"] for k, s in TASKS.items()}
    baseline = {
        key: round(
            mean(
                mean(pair[MODELS.index(assigned[t])] for t, pair in person.items()) / 1000
                for person in panel
            ),
            6,
        )
        for key, assigned in plans.items()
    }
    budgets = tuple(m for m in BUDGETS if m < len(panel))
    output = {"people": len(panel), "pairs": sum(map(len, panel)), "fixed": baseline}
    for rule, vote in [("majority", True), ("mean", False)]:
        output[rule] = local(panel, lab, vote, budgets)
        if output[rule][0]["held_out"] != baseline["lab_activity"]:
            raise ValueError("At zero budget the source policy must be recovered")
    return output


def report(bath, field):
    lab = lab_policy(bath)
    panel = field_panel(field)
    per_task = {}
    for t in TASKS:
        pairs = [p[t] for p in panel if t in p]
        per_task[t] = {
            "pairs": len(pairs),
            "mape": [round(mean(row) / 1000, 6) for row in zip(*pairs, strict=True)],
        }
    return {
        "bath_sha256": SOURCE,
        "field_sha256": DIGEST,
        "release": COMMIT,
        "order": MODELS,
        "lab": lab,
        "field": per_task,
        "all": score(panel, lab),
        "complete": score([p for p in panel if len(p) == len(TASKS)], lab),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bath", type=Path)
    parser.add_argument("outdoor", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data = report(args.bath, args.outdoor)
    raw = json.dumps(data, indent=2) + "\n"
    if args.check:
        if OUT.read_text(encoding="utf-8") != raw:
            raise SystemExit("Field comparison changed")
    else:
        OUT.write_text(raw, encoding="utf-8")
    print(data["lab"], data["all"]["fixed"], data["complete"]["fixed"])
    for method in ("majority", "mean"):
        print(
            method,
            [(r["people_to_select"], r["held_out"], r["apparent"]) for r in data["all"][method]],
        )


if __name__ == "__main__":
    main()
