"""Decompose paired rankings by protocol, keeping the published rider scores fixed."""

from __future__ import annotations

import argparse
import json
from fractions import Fraction
from pathlib import Path

import numpy as np
from openpyxl import load_workbook

from transfer.bath import CARD, HERE, SOURCE, WATCHES, checksum, panels
from transfer.rank_bridge import METHODS, predict

SEED = 750100
REPS = 4000
GROUPS = ("within", "between", "group_1", "group_2", "all")
COLUMNS = ("watch", "mass", "reference")
KEEP = [METHODS.index(m) for m in COLUMNS]


def contributions(pred, target, strata):
    """Twice the concordant count and eligible denominator, including batch dimensions."""
    n = target.shape[-1]
    if pred.shape[:-2] != target.shape or strata.shape != target.shape:
        raise ValueError("Prediction, criterion and group rows must align")
    if not np.isfinite(pred).all() or not np.isfinite(target).all():
        raise ValueError("Missing or invalid values")
    i, j = np.triu_indices(n, 1)
    truth = np.sign(target[..., i] - target[..., j])
    a, b = strata[..., i], strata[..., j]
    signed = np.sign((pred[..., i, :, :] - pred[..., j, :, :]).round(12))
    twice = 1 + signed * truth[..., None, None]
    # Copies of a participant in a draw tie on the outcome, so they are never scored together.
    masks = np.stack(
        [a == b, a != b, (a == 0) & (b == 0), (a == 1) & (b == 1), np.ones_like(a, dtype=bool)],
        axis=-2,
    )
    active = masks & (truth[..., None, :] != 0)
    denom = active.sum(axis=-1)
    if (denom == 0).any():
        raise ValueError("No comparable pairs in a stratum")
    numer = np.einsum("...gp,...pdm->...gdm", active.astype(float), twice)
    return numer, denom


def crossing(within, between):
    """When does the model-minus-weight sign change as the pair mix varies?"""
    if within == between:
        return "all" if within == 0 else None
    p = within / (within - between)
    return str(p) if 0 <= p <= 1 else None


def gaps(pred, target, strata):
    twice, denom = contributions(pred, target, strata)
    return 50 * (twice[..., 2] - twice[..., 1]) / denom[..., None]


def aligned_draws(groups):
    rng = np.random.default_rng(SEED)
    blocks = [np.flatnonzero(groups == k) for k in (0, 1)]
    if not all(len(ids) >= 2 for ids in blocks):
        raise ValueError("Two nonempty groups required")
    return np.hstack([rng.choice(ids, (REPS, len(ids))) for ids in blocks])


def score(x, y, g, model, draws):
    def run(indices):
        # Rerank in the entire resampled cohort, never inside a pair stratum.
        return gaps(predict(x[indices], model)[..., KEEP], y[indices], g[indices])

    scores = predict(x, model)[..., KEEP]
    numerator, denom = contributions(scores, y, g)
    boot = np.concatenate([run(batch) for batch in np.array_split(draws, 40)])
    jack = run(np.stack([np.delete(np.arange(len(y)), i) for i in range(len(y))]))
    out = {}
    for b, device in enumerate(WATCHES):
        records = {}
        diff = []
        for z, label in enumerate(GROUPS):
            counts = dict(zip(COLUMNS, numerator[z, b].astype(int).tolist(), strict=True))
            gap = Fraction(counts["reference"] - counts["mass"], 2 * int(denom[z]))
            diff.append(gap)
            records[label] = dict(
                pairs=int(denom[z]),
                twice_correct=counts,
                agreement_pct={k: round(50 * v / int(denom[z]), 6) for k, v in counts.items()},
                model_minus_mass_pp=round(100 * float(gap), 6),
                participant_95_pp=np.quantile(boot[:, z, b], [0.025, 0.975]).round(6).tolist(),
                omission_pp=[round(float(f(jack[:, z, b])), 6) for f in (np.min, np.max)],
            )
        out[device] = dict(groups=records, tie_share=crossing(diff[0], diff[1]))
    return out


def replay(path):
    if checksum(path) != SOURCE or checksum(HERE / "rank_fits.json") != CARD:
        raise ValueError("Expected the frozen Bath workbook and original WEEE coefficients")
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        _, header, *rows = book.active.values
    finally:
        book.close()
    if header[2] != "Sex":
        raise ValueError("Unexpected protocol column")
    rows = [r for r in rows if r[0] is not None]
    group = np.array([{"F": 0, "M": 1}[r[2]] for r in rows])
    if np.bincount(group).tolist() != [15, 15]:
        raise ValueError("Expected two groups of 15")
    draws = aligned_draws(group)
    original = json.loads((HERE / "bath.json").read_text())["activities"]
    model = json.loads((HERE / "rank_fits.json").read_text())["full"]
    results = {}
    for name, x, y in panels(path):
        if name not in ("Cycling", "Jogging"):
            continue
        # These activities include every person. Ensure body and device inputs are aligned.
        start = 64 if name == "Cycling" else 71
        expected = np.array(
            [[row[k] for k in (4, 3, 1, start + 3, start + 2, start)] for row in rows]
        )
        np.testing.assert_array_equal(expected, np.column_stack([x, y]))
        results[name] = score(x, y, group, model, draws)
        for brand, detail in results[name].items():
            all_rows = detail["groups"]["all"]
            if any(
                abs(v - original[name][brand]["agreement_pct"][m]) > 0.000051
                for m, v in all_rows["agreement_pct"].items()
            ):
                raise ValueError("Recombined pair counts disagree with the prior report")
    if set(results) != {"Cycling", "Jogging"}:
        raise ValueError("Both paired exercises are required")
    return dict(
        source_sha256=SOURCE,
        coefficient_sha256=CARD,
        protocol="https://doi.org/10.1371/journal.pone.0171720",
        workbook="https://doi.org/10.15125/BATH-00248",
        resamples=REPS,
        seed=SEED,
        activities=results,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("workbook", type=Path)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    record = replay(args.workbook)
    file = HERE / "protocol.json"
    if args.check:
        if json.loads(file.read_bytes()) != record:
            raise SystemExit("Pair results changed")
    else:
        file.write_text(json.dumps(record, indent=2) + "\n")
    print(
        "Matched 30 participants on both tasks. Cycling crossover:",
        record["activities"]["Cycling"]["Apple"]["tie_share"],
    )
