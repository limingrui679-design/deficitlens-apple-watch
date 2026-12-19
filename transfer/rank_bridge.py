"""Transport an ordering between two cycling studies, without equating energy scales."""

from __future__ import annotations

import argparse
import json
import os
import warnings
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd
from scipy.stats import rankdata

from deficitlens.data.registry import checksum
from deficitlens.data.weee import load_demographics
from deficitlens.evaluation.device_switch import DEVICES, SOURCE_HASH, session_panel
from transfer.replay import ROOT, SOURCE

HERE = ROOT / "transfer"
INPUT = "e5fa5c9014cd59eed859a47b63cd9a856a617f5ae8060f47a60c5cdfcece9cd1"
WEEE = "23e411c566f1c734e74e23fa76bd1ab0"
METHODS = ("watch", "mass", "no_watch", "reference", "distilled")
PENALTY = 0.02
REPS = 2000


def midranks(a):
    """Each column is transformed within its own cohort. Average tied ranks."""
    n = a.shape[-2]
    if n < 2 or not np.isfinite(a).all():
        raise ValueError("Expected finite cohort data")
    return (rankdata(a, method="average", axis=-2) - (n + 1) / 2) / n


def source_table(archive):
    if checksum(archive, "md5") != WEEE or checksum(SOURCE) != INPUT:
        raise ValueError("Source inputs changed")
    with ZipFile(archive) as z:
        people = load_demographics(z).set_index("participant_id")
    table = pd.read_csv(SOURCE, parse_dates=["window_start"])
    table = table.sort_values(["participant_id", "window_start"])
    after = table.shift(-1)
    same = table["participant_id"].eq(after["participant_id"]) & table["activity"].eq(
        after["activity"]
    )
    full = after["window_start"] - table["window_start"] == pd.Timedelta(seconds=30)
    windows = table.loc[same & full & table["activity_family"].eq("cycling")]
    labels = ["apple_raw", "y_true", "ensemble"]
    phases = windows.groupby(["participant_id", "activity"])[labels].mean()
    if (len(windows), len(phases)) != (273, 32) or not (phases.groupby(level=0).size() == 2).all():
        raise ValueError("Incomplete cycling panel")
    source = phases.groupby(level=0).mean().join(people[["weight_kg", "height_cm", "age_years"]])
    return source[["weight_kg", "height_cm", "age_years", *labels]].to_numpy(float)


def fit(source, penalty=PENALTY):
    u = midranks(source)

    def ridge(k, y):
        x = u[:, :k]
        w = np.linalg.solve(x.T @ x + len(x) * penalty * np.eye(k), x.T @ u[:, y])
        return np.pad(w, (0, 4 - k)).round(10).tolist()

    return {"no_watch": ridge(3, 4), "reference": ridge(4, 4), "distilled": ridge(4, 5)}


def model_card(archive):
    src = source_table(archive)
    return {
        "training_people": len(src),
        "archive_md5": WEEE,
        "windows_sha256": INPUT,
        "features": ["weight", "height", "age", "watch"],
        "penalty": PENALTY,
        "full": fit(src),
        "source_jackknife": [fit(np.delete(src, i, axis=0)) for i in range(len(src))],
        "sensitivity": {str(p): fit(src, p) for p in [0.005, 0.08]},
    }


def target_table(path):
    sessions, counts = session_panel(path)
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Sparkline Group extension is not supported.*")
        context = pd.read_excel(path, usecols=["Participant", "Weight", "Height", "Age"]).set_index(
            "Participant"
        )
    common = sorted(
        [r for r in sessions if all(d in r.watches for d in DEVICES)], key=lambda s: s.person
    )
    if len(common) != counts["with_all_four"] or len(common) != 41:
        raise ValueError("Common device cohort changed")
    x0 = context.loc[[s.person for s in common], ["Weight", "Height", "Age"]].to_numpy(float)
    x = np.column_stack([x0, *[[s.watches[d] for s in common] for d in DEVICES]])
    y = np.array([s.criterion for s in common])
    if not np.isfinite(x).all() or (x < 0).any():
        raise ValueError("Invalid shared features")
    return x, y


def predict(x, model):
    """No outcome argument. One column for each of four watch brands."""
    z = midranks(x)
    w = z[..., 3:]
    values = [w, np.broadcast_to(z[..., :1], w.shape)]
    for name in METHODS[2:]:
        b = np.asarray(model[name])
        values.append((z[..., :3] @ b[:3])[..., None] + w * b[3])
    return np.stack(values, axis=-1)


def concordance(pred, y):
    """Exclude reference ties. Give tied predictions half a match."""
    i, j = np.triu_indices(y.shape[-1], 1)
    gap = np.sign(y[..., i] - y[..., j])
    n = (gap != 0).sum(axis=-1)
    if (n == 0).any():
        raise ValueError("No ordered reference pairs")
    sign = np.sign((pred[..., i, :, :] - pred[..., j, :, :]).round(12))
    return 50 * (1 + (sign * gap[..., None, None]).sum(axis=-3) / n[..., None, None]), n


def summarise(x, y, card):
    full = card["full"]
    point, pairs = concordance(predict(x, full), y)
    # Drop one person from each lab, rebuilding the target midranks each time.
    keep = np.array([np.delete(np.arange(len(y)), i) for i in range(len(y))])
    joint = np.concatenate(
        [concordance(predict(x[keep], model), y[keep])[0] for model in card["source_jackknife"]]
    )
    # The same draw indexes all four watches and every competing baseline.
    rng = np.random.default_rng(91271)
    draws = rng.integers(0, len(y), size=(REPS, len(y)))
    boot = np.concatenate(
        [concordance(predict(x[t], full), y[t])[0] for t in np.array_split(draws, 40)]
    )

    def span(v):
        return [round(float(q), 4) for q in np.quantile(v, [0.025, 0.975])]

    def compare(b, k):
        paired = boot[:, b, k] - boot[:, b, 0]
        delta = joint[:, b, k] - joint[:, b, 0]
        return {
            "concordance": round(float(point[b, k]), 4),
            "vs_watch_pp": round(float(point[b, k] - point[b, 0]), 4),
            "target_bootstrap_95": span(paired),
            "vs_mass_pp": round(float(point[b, k] - point[b, 1]), 4),
            "mass_bootstrap_95": span(boot[:, b, k] - boot[:, b, 1]),
            "one_from_each_lab": [round(float(op(delta)), 4) for op in (min, max)],
        }

    return {
        "workbook_sha256": SOURCE_HASH,
        "test_people": len(y),
        "pairs": int(pairs),
        "excluded_reference_ties": len(y) * (len(y) - 1) // 2 - int(pairs),
        "paired_resamples": len(boot),
        "double_deletions": len(joint),
        "methods": {
            d: {m: compare(b, k) for k, m in enumerate(METHODS)} for b, d in enumerate(DEVICES)
        },
        "penalty_checks": {
            p: concordance(predict(x, model), y)[0][:, 2:].round(4).tolist()
            for p, model in card["sensitivity"].items()
        },
    }


def check_or_write(file, data, check):
    raw = (json.dumps(data, indent=2, allow_nan=False) + "\n").encode()
    if check:
        if raw != file.read_bytes():
            raise ValueError(f"Reproduction mismatch in {file.name}")
    else:
        file.write_bytes(raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument(
        "--refit",
        action="store_true",
        help="Read the full WEEE release and refit all source models",
    )
    args = parser.parse_args()
    path = HERE / "rank_fits.json"
    if args.refit:
        card = model_card(Path(os.environ["DEFICITLENS_WEEE_ARCHIVE"]))
        check_or_write(path, card, args.check)
    else:
        card = json.loads(path.read_bytes())
    x, y = target_table(Path(os.environ["DEFICITLENS_PAIRED_WORKBOOK"]))
    results = summarise(x, y, card)
    check_or_write(HERE / "rank_results.json", results, args.check)
    check_or_write(ROOT / "showcase/rank-results.json", results, args.check)
    for device, values in results["methods"].items():
        print(device, [v["concordance"] for v in values.values()], values["distilled"])


if __name__ == "__main__":
    main()
