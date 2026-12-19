"""Audit WEEE seconds, Apple time support, E4 substitution and paired evaluation.

From the DeficitLens root, set DEFICITLENS_WEEE_ARCHIVE to the pinned WEEE file.
Pass --compare in the benchmark environment to check all four feature matrices
and the held-out participant splits. Otherwise only Python 3.10+ is needed.
Use --check to compare against the adjacent aggregate file without writing.

No identifiers, timestamps, signal values or per-person outputs leave memory.
Input: WEEE, https://doi.org/10.5281/zenodo.6420886. The independent alignment
uses integer UTC seconds, exact offsets into each person's 1 Hz E4 series and an
explicit nearest search for Apple. Ties favor earlier observations.
"""

import argparse
import csv
import hashlib
import io
import json
import math
import os
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import fmean, pstdev
from zipfile import ZipFile

SOURCE = Path(os.environ["DEFICITLENS_WEEE_ARCHIVE"])
REPORT = json.loads(Path("transfer/e4.json").read_text())
STAGES = ("Sit", "Stand", "Cycle1", "Cycle2", "Run1", "Run2")
PHASES = ("sit", "stand", "cycle_low", "cycle_high", "run_low", "run_high")
COLS = ("Apple", "E4", "E4_masked", "E4_fill")
HR = ("mean", "sd", "range", "slope", "mean_fraction_hrmax", "missing_fraction")
NAN = math.nan


def utc(s):
    t = datetime.strptime(s, "%Y-%m-%d %H:%M:%S %z") if len(s) > 19 else datetime.fromisoformat(s)
    if t.tzinfo is None:
        t = t.replace(tzinfo=timezone.utc)
    assert t.microsecond == 0
    return int(t.timestamp())


def records(z, name):
    with io.TextIOWrapper(z.open("dataset/" + name), encoding="utf-8-sig") as stream:
        yield from csv.DictReader(stream)


def slope(x, y):
    center = fmean(x)
    return (
        60
        * math.fsum((a - center) * b for a, b in zip(x, y, strict=True))
        / sum((a - center) ** 2 for a in x)
    )


def features(items, age):
    ix = [i for i, value in enumerate(items) if value is not None]
    vals = [items[i] for i in ix]
    n = len(vals)
    avg = fmean(vals) if vals else NAN
    return (
        avg,
        pstdev(vals) if n > 1 else NAN,
        max(vals) - min(vals) if n > 1 else NAN,
        slope(range(n), vals) if n > 1 else NAN,
        avg / (208 - 0.7 * age),
        1 - n / len(items),
    )


def feature_audit(times, apple, e4, label, counters, differences):
    """Compare OLS slopes on actual elapsed seconds and consecutive retained ranks."""
    streams = (
        apple,
        e4,
        [v if m is not None else None for m, v in zip(apple, e4, strict=True)],
        [v if m is None else m for m, v in zip(apple, e4, strict=True)],
    )
    matrices = []
    for field, stream in zip(COLS, streams, strict=True):
        ix = [t for t, v in zip(times, stream, strict=True) if v is not None]
        values = [v for v in stream if v is not None]
        if len(values) > 1:
            changed_gap = ix[-1] - ix[0] + 1 != len(ix)
            abs_change = abs(slope(ix, values) - slope(range(len(ix)), values))
            key = label + "_" + field
            counters[key + "_noncontiguous"] += int(changed_gap)
            counters[key + "_slopes_changed"] += int(abs_change > 1e-8)
            differences[key].append(abs_change)
        matrices.append(stream)
    return matrices


def rebuild(z, audit):
    metrics = {
        m["name"]: m
        for m in json.loads(z.read("dataset/Apple watch/HealthAutoExport.json"))["data"]["metrics"]
    }
    assert metrics["active_energy"]["units"].lower() == "kj"
    energy = defaultdict(float)
    for r in metrics["active_energy"]["data"]:
        energy[utc(r["date"])] += float(r["qty"]) / 4.184
    apple = defaultdict(list)
    for r in metrics["heart_rate"]["data"]:
        apple[utc(r["date"])].append(float(r["Avg"]))
    bpm = {t: fmean(v) for t, v in apple.items()}
    offsets = sorted(range(-15, 16), key=abs)
    profile = {r["Participant"]: r for r in records(z, "Demographics.csv")}
    observed = {}
    links = Counter()
    differences = defaultdict(list)
    by_window = defaultdict(dict)
    for r in records(z, "Study_Information.csv"):
        person = r["Participant"]
        path = f"{person}/VO2/DataAverage.csv"
        if "dataset/" + path not in z.namelist():
            audit["no_vo2_source"] += 1
            continue
        starts = []
        for field in STAGES:
            v = r[f"Start_{field}"]
            if not v or (starts and utc(v) <= starts[-1]):
                audit["truncated_protocols"] += 1
                break
            starts.append(utc(v))
        clock = {}
        for stage, begin in enumerate(starts):
            for k in range(300):
                clock[begin + k] = (person, PHASES[stage], begin + 30 * (k // 30))
        lines = z.read(f"dataset/{person}/E4/HR.csv").splitlines()
        origin, hz = map(float, lines[:2])
        assert origin.is_integer() and hz == 1
        values = list(map(float, lines[2:]))
        assert all(math.isfinite(v) and v > 0 for v in values)
        for v in records(z, path):
            if not v["Time"]:
                continue
            t = utc(v["Time"])
            if t not in clock:
                continue
            assert t not in observed
            observed[t] = person
            offset = t - int(origin)
            assert 0 <= offset < len(values)
            near = next((t + j for j in offsets if t + j in bpm), None)
            oxygen = float(v["VO2[mL/kg/min]"] or "nan")
            by_window[clock[t]][t] = (oxygen, values[offset], near)
            audit["protocol_seconds_with_exact_E4"] += 1
    out = {}
    coverage = defaultdict(list)
    for key, points in by_window.items():
        person, _, start = key
        times = sorted(points)
        oxygen = [u for u, _, _ in points.values() if math.isfinite(u) and u > 0]
        if len(oxygen) < 21:
            audit["insufficient_reference_windows"] += 1
            continue
        d = profile[person]
        age, kg, cm = map(float, (d["Age"], d["Weight"], d["Height"]))
        adjust = 5 if d["Gender"].strip().lower().startswith("m") else -161
        resting = (kg * 10 + cm * 6.25 - age * 5 + adjust) / 1440
        target = fmean(max(0, u * kg / 200 - resting) for u in oxygen)
        raw = 2 * math.fsum(energy[t] for t in times)
        apple_points = [points[t][2] for t in times]
        nearest = [bpm.get(t) for t in apple_points]
        direct = [points[t][1] for t in times]
        streams = feature_audit(times, nearest, direct, "offline", audit, differences)
        measurements = [features(x, age) for x in streams]
        out[key] = (target, raw, measurements)
        used = [(t, p) for t, p in zip(times, apple_points, strict=True) if p is not None]
        # Window-close replay still allows within-window future samples.  Search
        # again instead of dropping forbidden nearest hits with valid alternatives.
        closed = [
            next((t + j for j in offsets if t + j < start + 30 and t + j in bpm), None)
            for t in times
        ]
        changed = [(a, b) for a, b in zip(apple_points, closed, strict=True) if a != b]
        assert all(a is not None and a >= start + 30 for a, _ in changed)
        lost = sum(b is None for _, b in changed)
        recovered = len(changed) - lost
        values_changed = sum(b is not None and bpm[a] != bpm[b] for a, b in changed)
        new_values = [bpm.get(p) for p in closed]
        feature_audit(times, new_values, direct, "at_close", audit, differences)
        available = len(used) - lost
        assert available == sum(x is not None for x in closed)
        audit["close_reassigned_seconds"] += recovered
        audit["close_reassigned_windows"] += int(recovered > 0)
        audit["close_different_value_seconds"] += values_changed
        audit["close_changed_value_or_mask_seconds"] += lost + values_changed
        audit["close_changed_value_or_mask_windows"] += int(lost + values_changed > 0)
        audit["offline_missing_seconds"] += len(times) - len(used)
        audit["close_aligned_seconds"] += available
        audit["close_missing_seconds"] += len(times) - available
        audit["close_newly_missing_seconds"] += lost
        audit["close_newly_missing_windows"] += int(lost > 0)
        audit["close_apple_none"] += int(not available)
        audit["close_apple_complete"] += int(available == len(times))
        audit["close_apple_below_half"] += int(0 < available * 2 < len(times))
        audit["close_apple_half_to_partial"] += int(available * 2 >= len(times) > available)
        audit["close_apple_after_window_seconds"] += sum(
            p is not None and p >= start + 30 for p in closed
        )
        for t, p in used:
            assert observed.get(p, person) == person
            links[p] += 1
            audit["apple_aligned_seconds"] += 1
            audit["apple_forward_matches"] += int(p > t)
            audit["apple_after_window_seconds"] += int(p >= start + 30)
        audit["retained_seconds"] += len(times)
        audit["apple_after_window_windows"] += int(any(p >= start + 30 for _, p in used))
        audit["apple_before_window_windows"] += int(any(p < start for _, p in used))
        audit["windows_short_of_30_seconds"] += int(len(times) < 30)
        audit["apple_all_absent_past_only"] += int(
            not any(t + j in bpm for t in times for j in range(-15, 1))
        )
        if len(used) >= 2 and used[-1][0] - used[0][0] + 1 != len(used):
            audit["windows_slope_compresses_gaps"] += 1
        category = (
            "none"
            if not used
            else "complete"
            if len(used) == len(times)
            else "below_half"
            if len(used) * 2 < len(times)
            else "half_to_partial"
        )
        coverage[category].append(key)
    audit["unique_apple_sources"] = len(links)
    assert (
        audit["apple_after_window_seconds"]
        == audit["close_newly_missing_seconds"] + audit["close_reassigned_seconds"]
    )
    assert audit["close_apple_after_window_seconds"] == 0
    for k, values in differences.items():
        audit[k + "_slope_support"] = len(values)
        # Avoid exposing the size of a change unique to a single window.
        if audit[k + "_slopes_changed"] >= 5:
            audit[k + "_slope_mean_abs_delta_bpm_per_min"] = round(fmean(values), 8)
    audit["max_reuse_per_apple_source"] = max(links.values())
    for bucket, keys in coverage.items():
        row = REPORT["apple_hr_coverage"][bucket]
        assert len(keys) == row["windows"]
        assert len({k[0] for k in keys}) == row["people"]
        audit["windows_" + bucket] = len(keys)
    common = [{(k[0], k[1]) for k in coverage[s]} for s in ("none", "complete")]
    pairs = common[0] & common[1]
    audit["matched_people"] = len({x[0] for x in pairs})
    audit["matched_cells"] = len(pairs)
    assert len(pairs) == REPORT["matched_coverage"]["person_phases"]
    assert audit["matched_people"] == REPORT["matched_coverage"]["people"]
    return out


def check_table(out, audit):
    baseline = defaultdict(list)
    with Path("artifacts/verified/tables/loso_predictions.csv").open() as f:
        found = set()
        for row in csv.DictReader(f):
            key = row["participant_id"], row["activity"], utc(row["window_start"])
            assert key not in found
            found.add(key)
            ref, raw, _ = out[key]
            assert abs(ref - float(row["y_true"])) < 1e-5
            assert abs(raw - float(row["apple_raw"])) < 1e-5
            baseline[key[0]].append(abs(float(row["ensemble"]) - ref))
    assert found == set(out)
    audit["paired_windows"] = len(out)
    audit["participants"] = len(baseline)
    mae = fmean(fmean(v) for v in baseline.values())
    assert abs(mae - REPORT["all"]["person_mae"]["Apple"]) < 1e-5


def compare(out, audit):
    from deficitlens.config import load_settings
    from transfer.e4 import panels
    from transfer.sensors import partition

    settings = load_settings(Path("configs/default.yml"))
    matrices = panels(SOURCE, settings.data)
    expected = ["apple_hr_" + col for col in HR]
    assert REPORT["features_swapped"] == expected
    previous = None
    for idx, name in enumerate(COLS):
        frame = matrices[name]
        found = set()
        for row in frame.itertuples():
            key = row.participant_id, row.activity, utc(str(row.window_start))
            assert key in out and key not in found
            found.add(key)
            ref, energy, wrist = out[key]
            assert abs(row.ground_truth_active_kcal_min - ref) < 1e-10
            assert abs(row.apple_active_kcal_min - energy) < 1e-10
            for field, actual in zip(expected, wrist[idx], strict=True):
                other = getattr(row, field)
                assert (math.isnan(actual) and math.isnan(other)) or abs(actual - other) < 1e-8
                audit["hr_feature_cells_verified"] += 1
        assert found == set(out)
        stable = frame.drop(columns=expected)
        assert previous is None or stable.equals(previous)
        previous = stable
    groups = matrices["Apple"].participant_id.to_numpy()
    tested = Counter()
    for i in range(17):
        train, test = partition(groups, i, settings)
        train_ids, holdout = set(groups[train]), set(groups[test])
        assert len(train_ids) == 12 and len(holdout) == 1 and train_ids.isdisjoint(holdout)
        assert (train == [g in train_ids for g in groups]).all()
        assert (test == [g in holdout for g in groups]).all()
        tested.update(holdout)
    assert tested == Counter(set(groups))
    audit["disjoint_holdouts_checked"] = len(tested)


def run():
    if not __debug__:
        raise SystemExit("The WEEE audit requires Python assertions enabled.")
    parser = argparse.ArgumentParser()
    parser.add_argument("--compare", action="store_true")
    parser.add_argument("--check", action="store_true")
    opts = parser.parse_args()
    audit = Counter()
    checksum = hashlib.md5(usedforsecurity=False)
    with SOURCE.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            checksum.update(block)
    assert checksum.hexdigest() == REPORT["weee_md5"] == "23e411c566f1c734e74e23fa76bd1ab0"
    with ZipFile(SOURCE) as z:
        out = rebuild(z, audit)
    check_table(out, audit)
    if opts.compare:
        compare(out, audit)
    result = json.dumps(audit, indent=2, sort_keys=True)
    print(result)
    suffix = ".verified.json" if opts.compare else ".json"
    path = Path(__file__).with_suffix(suffix)
    if opts.check:
        if json.loads(path.read_text()) != dict(audit):
            raise SystemExit("WEEE aggregate check failed")
    else:
        path.write_text(result + "\n")


if __name__ == "__main__":
    run()
