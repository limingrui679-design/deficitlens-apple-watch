"""Paired, participant-held-out tests of incremental information during cycling.

The only accepted data file is the CC BY 4.0 EE data.sav deposited by Shenglong
Le (2025). Only aggregate results leave this process. See README.md for scope.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import subprocess
from pathlib import Path
from urllib.request import urlopen

import numpy as np

HERE = Path(__file__).resolve().parent
SOURCE = "https://scidata.sjtu.edu.cn/api/records/620cp-8sj36/files/EE%20data.sav/content"
SHA256 = "6e4ac5bfb8e89f80bbcea9cdff2a03d93d5521a5863cfe93e8a71f6be2af13c3"
LOADS = (30, 40, 50, 60)
DEVICES = {"K": "KPB4L", "H": "HWB8", "R": "HNB7", "X": "XMB8"}
# Liu et al. Table 2 and its cell-specific footnote. Each row follows LOADS.
TABLE = {
    "K": ([19, 20, 20, 20], [49.5, 51.1, 54.8, 57.4], [35.9, 29.2, 30.8, 23.9]),
    "H": ([20, 19, 20, 19], [18.6, 15.4, 13.3, 12.5], [16.1, 13.2, 12.0, 10.6]),
    "R": ([19, 19, 20, 20], [23.0, 16.2, 15.1, 15.0], [19.3, 15.2, 13.2, 11.2]),
    "X": ([19, 20, 20, 19], [30.5, 34.4, 41.6, 40.1], [28.5, 24.6, 21.9, 21.1]),
}
SEED, DRAWS = 331399, 4096


def read_sav(raw: bytes) -> np.ndarray:
    """Decode just this pinned SPSS file's numeric dictionary and bytecode.

    No general SPSS parsing, user-defined missing values or unknown layouts.
    The source hash comes first. The independent audit uses R haven.
    """
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise ValueError("Unexpected data digest. Recheck the source before use.")
    if raw[:4] != b"$FL2" or struct.unpack_from("<5id", raw, 64) != (2, 21, 1, 0, 20, 100.0):
        raise ValueError("Unexpected SAV header")
    fields = [("ID", "")] + [
        (f"EE_{load}{suffix}", f"{device} {load}W" if suffix else "")
        for suffix, device in [("", ""), *DEVICES.items()]
        for load in LOADS
    ]
    start = 176
    for key, expected in fields:
        tag, kind, labelled, missing, _, _, name = struct.unpack_from("<6i8s", raw, start)
        start += 32
        label = ""
        if labelled:
            size = struct.unpack_from("<i", raw, start)[0]
            label = raw[start + 4 : start + 4 + size].decode("ascii").strip()
            start += 4 + (size + 3) // 4 * 4
        if (tag, kind, missing, name.decode("ascii").strip(), label) != (2, 0, 0, key, expected):
            raise ValueError("Source variable name or label mismatch")
    pos = raw.index(struct.pack("<ii", 999, 0), start) + 8
    values = []
    while pos < len(raw):
        codes = raw[pos : pos + 8]
        pos += 8
        for code in codes:
            if 1 <= code <= 251:
                values.append(code - 100)
            elif code == 253:
                values.append(struct.unpack_from("<d", raw, pos)[0])
                pos += 8
            elif code == 255:
                values.append(np.nan)
            elif code not in (0, 252):
                raise ValueError("Unexpected compression code")
    rows = np.asarray(values, dtype=float).reshape(20, 21)
    if len(np.unique(rows[:, 0])) != 20 or not np.isfinite(rows[:, 0]).all():
        raise ValueError("Invalid rider keys")
    data = rows[:, 1:].reshape(20, 5, 4).transpose(0, 2, 1)
    if not np.isfinite(data[:, :, 0]).all() or np.nanmin(data) <= 0:
        raise ValueError("Expected positive stage kcal and complete references")
    return data


def number(value):
    return round(float(value), 6)


def audit(data):
    result = {}
    for i, key in enumerate(DEVICES, 1):
        err = np.abs(data[:, :, i] / data[:, :, 0] - 1) * 100
        n, means, sd = TABLE[key]
        rows = []
        for j, load in enumerate(LOADS):
            vals = err[:, j][np.isfinite(err[:, j])]
            mean = vals.mean()
            std = vals.std(ddof=1)
            rows.append(
                {
                    "watts": load,
                    "sav_n": len(vals),
                    "table_n": n[j],
                    "sav_mape": number(mean),
                    "table_mape": means[j],
                    "sav_sd": number(std),
                    "table_sd": sd[j],
                    "matches": bool(
                        len(vals) == n[j]
                        and round(float(mean), 1) == means[j]
                        and round(float(std), 1) == sd[j]
                    ),
                }
            )
        result[DEVICES[key]] = rows
    return result


def panel(data, keys, change):
    use = [0, *[list(DEVICES).index(k) + 1 for k in keys]]
    pair = data[:, :, use]
    if change:
        # Difference before masking. Never bridge a missing intermediate stage.
        pair = np.diff(pair, axis=1)
    mask = np.isfinite(pair).all(axis=2)
    pair = np.where(mask[:, :, None], pair, np.nan)
    return pair[mask.any(axis=1)]


def fit_predict(table, held, multiplicity):
    """Refit all rules for the indicated test rider in each resampled data set.

    table[rider, stage, channel] has the criterion first. All channels in a
    stage have the same mask. Each row of multiplicity holds bootstrap counts.
    """
    weights = multiplicity.copy()
    weights[:, held] = 0  # remove every copy of this person in every refit
    present = np.isfinite(table[:, :, 0])
    if not np.all(weights @ present > 0):
        raise ValueError("No training observation for at least one stage")
    # The median of the repeated training sample, including midpoints for even n.
    order = np.argsort(table, axis=0, kind="stable")
    values = np.take_along_axis(table, order, axis=0)
    running = np.cumsum(weights[:, order], axis=1)
    n = (weights @ present)[:, None, :, None]
    middle = []
    for offset in (0, 1):
        idx = np.argmax(2 * running >= n + offset, axis=1)
        middle.append(np.take_along_axis(values[None], idx[:, None], axis=1)[:, 0])
    med = (middle[0] + middle[1]) / 2
    centered = np.nan_to_num(table[None] - med[:, None], nan=0.0)
    x = centered[:, :, :, 1:]
    y = centered[:, :, :, 0:1]
    # One training-only slope per device. Weighted median solves the L1 fit.
    # Integer kcal, half-integer medians and 1-4 rows per rider permit exact
    # integer-valued weights after multiplying by 24, including at ties.
    ratio = np.divide(y, x, out=np.zeros_like(x), where=x != 0)
    mass = np.abs(x) * (weights * (24 / present.sum(axis=1)))[:, :, None, None]
    shape = (len(weights), -1, x.shape[-1])
    ratio = ratio.reshape(shape)
    order = np.argsort(ratio, axis=1, kind="stable")
    cumulative = np.cumsum(np.take_along_axis(mass.reshape(shape), order, axis=1), axis=1)
    total = cumulative[:, -1:]
    pos = np.argmax(2 * cumulative >= total, axis=1)[:, None]
    chosen = np.take_along_axis(order, pos, axis=1)
    beta = np.take_along_axis(ratio, chosen, axis=1)
    beta = np.where(total > 0, np.clip(beta, 0, 1), 0.0)
    base = med[:, :, :1]
    adjusted = base + beta * (table[held, :, 1:] - med[:, :, 1:])
    return base, adjusted


def score(table, counts):
    """Per-person MAEs, indexed by replicate, rider, device and estimator."""
    out = np.zeros((len(counts), len(table), table.shape[2] - 1, 4))
    for held in range(len(table)):
        use = counts[:, held] > 0
        if not np.any(use):
            continue
        base, adjusted = fit_predict(table, held, counts[use])
        ref = table[held, :, :1]
        for j, est in enumerate((base, table[held, :, 1:], adjusted, 0.0)):
            out[use, held, :, j] = np.nanmean(np.abs(est - ref), axis=-2)
    return out


def reduce_scores(table, counts):
    errors = score(table, counts)
    return (errors * counts[:, :, None, None]).sum(axis=1) / counts.sum(axis=1)[:, None, None]


def summarize(table, keys, change, draws):
    n = len(table)
    x = score(table, np.ones((1, n), int))[0]
    mask = np.isfinite(table[:, :, 0])
    omit = reduce_scores(table, 1 - np.eye(n, dtype=int))
    base = x[:, :, 0].mean(axis=0)[0]
    result = {
        "riders": n,
        "pairs": int(mask.sum()),
        "by_load_or_step": mask.sum(axis=0).tolist(),
        "load_only_mae": number(base),
        "devices": {},
    }
    if change:
        result["no_change_mae"] = number(x[:, :, 3].mean(axis=0)[0])
    if draws:
        rng = np.random.Generator(np.random.PCG64(SEED))
        counts = rng.multinomial(n, np.full(n, 1 / n), size=draws)
        boot = np.concatenate(
            [reduce_scores(table, counts[i : i + 128]) for i in range(0, draws, 128)]
        )
    for idx, key in enumerate(keys):
        metrics = {}
        for k, rule in ((1, "raw"), (2, "load_plus_reading")):
            delta = x[:, idx, k] - x[:, idx, 0]
            deletion = omit[:, idx, k] - omit[:, idx, 0]
            row = {
                "mae": number(x[:, idx, k].mean()),
                "minus_load": number(delta.mean()),
                "riders_better_equal_worse": [
                    int(f(delta).sum())
                    for f in (
                        lambda a: a < -1e-10,
                        lambda a: np.abs(a) <= 1e-10,
                        lambda a: a > 1e-10,
                    )
                ],
                "drop_one_range": [number(deletion.min()), number(deletion.max())],
            }
            if draws:
                row["refit_resample_95"] = [
                    number(v)
                    for v in np.quantile(boot[:, idx, k] - boot[:, idx, 0], [0.025, 0.975])
                ]
            metrics[rule] = row
        result["devices"][DEVICES[key]] = metrics
    return result


def evaluate(data, draws=DRAWS):
    checks = audit(data)
    reproduced = "".join(k for k, d in DEVICES.items() if all(r["matches"] for r in checks[d]))
    if reproduced != "KX":
        raise ValueError("Recheck source agreement with Table 2")
    result = {
        "source": {
            "url": SOURCE,
            "sha256": SHA256,
            "record": "620cp-8sj36",
            "paper": "10.1371/journal.pone.0331399",
            "creator": "Shenglong Le (2025)",
            "license": "CC BY 4.0",
        },
        "unit": "kcal per recorded stage or difference between adjacent stage totals",
        "draws": draws,
        "seed": SEED,
        "watts": list(LOADS),
        "table_2": checks,
        "panels": {},
    }
    groups = {"all_four": "KHRX", "table_matched": reproduced, **{v: k for k, v in DEVICES.items()}}
    for label, keys in groups.items():
        result["panels"][label] = {
            name: summarize(panel(data, keys, diff), keys, diff, draws if len(keys) > 1 else 0)
            for name, diff in (("stage", False), ("change", True))
        }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input", type=Path, help="Path to the pinned EE data.sav instead of HTTPS"
    )
    parser.add_argument("--check", action="store_true")
    parser.add_argument(
        "--independent-r",
        action="store_true",
        help="Also verify point estimates using R, haven and jsonlite",
    )
    args = parser.parse_args()
    if args.independent_r and not args.check:
        parser.error("--independent-r requires --check")
    if args.input:
        raw = args.input.read_bytes()
    else:
        with urlopen(SOURCE, timeout=30) as response:
            raw = response.read(3127)
    summary = evaluate(read_sav(raw))
    if args.check:
        if json.loads((HERE / "results.json").read_text()) != summary:
            raise SystemExit("Aggregate replay differs")
        print(
            "Checked 16 source cells, 6 panels and participant refits. Eight cells match Table 2.",
            flush=True,
        )
        if args.independent_r:
            subprocess.run(
                ["Rscript", "--vanilla", str(HERE / "check.R"), str(HERE / "results.json")],
                input=raw,
                check=True,
            )
    else:
        print(json.dumps(summary, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
