"""Independent paired Bath transfer analysis. Only aggregate comparisons leave memory."""

import json
import sys
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations
from math import isfinite
from pathlib import Path

from openpyxl import load_workbook

here = Path(__file__).resolve().parent
book = Path(sys.argv[1])
coef = here / "rank_fits.json"
assert (
    sha256(book.read_bytes()).hexdigest()
    == "ef9ef6dd4fe955cba15707411953e3d181573d468595697f273a0e936bbe8e4b"
)
assert (
    sha256(coef.read_bytes()).hexdigest()
    == "2147c39bfd3bb1577eeec3f3e494efcf7bb57524afdbfd9e6d38fa5bc09a35d0"
)
model = json.loads(coef.read_text(), parse_float=F)
assert model["features"] == ["weight", "height", "age", "watch"]
factors = model["full"]
w = load_workbook(book, data_only=True, read_only=True)
activities, header, *people = list(w.worksheets[0].values)
w.close()
people = [r for r in people if r[0] is not None]
assert len(people) == len({r[0] for r in people}) == 30
assert [header[i] for i in [4, 3, 1]] == ["Weight (kg)", "Height (cm)", "Age (years)"]


def rankcol(values):
    return [F(sum((v > x) - (v < x) for x in values), 2 * len(values)) for v in values]


def included(row, base):
    if not all(
        type(row[i]) in (int, float) and isfinite(row[i])
        for i in [1, 3, 4, base, base + 2, base + 3]
    ):
        return False
    assert min(row[1], row[3], row[4]) > 0 and min(row[base], row[base + 2], row[base + 3]) >= 0
    return True


results = json.loads((here / "bath.json").read_text())["activities"]
stratified = json.loads((here / "protocol.json").read_text())["activities"]
split_checks = 0
checks = 0
methods = ["watch", "mass", "no_watch", "reference", "distilled"]
for base in range(22, 72, 7):
    label = activities[base].split(" (kcal)")[0]
    assert [header[base + j] for j in (0, 2, 3)] == ["Cosmed", "Fitbit", "Apple"]
    sample = sorted([r for r in people if included(r, base)], key=lambda r: r[base])
    n = len(sample)
    pairs = [(i, j) for i, j in combinations(range(n), 2) if sample[i][base] != sample[j][base]]
    for brand, k in [("Apple", 3), ("Fitbit", 2)]:
        x = [rankcol([r[i] for r in sample]) for i in (4, 3, 1, base + k)]
        scores = {"watch": x[3], "mass": x[0]}
        for method, weights in factors.items():
            scores[method] = [
                sum(a * b for a, b in zip(v, weights, strict=True)) for v in zip(*x, strict=True)
            ]
        record = results[label]
        assert (record["people"], record["pairs"]) == (n, len(pairs))
        for method in methods:
            v = scores[method]
            wins = sum(v[i] < v[j] for i, j in pairs)
            ties = sum(v[i] == v[j] for i, j in pairs)
            expected = round(100 * F(2 * wins + ties, 2 * len(pairs)), 4)
            actual = record[brand]["agreement_pct"][method]
            if float(expected) != actual:
                raise ValueError((label, brand, method, float(expected), actual))
            checks += 1
            if label in stratified and method in ("watch", "mass", "reference"):
                # COSMED ordering above makes correct predictions increasing in i, j.
                partitions = {"within": [], "between": [], "group_1": [], "group_2": []}
                for i, j in pairs:
                    if sample[i][2] == sample[j][2]:
                        partitions["within"].append((i, j))
                        name = {"F": "group_1", "M": "group_2"}[sample[i][2]]
                        partitions[name].append((i, j))
                    else:
                        partitions["between"].append((i, j))
                for name, subset in partitions.items():
                    check = stratified[label][brand]["groups"][name]
                    actual = sum(int(v[i] < v[j]) * 2 + int(v[i] == v[j]) for i, j in subset)
                    if actual != check["twice_correct"][method] or len(subset) != check["pairs"]:
                        raise ValueError((label, brand, method, name))
                    split_checks += 1
assert split_checks == 48
print("Exact protocol checks:", split_checks)
assert checks == 80
print("Exact Bath concordance checks:", checks)
