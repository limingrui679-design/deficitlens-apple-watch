"""Choose a recorded stream by activity. Refit every rule without the scored wearer."""

import argparse
import json
from itertools import product
from math import ceil
from pathlib import Path

import numpy as np

from transfer import slade

HERE = Path(__file__).resolve().parent
POLICIES = tuple(product(range(2), repeat=4))
BUDGETS = (0, 5, 10)


def trial_weights(person):
    _, index, counts = np.unique(person, return_counts=True, return_inverse=True)
    return 1 / (len(counts) * counts[index])


def costs(policy, kind, loss, weight):
    index = np.arange(len(kind))
    stream = np.asarray(policy)[kind]
    chosen = loss[index, stream]
    change = loss[index, 1 - stream] - chosen
    return chosen @ weight, change * weight


def upper(start, delta, k):
    # For an at-most budget, a reversal that lowers loss can be skipped.
    return float(start + np.sort(np.maximum(delta, 0))[::-1][:k].sum())


def dynamic(start, delta):
    """Independent skip/take recursion for all budgets in one pass."""
    table = np.full(len(delta) + 1, start)
    for d in delta:
        table[1:] = np.maximum(table[1:], table[:-1] + d)
    return table


def choose(person, kind, loss):
    if set(kind) != set(range(4)) or not np.isfinite(loss).all() or (loss < 0).any():
        raise ValueError("Missing activity or invalid error")
    weights = trial_weights(person)
    values = {p: costs(p, kind, loss, weights) for p in POLICIES}
    plans = {}
    for b in BUDGETS:
        k = ceil(len(person) * b / 100)
        plans[b] = min(POLICIES, key=lambda p: (upper(*values[p], k), values[p][0], p))
    return plans


def route(person, kind, loss):
    selected = {b: np.zeros(len(person), dtype=int) for b in BUDGETS}
    rules = {b: [] for b in BUDGETS}
    for held in np.unique(person):
        other = person != held
        for b, policy in choose(person[other], kind[other], loss[other]).items():
            selected[b][~other] = np.array(policy)[kind[~other]]
            rules[b].append(policy)
    return selected, rules


def describe(person, loss, stream, rules):
    weight = trial_weights(person)
    base = loss[np.arange(len(person)), stream]
    difference = base - loss[:, 1]
    alt = (loss[np.arange(len(person)), 1 - stream] - base) * weight
    value = base @ weight
    reference = loss[:, 1] @ weight
    curve = dynamic(value, alt)
    sorted_curve = [upper(value, alt, k) for k in range(len(person) + 1)]
    if not np.allclose(sorted_curve, curve, atol=1e-9, rtol=0):
        raise ValueError("Switch allocation mismatch")
    cutoff = next((i for i, v in enumerate(curve) if v >= reference - 1e-9), None)
    grouped = np.array([difference[person == p].mean() for p in np.unique(person)])
    if abs(grouped.mean() - (value - reference)) > 1e-9:
        raise ValueError("Trial weights changed")
    by_wearer = dynamic(value, np.array([alt[person == i].sum() for i in np.unique(person)]))
    wearer_limit = next((i for i, v in enumerate(by_wearer) if v >= reference - 1e-9), None)
    random_limit = next(
        (i for i in range(len(person) + 1) if value + i * alt.mean() >= reference - 1e-9), None
    )
    return dict(
        wearer_worst_w=[round(float(t), 6) for t in by_wearer],
        first_wearer_count=wearer_limit,
        random_count_at_break_even=random_limit,
        mae_w=round(float(value), 6),
        better_people=int((grouped < -1e-9).sum()),
        worse_people=int((grouped > 1e-9).sum()),
        unchanged_people=int((np.abs(grouped) <= 1e-9).sum()),
        worst_w=[round(float(t), 6) for t in curve],
        first_reversal_count=cutoff,
        fitted_rules={"".join(map(str, p)): rules.count(p) for p in sorted(set(rules))},
    )


def compute(path):
    person, kind, power, _ = slade.load_target(path)
    original = json.loads((HERE / "slade.json").read_text())["groups"]["all"]
    output = {}
    for width in (30, 60, 180):
        # Alternate reshape order: index by trial, then window, then second.
        blocks = power.reshape(len(person), 3, 360 // width, width).mean(axis=3)
        loss = np.abs(blocks[:, 1:] - blocks[:, :1]).mean(axis=2)
        weights = trial_weights(person)
        raw = [round(float(x), 6) for x in weights @ loss]
        if width == 30 and raw != [original["default_mae_w"], original["activity_specific_mae_w"]]:
            raise ValueError("Paired stream order changed")
        selected, policies = route(person, kind, loss)
        results = {str(b): describe(person, loss, selected[b], policies[b]) for b in BUDGETS}
        output[str(width)] = dict(fixed_mae_w=raw, training_pct=results)
    return {
        "source": slade.REVISION,
        "people": len(np.unique(person)),
        "trials": len(person),
        "activities": list(slade.ACTIVITIES),
        "seconds": output,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    results = compute(args.input)
    target = HERE / "setup_choice.json"
    if args.check:
        if json.loads(target.read_text()) != results:
            raise ValueError("Replay changed")
    else:
        target.write_text(json.dumps(results, indent=2) + "\n")
    for sec, r in results["seconds"].items():
        print(sec, r["fixed_mae_w"])
        for budget, val in r["training_pct"].items():
            print(
                budget,
                val["mae_w"],
                val["better_people"],
                val["first_reversal_count"],
                val["fitted_rules"],
            )
