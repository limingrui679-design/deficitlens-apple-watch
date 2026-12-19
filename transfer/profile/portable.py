"""Measure native fit drift and check a separate rational-slope refit on WEEE."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from fractions import Fraction
from pathlib import Path

import numpy as np
import pandas as pd

from deficitlens.data.weee import load_weee_seconds
from transfer.profile import replay as r

OUTPUT = Path(__file__).with_name("slope.json")


def slope(series):
    """Match the original finite-sample index. Round only the final OLS coefficient."""
    samples = [Fraction(float(x)) for x in series.dropna()]
    n = len(samples)
    if n < 2:
        return math.nan
    numerator = sum((2 * i + 1 - n) * x for i, x in enumerate(samples))
    return float(360 * numerator / (n * (n * n - 1)))


def exact_frame(base, seconds):
    ticks = seconds.sort_values("timestamp").copy()
    offset = ticks.timestamp - ticks.segment_start
    if offset.min() < pd.Timedelta(0) or ticks.timestamp.duplicated().any():
        raise ValueError("Unexpected sample clock")
    ticks["window_start"] = ticks.segment_start + offset.dt.floor("30s")
    computed = ticks.groupby(r.KEYS, sort=False).apple_hr_bpm.apply(slope)
    keys = pd.MultiIndex.from_frame(base[r.KEYS])
    if not keys.is_unique or not keys.isin(computed.index).all():
        raise ValueError("Sample keys cannot be paired")
    out = base.copy()
    out["apple_hr_slope"] = computed.reindex(keys).to_numpy()
    np.testing.assert_allclose(
        base.apple_hr_slope, out.apple_hr_slope, rtol=0, atol=1e-10, equal_nan=True
    )
    return out


def distance(scores, reference):
    if len(scores) != len(reference):
        raise ValueError("Different sample sizes")
    diff = np.abs(np.asarray(scores) - np.asarray(reference))
    if diff.ndim != 1 or not len(diff) or not np.isfinite(diff).all():
        raise ValueError("Expected paired finite outputs")
    return {"over_1e_5": int((diff > 1e-5).sum()), "max_abs": round(float(diff.max()), 6)}


def same_summary(actual, reference, location="root"):
    """Counts and digests are exact. Allow one final unit for rounded, continuous metrics."""
    if type(actual) is not type(reference):
        raise ValueError(f"{location}: changed metric type")
    if isinstance(actual, dict):
        if actual.keys() != reference.keys():
            raise ValueError(f"{location}: changed keys")
        for key in actual:
            same_summary(actual[key], reference[key], f"{location}.{key}")
    elif isinstance(actual, list):
        for i, (x, y) in enumerate(zip(actual, reference, strict=True)):
            same_summary(x, y, f"{location}[{i}]")
    elif isinstance(actual, float):
        if not math.isfinite(actual) or abs(round(actual * 1e6) - round(reference * 1e6)) > 1:
            raise ValueError(f"{location}: {actual} vs {reference}")
    elif actual != reference:
        raise ValueError(f"{location}: {actual} vs {reference}")


def run(path):
    cfg = r.load_settings(r.ROOT / "configs/default.yml")
    original, close, independent, clock = r.panels(path, cfg)
    native = r.predict(original, cfg, chronological=False)
    old = pd.read_csv(
        r.ROOT / "artifacts/verified/tables/loso_predictions.csv", parse_dates=["window_start"]
    )
    paired = original[r.KEYS].merge(old, on=r.KEYS, how="left", sort=False, validate="1:1")
    if len(old) != len(original) or len(old) != 811 or not original.index.equals(native.index):
        raise ValueError("Unexpected native benchmark coverage")
    for left, right in ((original[r.Y], paired.y_true), (native.raw, paired.apple_raw)):
        np.testing.assert_allclose(left, right, rtol=0, atol=1e-5, equal_nan=False)
    # Always report the original discrepancy. Only the original --check attests archived predictions.
    print("Native LOSO vs original", distance(native[r.BASE], paired.ensemble), flush=True)
    print("Native LOSO person MAE", r.compare(native, original)["person_mae"], flush=True)
    expected = json.loads(r.DEST.read_text())
    earlier, _ = next(r.schedule(close, False))
    late = close.loc[~earlier]
    forecast = r.predict(close, cfg, chronological=True, independent=independent)
    future = r.compare(forecast, late)
    if clock != expected["timing"]:
        raise ValueError("Watch alignment changed")
    same_summary(future, expected["forward_close"], "forward")
    seconds, _ = load_weee_seconds(path, cfg.data)
    frame = exact_frame(original, seconds)
    values = frame.apple_hr_slope.to_numpy(dtype="<f8")
    print("Slope digest", hashlib.sha256(values.tobytes()).hexdigest(), flush=True)
    scores = r.predict(frame, cfg, chronological=False)
    return {
        "weee_md5": r.DIGEST,
        "slopes_sha256_le_f64": hashlib.sha256(values.tobytes()).hexdigest(),
        "available": int(np.isfinite(values).sum()),
        "zero": int((values == 0).sum()),
        "against_original": distance(scores[r.BASE], paired.ensemble),
        "retrospective_loso": r.compare(scores, frame),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = run(args.input)
    print("Exact slope vs original", result["against_original"])
    print("Exact slope person MAE", result["retrospective_loso"]["person_mae"])
    if args.check:
        same_summary(result, json.loads(OUTPUT.read_text()), "slope")
    else:
        OUTPUT.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
