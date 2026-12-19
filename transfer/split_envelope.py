"""Partial identification of 30-second model error when only minute energy is reported."""

import argparse
import json
import os
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

from transfer import minute as m

REPORT = Path(__file__).with_suffix(".json")
TOL = 1e-8


def tree_cuts(thresholds):
    """ExtraTrees compares float32(x) <= t. The real switch is at a rounding midpoint."""
    threshold = np.asarray(thresholds, dtype=np.float64)
    if not np.isfinite(threshold).all() or (threshold < 0).any():
        raise ValueError("Expected finite nonnegative energy thresholds")
    f = threshold.astype(np.float32)
    lower = np.where(f.astype(float) <= threshold, f, np.nextafter(f, np.float32(-np.inf)))
    upper = np.nextafter(lower, np.float32(np.inf))
    return (lower.astype(float) + upper.astype(float)) / 2


def geometry(model):
    """Recover the only varying slope and the union of all tree energy boundaries."""
    if model.model_names != ["ridge", "extra_trees", "histogram_gradient_boosting"]:
        raise ValueError("Unexpected stack specification")
    ridge, forest, boost = [model.models_[k] for k in model.model_names]
    for pipeline in (ridge, forest, boost):
        numeric = pipeline[0].named_transformers_["numeric"]
        steps = ["impute", "scale"] if pipeline is ridge else ["impute"]
        if (
            list(numeric.named_steps) != steps
            or pipeline[0].get_feature_names_out()[0] != "numeric__" + m.ENERGY
        ):
            raise ValueError("Energy must be unscaled at tree input and first in all transforms")
    scale = ridge[0].named_transformers_["numeric"]["scale"].scale_[0]
    slope = model.weights_[0] * ridge[-1].coef_[0] / scale
    et = np.unique(
        tree_cuts(
            [
                threshold
                for estimator in forest[-1].estimators_
                for threshold in estimator.tree_.threshold[estimator.tree_.feature == 0]
            ]
        )
    )
    hgb = np.unique(
        [
            node["num_threshold"]
            for trees in boost[-1]._predictors
            for tree in trees
            for node in tree.nodes
            if node["feature_idx"] == 0 and not node["is_leaf"]
        ]
    )
    if np.intersect1d(et, hgb).size:
        raise ValueError("Coincident split types may assign ties differently")
    return np.union1d(et, hgb), slope, len(et), len(hgb)


def partition(sums, cuts):
    """Closed limits of open cells. Fail if coincident cuts could create isolated outcomes."""
    sums, cuts = np.asarray(sums, float), np.asarray(cuts, float)
    if (
        sums.ndim != 1
        or cuts.ndim != 1
        or not sums.size
        or not np.isfinite(sums).all()
        or not np.isfinite(cuts).all()
        or (sums < 0).any()
        or (cuts <= 0).any()
    ):
        raise ValueError("Invalid energy axis")
    parts = []
    for i, s in enumerate(sums):
        if s == 0:
            parts.append(np.array([[i, 0.0, 0.0]]))
            continue
        guard = 256 * np.spacing(max(1.0, s))
        if np.any(np.abs(cuts - s) <= guard):
            raise ValueError("Energy endpoint coincides with a split")
        inside = cuts[cuts < s]
        edges = np.sort(np.r_[0.0, inside, s - inside, s])
        if np.min(np.diff(edges)) <= guard:
            raise ValueError("Unresolved or coincident energy switches")
        parts.append(np.column_stack((np.full(len(edges) - 1, i), edges[:-1], edges[1:])))
    index, lo, hi = np.vstack(parts).T
    return index.astype(int), lo, hi


def solve(sums, targets, cuts, slope, evaluate):
    """Every limiting extremum occurs at a boundary, a zero or a target crossing."""
    sums, y = np.asarray(sums, float), np.asarray(targets, float)
    if (
        y.shape != (sums.size, 2)
        or not np.isfinite(y).all()
        or (y < 0).any()
        or not np.isfinite(slope)
    ):
        raise ValueError("Invalid references or slope")
    index, lo, hi = partition(sums, cuts)
    mid = (lo + hi) / 2
    center = evaluate(index, mid, sums[index] - mid)
    if center.shape != (len(index), 2) or not np.isfinite(center).all():
        raise ValueError("Invalid unclipped predictions")
    angles = np.array([slope, -slope])
    knots = [lo, hi]
    if slope != 0:
        for level in [0.0, y[index]]:
            crossing = mid[:, None] + (level - center) / angles
            knots.extend(np.clip(crossing.T, lo, hi))
    points = np.column_stack(knots)
    values = center[:, None, :] + (points - mid[:, None])[:, :, None] * angles
    loss = np.abs(np.maximum(0, values) - y[index, None, :]).mean(axis=2)
    if not np.isfinite(loss).all():
        raise ValueError("Nonfinite envelope")
    # Re-evaluate interior witnesses with the actual model, away from tie boundaries.
    guard = 32 * np.spacing(np.maximum(1.0, sums[index]))
    guard = np.where(hi == lo, 0.0, guard)
    start = np.flatnonzero(np.r_[True, np.diff(index) != 0])
    outputs = []
    discrepancies = []
    for sign in (1, -1):
        idx = np.argmin(sign * loss, axis=1)
        rows = np.arange(len(index))
        best = loss[rows, idx]
        extremum = sign * np.minimum.reduceat(sign * best, start)
        selected = np.flatnonzero(best == extremum[index])
        chosen = selected[np.unique(index[selected], return_index=True)[1]]
        x = np.clip(points[rows, idx], lo + guard, hi - guard)[chosen]
        witness = evaluate(np.arange(len(sums)), x, sums - x)
        if (x < 0).any() or (x > sums).any() or not np.isfinite(witness).all():
            raise ValueError("Invalid allocation witness")
        check = np.abs(np.maximum(witness, 0.0) - y).mean(axis=1)
        discrepancies.append(float(np.max(np.abs(check - extremum))))
        outputs.append(extremum)
    if max(discrepancies) > TOL:
        raise ValueError("Extremum could not be reproduced by an interior witness")
    return outputs[0], outputs[1], len(index), max(discrepancies)


def oracle(model, frame):
    """Both halves use the same frozen parameters and their own observed features."""
    fixed = frame[m.FEATURES].reset_index(drop=True)

    def evaluate(index, left, right):
        rows = (2 * index[:, None] + np.array([0, 1])).ravel()
        stacked = fixed.iloc[rows].copy()
        stacked[m.ENERGY] = np.column_stack([left, right]).ravel()
        out = model.predict_components(stacked).to_numpy() @ model.weights_
        return out.reshape(-1, 2)

    return evaluate


def replay(path):
    if m.checksum(path, "md5") != m.DIGEST:
        raise ValueError("Unrecognised WEEE release")
    cfg = m.load_settings(m.ROOT / "configs/default.yml")
    seconds = m.complete_minutes(m.load_weee_seconds(path, cfg.data)[0])
    with ZipFile(path) as archive:
        _, apple_hr = m.load_apple_watch_metrics(archive)
        fitbit_hr, totals = m.streams(archive)
    aa, ff = [m.features(seconds, h, cfg.data, 30) for h in (apple_hr, fitbit_hr)]
    m.pair(aa, ff)
    train = m.split(aa)
    model = m.fit_model(aa[train], cfg)
    a, f = aa[~train].reset_index(drop=True), ff[~train].reset_index(drop=True)
    windows = a.iloc[::2].reset_index(drop=True)
    second = a.iloc[1::2].reset_index(drop=True)
    if (
        not windows.window_start.dt.second.eq(0).all()
        or not windows.window_end.eq(second.window_start).all()
        or not (second.window_end - windows.window_start).dt.total_seconds().eq(60).all()
        or not windows[m.ID].equals(second[m.ID])
        or not windows.activity.equals(second.activity)
        or not windows.mifflin_rmr_kcal_day.equals(second.mifflin_rmr_kcal_day)
    ):
        raise ValueError("Unmatched half-minute pairs")
    rate = m.switch_energy(windows.assign(window_end=second.window_end), totals)[
        m.ENERGY
    ].to_numpy()
    y = a[m.TARGET].to_numpy().reshape(-1, 2)
    observed = np.abs(model.predict(a[m.FEATURES]).reshape(-1, 2) - y).mean(axis=1)
    cuts, slope, nt, nb = geometry(model)
    groups = {}
    for key, frame in (("reported", f.assign(**{m.FRACTION: 1.0})), ("original_mask", f)):
        low, high, cells, witness_gap = solve(2 * rate, y, cuts, slope, oracle(model, frame))
        even = frame.assign(**{m.ENERGY: np.repeat(rate, 2)})
        equal = np.abs(model.predict(even[m.FEATURES]).reshape(-1, 2) - y).mean(axis=1)
        if np.any((low > equal + TOL) | (high < equal - TOL)):
            raise ValueError("Even allocation outside model limits")
        scores = pd.DataFrame(dict(apple=observed, lower=low, equal=equal, upper=high))
        block = m.paired(scores, windows, "apple")
        if block["mae"]["apple"] != json.loads(m.CHECK.read_bytes())["halves"]["mae"]["apple"]:
            raise ValueError("Apple comparator differs from minute study")
        block["witness_within_tolerance"] = bool(witness_gap <= TOL)
        groups[key] = block
    return {
        "source_md5": m.DIGEST,
        "train_halves": int(train.sum()),
        "test_halves": len(a),
        "zero_minutes": int((rate == 0).sum()),
        "regions_including_zero_minutes": cells,
        "extra_trees_cuts": nt,
        "boosting_cuts": nb,
        "witness_tolerance": TOL,
        "panels": groups,
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    check = cli.parse_args().check
    report = replay(Path(os.environ["DEFICITLENS_WEEE_ARCHIVE"]))
    if check:
        if report != json.loads(REPORT.read_bytes()):
            raise SystemExit("Envelope changed")
    else:
        REPORT.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print({name: p["mae"] for name, p in report["panels"].items()})
