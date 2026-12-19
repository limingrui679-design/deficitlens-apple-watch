"""Replay the existing small-panel selector on complete Dublin treadmill test days."""

import argparse
import csv
import hashlib
import io
import json
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from statistics import mean

from deficitlens.evaluation.device_switch import Session, held_out_prediction
from transfer import replay

from . import pixel

DEVICE = "Pixel"
RULES = ("raw", "source_scale", "offset", "median")
BUDGETS = (5, 10, 20)
SOURCE_SHA = "e5fa5c9014cd59eed859a47b63cd9a856a617f5ae8060f47a60c5cdfcece9cd1"
FILE = Path(__file__).with_suffix(".json")


def lab_date(token):
    """Parse only the day-first formats documented in the authors' notebook."""
    for fmt in ("%d/%m/%y", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            day = datetime.strptime(token.strip(), fmt).date()
        except ValueError:
            continue
        if day.year == 2025:
            return day
    raise ValueError("Unexpected laboratory date")


def calendar(data):
    pairs = pixel.pairs(data)  # Pinned hash, distinct people, and valid paired measurements.
    days = defaultdict(list)
    check = []
    rows = csv.DictReader(io.StringIO(data.decode("utf-8-sig")))
    for i, row in enumerate(rows):
        day = lab_date(row["test_date"])
        c, w = (row[k].strip().lower() for k in ("cosmed_ee", "pixel_ee"))
        if {c, w} & {"-", "no", ""}:
            continue
        check.append((float(c), float(w)))
        days[day].append(Session(i, float(c), {DEVICE: float(w)}))
    if check != pairs:
        raise ValueError("Complete pairs disagree with the independent agreement audit")
    return dict(sorted(days.items()))


def source_factor():
    if hashlib.sha256(replay.SOURCE.read_bytes()).hexdigest() != SOURCE_SHA:
        raise ValueError("Unexpected WEEE source predictions")
    rows = replay.ratios()
    if len(rows) != 16 or sum(s[3] for s in rows) != 273:
        raise ValueError("WEEE support changed")
    return replay.factors(rows)[0]


def candidates(train, raw, factor):
    _, offset, median = held_out_prediction(train, raw, DEVICE, DEVICE)
    return raw, raw * factor, offset, median


def select(train, factor):
    """Match transfer.replay.small_panel, including deterministic first-minimum ties."""
    if len(train) < 2:
        raise ValueError("Need at least two previous sessions")
    losses = []
    for i, row in enumerate(train):
        estimates = candidates(train[:i] + train[i + 1 :], row.watches[DEVICE], factor)
        losses.append([abs(row.criterion - estimate) for estimate in estimates])
    risk = [sum(column) for column in zip(*losses, strict=True)]
    return min(range(len(RULES)), key=risk.__getitem__)


def run(days, budget, factor):
    """Retain whole dates and reveal their labels only after all predictions are fixed."""
    people = [r.person for block in days.values() for r in block]
    if budget < 2 or len(people) != len(set(people)) or any(not b for b in days.values()):
        raise ValueError("Need unique participants, nonempty dates and a valid budget")
    train, history, losses = [], {}, {}
    initial = None
    for day, block in sorted(days.items()):
        if len(train) >= budget:
            update = select(train, factor)
            if initial is None:
                initial = train.copy()
                choice = update
                cutoff = max(d for d in days if d < day)
            history[day] = RULES[update]
            predictions = []
            for row in block:
                raw = row.watches[DEVICE]
                frozen = candidates(initial, raw, factor)
                rolling = candidates(train, raw, factor)[update]
                predictions.append((*frozen, frozen[choice], rolling))
            losses[day] = [
                tuple(abs(x - r.criterion) for x in estimates)
                for estimates, r in zip(predictions, block, strict=True)
            ]
        train.extend(block)
    if not losses:
        raise ValueError("No later date to score")
    return {
        "choice": RULES[choice],
        "calibrated": len(initial),
        "cutoff": cutoff.isoformat(),
        "choices": history,
    }, losses


def summary(losses):
    rows = [row for block in losses.values() for row in block]
    means = [mean(column) for column in zip(*rows, strict=True)]
    return dict(zip((*RULES, "frozen", "rolling"), means, strict=True))


def contrasts(scores):
    return {
        "frozen_minus_raw": scores["frozen"] - scores["raw"],
        "rolling_minus_raw": scores["rolling"] - scores["raw"],
        "rolling_minus_frozen": scores["rolling"] - scores["frozen"],
    }


def bounds(records):
    return {k: [min(r[k] for r in records), max(r[k] for r in records)] for k in records[0]}


def analyze(days, budget, factor, common_start):
    state, losses = run(days, budget, factor)
    scores = summary(losses)
    fixed, rerun, choice_counts = [], [], Counter()
    for omitted in days:
        if omitted in losses:
            remaining = {d: v for d, v in losses.items() if d != omitted}
            fixed.append(contrasts(summary(remaining)))
        reduced = {d: v for d, v in days.items() if d != omitted}
        alt, panel = run(reduced, budget, factor)
        rerun.append(contrasts(summary(panel)))
        choice_counts[alt["choice"]] += 1
    day_scores = [summary({d: block}) for d, block in losses.items()]
    choices = state.pop("choices")
    return {
        "minimum_labels": budget,
        **state,
        "test_start": min(losses).isoformat(),
        "test_days": len(losses),
        "test_people": sum(map(len, losses.values())),
        "rolling_day_choices": dict(Counter(choices.values())),
        "mae": scores,
        "delta": contrasts(scores),
        "day_weighted": {k: mean(r[k] for r in day_scores) for k in ("raw", "frozen", "rolling")},
        "common_tail_mae": summary({d: v for d, v in losses.items() if d >= common_start}),
        "omit_scored_day_fixed_predictions": bounds(fixed),
        "omit_any_day_rerun": bounds(rerun),
        "omit_any_day_initial_choices": dict(choice_counts),
    }


def rounded(value):
    if isinstance(value, float):
        return round(value, 6)
    if isinstance(value, list):
        return [rounded(x) for x in value]
    if isinstance(value, dict):
        return {k: rounded(v) for k, v in value.items()}
    return value


def report(data):
    days = calendar(data)
    factor = source_factor()
    _, tail = run(days, max(BUDGETS), factor)
    common = min(tail)
    return rounded(
        {
            "doi": pixel.DOI,
            "pixel_sha256": pixel.SHA256,
            "source_sha256": SOURCE_SHA,
            "source_multiplier": factor,
            "pairs": sum(map(len, days.values())),
            "dates": len(days),
            "first_day": min(days).isoformat(),
            "last_day": max(days).isoformat(),
            "common_tail_start": common.isoformat(),
            "common_tail_people": sum(map(len, tail.values())),
            "results": [analyze(days, b, factor, common) for b in BUDGETS],
        }
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--input", type=Path, help="Optional local copy of the pinned CSV")
    args = parser.parse_args()
    if args.input:
        data = args.input.read_bytes()
    else:
        with urllib.request.urlopen(pixel.URL, timeout=25) as response:
            data = response.read()
    result = report(data)
    if args.check:
        if result != json.loads(FILE.read_text()):
            raise ValueError("Dublin chronological results changed")
    else:
        FILE.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    for row in result["results"]:
        print(row["minimum_labels"], row["choice"], row["mae"])


if __name__ == "__main__":
    main()
