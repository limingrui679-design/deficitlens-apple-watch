"""Offline audit of held-out subject ordering using exact rational arithmetic."""

import csv
import io
import json
import os
import warnings
from collections import defaultdict
from datetime import datetime, timedelta
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations
from pathlib import Path
from statistics import mean
from zipfile import ZipFile

from openpyxl import load_workbook

HERE = Path(__file__).resolve().parent

if not __debug__:
    raise SystemExit("Run without -O to retain every cross-check")
ZIP = Path(os.environ["DEFICITLENS_WEEE_ARCHIVE"])
PAEE = Path(os.environ["DEFICITLENS_PAIRED_WORKBOOK"])
PRED = HERE.parent / "artifacts/verified/tables/loso_predictions.csv"
published = json.loads((HERE / "rank_results.json").read_bytes())
weights = json.loads((HERE / "rank_fits.json").read_bytes())
assert (
    sha256(PRED.read_bytes()).hexdigest()
    == "e5fa5c9014cd59eed859a47b63cd9a856a617f5ae8060f47a60c5cdfcece9cd1"
)
assert (
    sha256(PAEE.read_bytes()).hexdigest()
    == "7a9efa3df497f49d2fbace434f0e2a4987b61208933465de03560f255970a717"
)
features = ["Weight", "Height", "Age"]
with ZipFile(ZIP) as z:
    data = csv.DictReader(io.StringIO(z.read("dataset/Demographics.csv").decode("utf-8-sig")))
    dem = {r["Participant"]: [F(r[k]) for k in features] for r in data}
# Keyed join against next time point restricts scores to continuous 30s cycles.
points = {}
with PRED.open() as f:
    for r in csv.DictReader(f):
        if r["activity_family"] == "cycling":
            key = (
                r["participant_id"],
                r["activity"],
                datetime.fromisoformat(r["window_start"]),
            )
            assert key not in points
            points[key] = [F(r[k]) for k in ["apple_raw", "y_true", "ensemble"]]
bins = defaultdict(list)
for (p, a, t), vals in points.items():
    if (p, a, t + timedelta(seconds=30)) in points:
        bins[p, a].append(vals)
train = []
nrows = [0, 0]
for p in sorted(dem):
    low, high = bins[p, "cycle_low"], bins[p, "cycle_high"]
    if low and high:
        nrows[0] += len(low)
        nrows[1] += len(high)
        train.append(
            dem[p]
            + [
                (mean(x) + mean(y)) / 2
                for x, y in zip(zip(*low, strict=True), zip(*high, strict=True), strict=True)
            ]
        )
assert len(train) == 16 and sum(nrows) == 273
print("source people, intervals (low,high)", len(train), nrows)


# Center midranks via observed wins minus losses, with tied comparisons worth zero.
def ranks(col):
    return [F(sum((v > w) - (v < w) for w in col), 2 * len(col)) for v in col]


def dot(a, b):
    return sum(x * y for x, y in zip(a, b, strict=True))


def solve(x, y):
    # Exact Gaussian elimination on the augmented penalized normal equations.
    a = [
        [dot(xi, xj) + int(i == j) * F(len(y), 50) for j, xj in enumerate(x)] + [dot(xi, y)]
        for i, xi in enumerate(x)
    ]
    for k in range(len(x)):
        assert a[k][k] > 0
        a[k] = [v / a[k][k] for v in a[k]]
        for i in range(len(x)):
            if i != k:
                a[i] = [b - a[i][k] * c for b, c in zip(a[i], a[k], strict=True)]
    return [row[-1] for row in a]


td = [ranks(c) for c in zip(*train, strict=True)]
models = [solve(td[:3], td[4]), solve(td[:4], td[4]), solve(td[:4], td[5])]
print("weights", [[round(float(v), 9) for v in m] for m in models])
for name, m in zip(["no_watch", "reference", "distilled"], models, strict=True):
    assert weights["full"][name][: len(m)] == [round(float(x), 10) for x in m]
brands = ["Apple", "Garmin", "Samsung", "Fitbit"]
with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message="Sparkline Group extension.*")
    book = load_workbook(PAEE, read_only=True, data_only=True)
    lines = book.worksheets[0].values
    header = [str(c).strip() for c in next(lines)]
    raw = [dict(zip(header, line, strict=True)) for line in lines]
    book.close()
assert len({r["Participant"] for r in raw}) == len(raw)
group = [
    r
    for r in raw
    if r["Participant"] != 58
    and r["K5 (Cal)"] is not None
    and all(r[b + " (Cal)"] is not None for b in brands)
]
assert len(group) == 41 and all(r[k] is not None for r in group for k in features)
ordered = sorted(group, key=lambda r: r["K5 (Cal)"])
pairs = [
    (i, j)
    for i, j in combinations(range(len(group)), 2)
    if ordered[i]["K5 (Cal)"] < ordered[j]["K5 (Cal)"]
]
print("target people, pairs, K5 ties removed", len(group), len(pairs), 820 - len(pairs))


def compare(s):
    w = sum(s[i] < s[j] for i, j in pairs)
    t = sum(s[i] == s[j] for i, j in pairs)
    return (w, t), round((w + 0.5 * t) / len(pairs), 9)


print("device raw mass anthropometrics full distilled")
for name in brands:
    x = [ranks([r[k] for r in ordered]) for k in [*features, name + " (Cal)"]]
    ranks_for_models = [[dot(row, m) for row in zip(*x[: len(m)], strict=True)] for m in models]
    records = [compare(y) for y in [x[3], x[0], *ranks_for_models]]
    methods = ("watch", "mass", "no_watch", "reference", "distilled")
    for method, ((wins, ties), _) in zip(methods, records, strict=True):
        assert published["methods"][name][method]["concordance"] == round(
            50 * (2 * wins + ties) / len(pairs), 4
        )
    print(name, [t[1] for t in records], "(wins,ties)", [t[0] for t in records])
