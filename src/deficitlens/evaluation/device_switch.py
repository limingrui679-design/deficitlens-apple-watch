"""Evaluate a frozen session-level calibration when a study changes watch brands."""

from __future__ import annotations

import argparse
import csv
import json
import math
import warnings
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from statistics import mean, median

import pandas as pd

from deficitlens.data.registry import checksum

SOURCE_HASH = "7a9efa3df497f49d2fbace434f0e2a4987b61208933465de03560f255970a717"
DEVICES = ("Apple", "Garmin", "Samsung", "Fitbit")


@dataclass(frozen=True)
class Session:
    person: int
    criterion: float
    watches: Mapping[str, float]


@dataclass(frozen=True)
class Prediction:
    observed: float
    raw: float
    transferred: float
    target_fitted: float
    no_watch: float


def session_panel(path: Path) -> tuple[list[Session], dict[str, int]]:
    """Use the pinned source workbook and read only columns needed for a paired replay."""
    if checksum(path) != SOURCE_HASH:
        raise ValueError("Expected the registry's checksum for the PAEE workbook.")
    columns = {f"{d} (Cal)": d for d in DEVICES}
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Sparkline Group extension is not supported.*")
        table = pd.read_excel(
            path, sheet_name=0, usecols=lambda h: h.strip() in {"Participant", "K5 (Cal)", *columns}
        )
    table.columns = [str(k).strip() for k in table.columns]
    if set(table.columns) != {"Participant", "K5 (Cal)", *columns}:
        raise ValueError("Missing required session or device column.")
    if table["Participant"].isna().any() or table["Participant"].duplicated().any():
        raise ValueError("Expected one row per participant.")
    retained: list[Session] = []
    excluded = 0
    missing_ref = 0
    for _, r in table.iterrows():
        if r["Participant"] == 58:
            excluded += 1
            continue
        if pd.isna(r["K5 (Cal)"]):
            missing_ref += 1
            continue
        watches = {device: float(r[k]) for k, device in columns.items() if pd.notna(r[k])}
        outcome = float(r["K5 (Cal)"])
        if (
            not math.isfinite(outcome)
            or outcome <= 0
            or any(not math.isfinite(v) or v < 0 for v in watches.values())
        ):
            raise ValueError("Invalid energy measurement.")
        retained.append(Session(int(r["Participant"]), outcome, watches))
    accounting = {
        "enrolled": len(table),
        "excluded_by_protocol": excluded,
        "missing_criterion_after_exclusion": missing_ref,
        "with_criterion": len(retained),
        "with_all_four": sum(len(r.watches) == len(DEVICES) for r in retained),
    }
    for device in DEVICES:
        accounting[f"with_{device.lower()}"] = sum(device in r.watches for r in retained)
    return retained, accounting


def held_out_prediction(
    train: Sequence[Session], target_kcal: float, source: str, target: str
) -> tuple[float, float, float]:
    def fitted(device: str) -> float:
        offset = median(r.criterion - r.watches[device] for r in train)
        return max(0.0, target_kcal + offset)

    return fitted(source), fitted(target), median(r.criterion for r in train)


def replay(rows: Sequence[Session], source: str, target: str) -> list[Prediction]:
    if len(rows) < 2 or len({r.person for r in rows}) != len(rows):
        raise ValueError("At least two unique participants required.")
    result = []
    for i, case in enumerate(rows):
        train = [*rows[:i], *rows[i + 1 :]]
        pred = held_out_prediction(train, case.watches[target], source, target)
        result.append(Prediction(case.criterion, case.watches[target], *pred))
    return result


def gains(rows: Iterable[Prediction]) -> list[float]:
    return [abs(r.raw - r.observed) - abs(r.transferred - r.observed) for r in rows]


def compare(rows: Sequence[Session], source: str, target: str) -> dict[str, str | float | int]:
    preds = replay(rows, source, target)
    gain = gains(preds)
    omitted = [
        mean(gains(replay([*rows[:i], *rows[i + 1 :]], source, target))) for i in range(len(rows))
    ]
    result: dict[str, str | float | int] = {
        "source": source,
        "target": target,
        "participants": len(rows),
    }
    for method in ("raw", "transferred", "target_fitted", "no_watch"):
        result[f"{method}_mae"] = mean(abs(asdict(r)[method] - r.observed) for r in preds)
    result.update(
        median_transfer_bias=median(r.transferred - r.observed for r in preds),
        mean_gain_over_raw=mean(gain),
        improved=sum(v > 0 for v in gain),
        tied=sum(v == 0 for v in gain),
        worsened=sum(v < 0 for v in gain),
        drop_person_min_gain=min(omitted),
        drop_person_max_gain=max(omitted),
    )
    return result


def analyse(sessions: list[Session]) -> list[dict[str, str | int | float]]:
    full = [r for r in sessions if all(d in r.watches for d in DEVICES)]
    rows = []
    for panel in ("four_device", "available_pair"):
        for source in DEVICES:
            for target in DEVICES:
                selected = (
                    full
                    if panel == "four_device"
                    else [r for r in sessions if {source, target} <= r.watches.keys()]
                )
                rows.append({"panel": panel, **compare(selected, source, target)})
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    sessions, counts = session_panel(args.workbook)
    summary = analyse(sessions)
    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output / "device_switch.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(summary[0]), lineterminator="\n")
        writer.writeheader()
        for row in summary:
            writer.writerow({k: round(v, 8) if isinstance(v, float) else v for k, v in row.items()})
    (args.output / "device_switch_counts.json").write_text(
        json.dumps(counts, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
