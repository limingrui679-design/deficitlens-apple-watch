"""Matched input budgets for the WEEE benchmark, later dates and waist transfer."""

import argparse
import json
import os
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

from deficitlens.config import load_settings
from deficitlens.data.registry import checksum
from deficitlens.evaluation.benchmark import _calibration_groups
from deficitlens.models.ensemble import GroupStackedRegressor
from deficitlens.schemas import APPLE_ONLY_NUMERIC_FEATURES as ALL_NUMERIC
from deficitlens.schemas import CATEGORICAL_FEATURES as CATEGORIES
from deficitlens.schemas import GROUP_COLUMN as ID
from deficitlens.schemas import TARGET_COLUMN as TARGET
from transfer import northwestern as nw
from transfer.forward import make_panels
from transfer.minute import split
from transfer.northwestern import require
from transfer.sensors import KEYS, ROOT

HERE = Path(__file__).parent
TABLES = ROOT / "artifacts/verified/tables"
PROFILE = ["weight_kg", "height_cm", "age_years", "bmi", "body_fat_pct", "mifflin_rmr_kcal_day"]
FLAGS = ["apple_energy_observed_fraction", "apple_hr_missing_fraction"]
ENERGY = "apple_active_kcal_min"
ARMS = {
    "profile": PROFILE,
    "coverage": [*FLAGS, *PROFILE],
    "energy": [ENERGY, *FLAGS, *PROFILE],
    "full": ALL_NUMERIC,
}
LEARNERS = ["ridge", "extra_trees", "histogram_gradient_boosting"]


def r6(x):
    return round(float(x), 6)


def fit_arms(train, seed):
    """Pass the same people and response to each fold-local recipe, without outcome columns in X."""
    require(train[ID].nunique() >= 4 and train[ID].notna().all(), "Too few training groups")
    models = {}
    for name, columns in ARMS.items():
        model = GroupStackedRegressor(LEARNERS, list(columns), list(CATEGORIES), 4, seed)
        models[name] = model.fit(
            train[model.features], train[TARGET].to_numpy(), train[ID].to_numpy()
        )
    return models, train.groupby("activity_family")[TARGET].median()


def predict(fitted, inputs):
    models, median = fitted
    result = pd.DataFrame({"raw": inputs[ENERGY], "median": inputs.activity_family.map(median)})
    for name, model in models.items():
        result[name] = model.predict(inputs[model.features])
    require(np.isfinite(result.to_numpy()).all(), "Unscored window")
    return result


def displaced_loss(frame, predictions, strata):
    """Exact expected absolute loss when the device block moves jointly within a stratum."""
    result = pd.Series(index=frame.index, dtype=float)
    for _, block in frame.groupby(strata, observed=True):
        require(
            (block[[*PROFILE, *CATEGORIES]].nunique(dropna=False) == 1).all(),
            "Context varies within shuffle block",
        )
        # Static covariates and model are identical within this block, so moving all
        # eight device columns together is equivalent to moving fitted predictions.
        estimates = predictions.loc[block.index].to_numpy()
        actual = block[TARGET].to_numpy()
        result.loc[block.index] = np.abs(actual[:, None] - estimates[None, :]).mean(axis=1)
    require(result.notna().all(), "Incomplete shuffle")
    return result


def omit_range(delta, labels):
    """Drop one complete cluster without refitting. Reweight the remaining people equally."""
    values = [delta.loc[labels != label].mean() for label in labels.unique()]
    require(len(values) > 1 and np.isfinite(values).all(), "Need multiple clusters")
    return [r6(min(values)), r6(max(values))]


def summary(block, losses):
    people = losses.groupby(block[ID]).mean()
    comparisons = {}
    for ref in people.columns.drop("full"):
        delta = people.full - people[ref]
        item = {
            "difference": r6(delta.mean()),
            "wins": int((delta < -1e-10).sum()),
            "ties": int((delta.abs() <= 1e-10).sum()),
            "omit_person": omit_range(delta, delta.index),
        }
        if "window_start" in block:
            dates = block.window_start.dt.normalize().groupby(block[ID])
            require((dates.nunique() == 1).all(), "Person spans dates")
            item["omit_day"] = omit_range(delta, dates.first())
        comparisons[ref] = item
    return {
        "people": len(people),
        "windows": len(block),
        "mae": {k: r6(v) for k, v in people.mean().items()},
        "per_window_mae": {k: r6(v) for k, v in losses.mean().items()},
        "full_minus": comparisons,
    }


def score(frame, pred, *, external=False):
    require(
        frame.index.is_unique
        and frame.index.equals(pred.index)
        and frame[ID].notna().all()
        and frame.activity_family.notna().all()
        and np.isfinite(frame[TARGET]).all()
        and np.isfinite(pred.to_numpy()).all(),
        "Unmatched evaluation",
    )
    errors = pred.sub(frame[TARGET], axis=0).abs()
    errors["shuffle"] = displaced_loss(frame, pred.full, [ID, "activity_family"])
    if not external:
        errors["stage_shuffle"] = displaced_loss(frame, pred.full, [ID, "activity"])
    output = {} if external else {"all": summary(frame, errors)}
    for activity, block in frame.groupby("activity_family", observed=True):
        output[activity] = summary(block, errors.loc[block.index])
    return output


def heldout(source):
    records = json.loads((TABLES / "fold_diagnostics.json").read_text())
    parts = []
    for fold, person in enumerate(sorted(source[ID].unique())):
        test = source[ID] == person
        reserved = _calibration_groups(
            source.loc[~test, ID].to_numpy(), 0.20, seed=20260820 + fold * 997
        )
        train = source.loc[~test & ~source[ID].isin(reserved)]
        require(
            person == records[fold]["held_out_participant"]
            and sorted(reserved) == records[fold]["calibration_participants"]
            and train[ID].nunique() == 12
            and len(reserved) == 4
            and not set(train[ID]) & (reserved | {person}),
            "Changed training or calibration participants",
        )
        parts.append(predict(fit_arms(train, 20260820 + fold * 10007), source[test]))
    output = pd.concat(parts).loc[source.index]
    old = pd.read_csv(TABLES / "loso_predictions.csv", parse_dates=["window_start"])
    pairs = source[KEYS].merge(old, on=KEYS, how="left", validate="1:1")
    for x, y in (
        (pairs.y_true, source[TARGET]),
        (pairs.apple_raw, output.raw),
        (pairs.ensemble, output.full),
    ):
        np.testing.assert_allclose(x, y, rtol=0, atol=1e-7)
    return score(source, output)


def check_external(source, people):
    # Repeat the original coarse overlap check across all 26 anonymous profiles.
    for p in people.itertuples():
        near = (
            source.weight_kg.sub(p.weight_kg).abs().le(2)
            & source.height_cm.sub(p.height_cm).abs().le(2)
            & source.age_years.sub(p.age_years).abs().le(1)
        )
        require(not near.any(), "Review cross-study profiles")


def reproduce(weee, north):
    require(
        weee and checksum(weee) == nw.WEEE_SHA and checksum(north) == nw.NORTH_SHA,
        "Unexpected archive",
    )
    cfg = load_settings(ROOT / "configs/default.yml")
    require(
        cfg.seed == 20260820
        and cfg.model.inner_group_folds == 4
        and cfg.model.calibration_group_fraction == 0.20
        and list(cfg.model.ensemble_models) == LEARNERS
        and cfg.data.window_seconds == cfg.data.stride_seconds == 30,
        "Changed recipe",
    )
    frames, _ = make_panels(weee, cfg.data)
    source = frames["retrospective"]
    with ZipFile(north) as archive:
        waist, _, profiles = nw.read_external(archive)
    check_external(source, profiles)
    fitted = fit_arms(source, cfg.seed)
    previous = json.loads((HERE / "northwestern.json").read_text())["device_scores"]
    panels = {}
    for rule in nw.ENERGY:
        inputs = nw.features(waist, waist[rule])
        pred = predict(fitted, inputs)
        panel = inputs.assign(**{ID: waist.person, TARGET: waist.target})
        panels[rule] = score(panel, pred, external=True)
        for key, section in panels[rule].items():
            ref = previous[rule]["primary"][key]
            require(
                section["people"] == ref["people"]
                and section["windows"] == ref["windows"]
                and all(
                    section["mae"][new] == ref["mae"][old]
                    for new, old in (
                        ("raw", "raw"),
                        ("median", "activity_median"),
                        ("full", "original"),
                    )
                ),
                "Different external estimates",
            )
    later = frames["close"]
    early = split(later)
    test = later.loc[~early]
    panels["later"] = score(test, predict(fit_arms(later.loc[early], cfg.seed), test))
    prior = json.loads((HERE / "forward.json").read_text())["frozen"]
    require(
        len(test) == prior["test_windows"]
        and test[ID].nunique() == prior["test_people"]
        and panels["later"]["all"]["mae"]["full"] == prior["person_mae"]["close"],
        "Different calendar estimates",
    )
    panels["heldout"] = heldout(source)
    return {
        "unit": "kcal/min",
        "window_seconds": 30,
        "sources": {"weee": nw.WEEE_SHA, "northwestern": nw.NORTH_SHA},
        "recipe": {
            "models": LEARNERS,
            "group_folds": 4,
            "seed": cfg.seed,
            "inputs": {arm: [*features, *CATEGORIES] for arm, features in ARMS.items()},
        },
        "panels": panels,
    }


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--weee", type=Path, default=os.environ.get("DEFICITLENS_WEEE_ARCHIVE"))
    args.add_argument("--input", type=Path, required=True)
    args.add_argument("--check", action="store_true")
    opts = args.parse_args()
    result = reproduce(opts.weee, opts.input)
    if opts.check:
        require(
            result == json.loads(Path(__file__).with_suffix(".json").read_text()),
            "Changed aggregate",
        )
        print("All matched-input checks passed.")
    else:
        print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
