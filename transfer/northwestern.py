"""Replay a WEEE-only fit on 30-second Northwestern bouts. No participant data are written."""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import sqlite3
from collections import Counter
from contextlib import closing
from datetime import datetime, time
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import openpyxl
import pandas as pd

from deficitlens.config import load_settings
from deficitlens.data.registry import checksum
from deficitlens.data.weee import build_weee_windows
from deficitlens.models.ensemble import GroupStackedRegressor
from deficitlens.physiology import mifflin_st_jeor_rmr_kcal_day
from deficitlens.schemas import APPLE_ONLY_NUMERIC_FEATURES, CATEGORICAL_FEATURES, TARGET_COLUMN

HERE = Path(__file__).resolve().parent
NORTH = "1840803700111c0a1871e9af3eacc9be"
WEEE = "23e411c566f1c734e74e23fa76bd1ab0"
NORTH_SHA = "742e6ed5233e093f7c7bc1b7787b640849af1681ecd6ee4df209d37a5b5ae247"
WEEE_SHA = "44eb24c2b65523dfc9fd1fd59feefc89277a37ee5a88652c52f8dff22cd4a401"
ENERGY = ("freedson", "vm3")
FAMILIES = {"Rest": "rest", "Running 4 mph on a treadmill": "running"}
HR = [f for f in APPLE_ONLY_NUMERIC_FEATURES if f.startswith("apple_hr_")]
REDUCED = [f for f in APPLE_ONLY_NUMERIC_FEATURES if f not in HR and f != "body_fat_pct"]


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def clock(s):
    return int(s[:2]) * 3600 + int(s[3:5]) * 60 + int(s[6:8])


def parse_cart(raw):
    text = raw.decode("latin1")
    dates = set(re.findall(r"Date: (\d+/\d+/\d+)", text))
    require(len(dates) == 1 and "VO2/kg" in text and "L/minmL/kg/min" in text, "Cart header")
    rows = []
    for line in text.splitlines():
        if not re.match(r"^\d\d:\d\d:\d\d\d\d:\d\d:\d\d", line):
            continue
        entries = line[16:].split()
        # Skip marker-only lines. The first three numeric fields are MET, VO2, VO2/kg.
        if len(entries) < 7:
            continue
        rows.append((clock(line[:8]), clock(line[8:16]), float(entries[1]), float(entries[2])))
    cart = pd.DataFrame(rows, columns=["t", "elapsed", "litres", "mass_relative"])
    require(len(cart) > 0 and np.isfinite(cart.to_numpy()).all(), "Bad cart record")
    return datetime.strptime(dates.pop(), "%m/%d/%y").date(), cart


def profile(blob):
    # Read only the settings required for target conversion and device checks.
    with closing(sqlite3.connect(":memory:")) as db:
        db.deserialize(blob)
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA query_only=ON")
        values = dict(
            db.execute(
                "SELECT settingName, settingValue FROM settings WHERE "
                "settingName IN ('age','height','mass','sex','limb')"
            )
        )
    sex = values["sex"][0].upper()
    weight, h, age = (float(values[k]) for k in ("mass", "height", "age"))
    require(
        values["limb"] == "Waist"
        and sex in ("F", "M")
        and 18 <= age <= 100
        and 35 < weight < 225
        and 120 < h < 220,
        "Invalid metadata",
    )
    resting = mifflin_st_jeor_rmr_kcal_day(weight_kg=weight, height_cm=h, age_years=age, sex=sex)
    return {
        "weight_kg": weight,
        "height_cm": h,
        "age_years": age,
        "sex": sex,
        "mifflin_rmr_kcal_day": resting,
        "bmi": weight / (h / 100) ** 2,
    }


def wearable(freedson, vm3, mass):
    cols = ["date", "epoch", "axis1", "axis2", "axis3", "kcals"]
    a, b = (pd.read_csv(io.BytesIO(blob), skiprows=1, usecols=cols) for blob in (freedson, vm3))
    require(a[cols[:-1]].equals(b[cols[:-1]]) and a.date.nunique() == 1, "Device pairing failed")
    times = pd.to_datetime(a.epoch, format="%I:%M:%S %p")
    t = times.dt.hour * 3600 + times.dt.minute * 60 + times.dt.second
    require((np.diff(t) == 1).all(), "Unexpected epoch grid")
    # Check every kcal against its independent counts-per-minute reconstruction,
    # back-converted to one-second energy. Use unrounded 3-axis magnitude.
    x = a.axis1.to_numpy(float) * 60
    v = np.linalg.norm(a[["axis1", "axis2", "axis3"]].to_numpy(float), axis=1) * 60
    expected_a = np.where(x >= 1952, (0.00094 * x + 0.1346 * mass - 7.37418) / 60, 0)
    expected_b = np.where(v >= 2453, (0.001064 * v + 0.087512 * mass - 5.500229) / 60, 0)
    for actual, expected in [(a.kcals, expected_a), (b.kcals, expected_b)]:
        require(
            (actual >= 0).all() and np.max(np.abs(actual - expected)) <= 0.000501,
            "Kcal unit mismatch",
        )
    data = pd.DataFrame({"freedson": a.kcals.to_numpy(), "vm3": b.kcals.to_numpy()}, index=t)
    return datetime.strptime(a.date.iloc[0], "%m/%d/%Y").date(), data


def quality(cart, cart_date, act_date, log_date):
    if cart_date != act_date or (log_date and cart_date != log_date):
        return "date_conflict"
    if (cart.t - cart.elapsed).nunique() != 1:
        return "cart_reset"
    if cart.t.diff().lt(0).any():
        return "cart_reversal"
    return "kept"


def periods(log, audit):
    (flag,) = [i for i, v in enumerate(log[1]) if str(v).lower() == "include"]
    phases = []
    for i, row in enumerate(log[2:26], start=2):
        if row[0] not in FAMILIES:
            continue
        activity = FAMILIES[row[0]]
        if row[flag] != 1:
            audit[activity + "_flag_excluded"] += 1
            continue
        if activity == "running" and re.search(r"\bwalk\w*", " ".join(map(str, row[8:flag])), re.I):
            audit["running_walk_note"] += 1
            continue
        require(isinstance(row[2], time) and isinstance(row[5], time), "Missing scheduled time")
        start = clock(str(row[2]))
        stop = min(start + 300, clock(str(row[5])))
        if row[3] is not None:
            require(isinstance(row[3], time), "Missing actual stop")
            stop = min(stop, clock(str(row[3])))
        if i < 25 and isinstance(log[i + 1][2], time):
            stop = min(stop, clock(str(log[i + 1][2])))
        require(
            start < stop and (not phases or phases[-1][1] <= start), "Overlapping exercise logs"
        )
        phases.append((start, stop, activity))
    return phases


def reference(t, values, resting, max_gap=6):
    """Interpolate only within one 30 s window. Never borrow an adjacent breath."""
    require(len(t) == len(values) and np.all(np.diff(t) > 0), "Invalid breath grid")
    require(np.all((t >= 0) & (t < 30)), "Breath outside 30 s interval")
    if len(t) < 2:
        return None
    grid = np.arange(30)
    left = np.searchsorted(t, grid, side="right") - 1
    right = np.searchsorted(t, grid, side="left")
    valid = (left >= 0) & (right < len(t))
    ok = grid[valid]
    ok = ok[(t[right[valid]] - t[left[valid]]) <= max_gap]
    if len(ok) < 21:
        return None
    y = np.interp(ok, t, values)
    return np.maximum(y * 5 - resting, 0).mean(), len(ok)


def windows(cart, act, phases, demo, audit):
    rest = demo["mifflin_rmr_kcal_day"] / 1440
    good = cart.loc[cart.litres.gt(0) & cart.mass_relative.gt(0)]
    grouped = good.groupby("t")[["litres", "mass_relative"]].mean()
    t = grouped.index.to_numpy()
    absolute = grouped.litres.to_numpy()
    relative = grouped.mass_relative.to_numpy() * demo["weight_kg"] / 1000
    samples = []
    for start, stop, name in phases:
        for tick in range(start, stop - 29, 30):
            audit["attempted"] += 1
            i, j = np.searchsorted(t, [tick, tick + 30])
            offsets = t[i:j] - tick
            main = reference(offsets, relative[i:j], rest)
            if main is None:
                audit["insufficient_breath_support"] += 1
                continue
            piece = act.loc[tick : tick + 29]
            if len(piece) != 30:
                audit["incomplete_device"] += 1
                continue
            strict = reference(offsets, relative[i:j], rest, 4)
            samples.append(
                {
                    **demo,
                    "activity_family": name,
                    "elapsed": tick - start,
                    "coverage": main[1],
                    "target": main[0],
                    "litre_target": reference(offsets, absolute[i:j], rest)[0],
                    "strict_target": np.nan if strict is None else strict[0],
                    **{device: piece[device].sum() * 2 for device in ENERGY},
                    **{
                        f"{device}_{offset}": act.loc[
                            tick + offset : tick + offset + 29, device
                        ].sum()
                        * 2
                        for device in ENERGY
                        for offset in (-15, 15)
                        if tick - start >= 15
                        and tick + 45 <= stop
                        and tick - 15 >= act.index[0]
                        and tick + 44 <= act.index[-1]
                    },
                }
            )
    return samples


def read_external(z):
    folders = sorted(f for f in z.namelist() if f.count("/") == 2 and f.endswith("/"))
    require(len(folders) == 26, "Unexpected lab folders")
    rows = []
    profiles = []
    audit = Counter()
    mass_errors = []
    for index, folder in enumerate(folders):
        paths = [n for n in z.namelist() if n.startswith(folder) and "~$" not in n]

        def get(end, paths=paths):
            (path,) = [n for n in paths if n.lower().endswith(end)]
            return z.read(path)

        person = profile(get(".agd"))
        profiles.append(person)
        cd, cart = parse_cart(get("(raw)"))
        suffix = "1 sec files/" + folder.split("/")[-2].lower() + "_inlab_"
        ad, act = wearable(
            get(suffix + "freedson.csv"), get(suffix + "vm3.csv"), person["weight_kg"]
        )
        audit["epochs_per_device"] += len(act)
        book = openpyxl.load_workbook(io.BytesIO(get("log.xlsx")), read_only=True)
        log = list(book.worksheets[0].iter_rows(values_only=True))
        book.close()
        s = str(log[0][3]).split(":")[-1].strip()
        ld = datetime.strptime(s, "%m/%d/%y").date() if s else None
        ratios = (
            cart.loc[cart.mass_relative > 0, "litres"]
            * 1000
            / cart.loc[cart.mass_relative > 0, "mass_relative"]
        )
        err = abs(ratios.median() / person["weight_kg"] - 1)
        mass_errors.append(err)
        require(err < 0.01, "Cart and device masses disagree")
        status = quality(cart, cd, ad, ld)
        audit[status] += 1
        if status != "kept":
            continue
        phases = periods(log, audit)
        for row in windows(cart, act, phases, person, audit):
            rows.append({**row, "person": index, "dated_log": ld is not None})
    demographics = pd.DataFrame(profiles)
    audit["distinct_profiles"] = len(demographics.drop_duplicates())
    require(audit["distinct_profiles"] == len(folders), "Duplicate demographic profile")
    audit["distinct_ages"] = demographics.age_years.nunique()
    audit["distinct_weights"] = demographics.weight_kg.nunique()
    audit["distinct_heights"] = demographics.height_cm.nunique()
    audit["distinct_sexes"] = demographics.sex.nunique()
    audit["largest_mass_disagreement_pct"] = round(max(mass_errors) * 100, 6)
    require(
        (
            audit["distinct_ages"],
            audit["distinct_weights"],
            audit["distinct_heights"],
            audit["distinct_sexes"],
        )
        == (21, 25, 12, 2),
        "Constant or changed metadata",
    )
    return pd.DataFrame(rows), dict(audit), demographics


def source_fit(source, settings):
    require(source.participant_id.nunique() == 17 and len(source) == 811, "Unexpected WEEE panel")
    require(
        settings.data.window_seconds == settings.data.stride_seconds == 30
        and settings.data.oxygen_caloric_equivalent_kcal_per_liter == 5
        and settings.data.minimum_window_coverage == 0.70
        and settings.model.inner_group_folds == 4
        and settings.seed == 20260820,
        "Expected registered settings",
    )
    models = {}
    for method, features in (("original", APPLE_ONLY_NUMERIC_FEATURES), ("reduced", REDUCED)):
        model = GroupStackedRegressor(
            model_names=list(settings.model.ensemble_models),
            numeric_features=list(features),
            categorical_features=list(CATEGORICAL_FEATURES),
            inner_group_folds=settings.model.inner_group_folds,
            seed=settings.seed,
        )
        model.fit(
            source[model.features],
            source[TARGET_COLUMN].to_numpy(),
            source.participant_id.to_numpy(),
        )
        models[method] = model
    return models, source.groupby("activity_family")[TARGET_COLUMN].median()


def features(rows, raw):
    require(raw.notna().all() and (raw >= 0).all(), "Missing external energy")
    panel = rows[
        [
            "weight_kg",
            "height_cm",
            "age_years",
            "bmi",
            "mifflin_rmr_kcal_day",
            "sex",
            "activity_family",
        ]
    ].copy()
    panel["apple_active_kcal_min"] = raw
    # The actigraph emits one epoch every second, including observed zeroes.
    panel["apple_energy_observed_fraction"] = 1.0
    panel[HR] = np.nan
    panel["apple_hr_missing_fraction"] = 1.0
    panel["body_fat_pct"] = np.nan
    return panel[[*APPLE_ONLY_NUMERIC_FEATURES, *CATEGORICAL_FEATURES]]


def forecast(rows, raw, models, lookup):
    panel = features(rows, raw)
    forecasts = pd.DataFrame({"raw": raw, "activity_median": rows.activity_family.map(lookup)})
    for method, model in models.items():
        forecasts[method] = model.predict(panel)
    require(np.isfinite(forecasts.to_numpy()).all(), "Incomplete forecast")
    return forecasts


def r6(x):
    return round(float(x), 6)


def report(rows, pred, ref="target", *, detail=False):
    require(rows.index.equals(pred.index) and rows[ref].notna().all(), "Unpaired windows")
    result = {}
    for group in ("running", "rest"):
        block = rows.loc[rows.activity_family.eq(group)]
        errors = pred.loc[block.index].sub(block[ref], axis=0)
        loss = errors.abs().groupby(block.person).mean()
        out = {
            "people": len(loss),
            "windows": len(errors),
            "mae": {name: r6(x) for name, x in loss.mean().items()},
        }
        if detail:
            out["bias"] = {
                name: r6(x) for name, x in errors.groupby(block.person).mean().mean().items()
            }
            paired = {}
            for method in ("original", "reduced", "activity_median"):
                d = (loss[method] - loss.raw).to_numpy()
                # Bootstrap whole participants with all their windows kept together.
                draws = np.random.default_rng(20260820).choice(d, (10000, len(d))).mean(axis=1)
                omit = (d.sum() - d) / (len(d) - 1)
                paired[method + "_minus_raw"] = {
                    "mae_delta": r6(d.mean()),
                    "people_lower": int((d < 0).sum()),
                    "interval_95": [r6(v) for v in np.quantile(draws, [0.025, 0.975])],
                    "omit_one_range": [r6(omit.min()), r6(omit.max())],
                }
            out["paired"] = paired
        result[group] = out
    return result


def analyse(source, settings, external, audit, demographics):
    models, lookup = source_fit(source, settings)
    train = source.drop_duplicates("participant_id")
    near = 0
    for p in demographics.itertuples():
        near += int(
            (
                (train.weight_kg.sub(p.weight_kg).abs() <= 2)
                & (train.height_cm.sub(p.height_cm).abs() <= 2)
                & (train.age_years.sub(p.age_years).abs() <= 1)
            ).any()
        )
    require(near == 0, "Review potential demographic overlap")
    audit["near_source_profiles"] = near
    audit["outside_source_bmi_people"] = int(
        external.loc[~external.bmi.between(train.bmi.min(), train.bmi.max()), "person"].nunique()
    )
    audit["people"] = external.person.nunique()
    audit["windows"] = len(external)
    require(
        audit["windows"] + audit.get("incomplete_device", 0) + audit["insufficient_breath_support"]
        == audit["attempted"],
        "Window denominator mismatch",
    )
    info = {
        "external_doi": "10.5281/zenodo.14858226",
        "external_md5": NORTH,
        "external_sha256": NORTH_SHA,
        "source_doi": "10.5281/zenodo.6420886",
        "source_md5": WEEE,
        "source_sha256": WEEE_SHA,
        "source_people": len(train),
        "source_windows": len(source),
        "audit": audit,
        "device_scores": {},
    }
    for device in ENERGY:
        pred = forecast(external, external[device], models, lookup)
        primary = report(external, pred, detail=True)
        sensitivity = {"absolute_litres": report(external, pred, "litre_target")}
        for name, select in (
            ("gap_4s", external.strict_target.notna()),
            ("dated_log", external.dated_log),
            ("elapsed_120s", external.elapsed.ge(120)),
            ("all_30_seconds", external.coverage.eq(30)),
        ):
            sensitivity[name] = report(
                external.loc[select],
                pred.loc[select],
                "strict_target" if name == "gap_4s" else "target",
            )
        net = (external[device] - external.mifflin_rmr_kcal_day / 1440).clip(lower=0)
        sensitivity["subtract_rest_once"] = report(
            external, forecast(external, net, models, lookup)
        )
        shift = external.dropna(subset=[device + "_-15", device + "_15"])
        for lag in (-15, 0, 15):
            raw = shift[device + ("_" + str(lag) if lag else "")]
            sensitivity[f"offset_{lag}s"] = report(shift, forecast(shift, raw, models, lookup))
        info["device_scores"][device] = {"primary": primary, "checks": sensitivity}
    return info


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--weee", default=os.environ.get("DEFICITLENS_WEEE_ARCHIVE"), type=Path)
    parser.add_argument("--config", type=Path, default=HERE.parent / "configs" / "default.yml")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    require(
        args.weee and checksum(args.weee) == WEEE_SHA and checksum(args.input) == NORTH_SHA,
        "Unexpected study archive",
    )
    settings = load_settings(args.config)
    source, _ = build_weee_windows(args.weee, settings.data)
    with ZipFile(args.input) as z:
        result = analyse(source, settings, *read_external(z))
    if args.check:
        require(
            result == json.loads((HERE / "northwestern.json").read_text(encoding="utf-8")),
            "Different aggregate results",
        )
        print("Northwestern replay verified")
    else:
        print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
