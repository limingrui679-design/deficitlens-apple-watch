"""Build the Watch predictor grid without reading the calorimeter's clock or labels."""

import numpy as np
import pandas as pd

from deficitlens.data.weee import ACTIVITY_FAMILIES, _linear_slope, protocol_intervals
from deficitlens.physiology import tanaka_hr_max
from deficitlens.schemas import GROUP_COLUMN as ID
from transfer.forward import FEATURES, align_clock
from transfer.sensors import HR, KEYS

ENERGY = "apple_active_kcal_min"
COVERAGE = "apple_energy_observed_fraction"
SENSOR = [ENERGY, COVERAGE, *HR]


def schedule_grid(protocol):
    """Expand known activity start/end times to 1 Hz, clipping only at phase boundaries."""
    pieces = []
    for _, row in protocol.iterrows():
        for interval in protocol_intervals(row)[0]:
            times = pd.date_range(interval.start, interval.end, freq="s", inclusive="left")
            pieces.append(
                pd.DataFrame(
                    {
                        ID: str(row.Participant),
                        "activity": interval.activity,
                        "segment_start": interval.start,
                        "timestamp": times,
                    }
                )
            )
    grid = pd.concat(pieces, ignore_index=True)
    if grid.timestamp.duplicated().any():
        raise ValueError("Protocol clocks overlap")
    return grid


def sample(grid, energy, heart, cfg):
    if not energy.timestamp.is_unique:
        raise ValueError("Supply unique energy timestamps")
    ticks = grid[[ID, "activity", "timestamp", "segment_start"]].copy()
    clock = align_clock(ticks, heart, cfg.window_seconds, cfg.apple_hr_tolerance_seconds)
    ticks["window_start"] = clock.left
    ticks["hr"] = clock.close
    ticks["energy"] = ticks.timestamp.map(energy.set_index("timestamp").apple_active_kcal_second)
    return ticks


def overlay(template, ticks):
    """Compute eight Watch predictors on fixed evaluation keys, without using label values."""
    if ticks.timestamp.duplicated().any():
        raise ValueError("Expected unique time grid")
    grouped = ticks.sort_values("timestamp").groupby(KEYS, sort=False)
    h = grouped.hr
    count = grouped.size()
    mean = h.apply(lambda v: v.mean())
    enough = h.count() >= 2
    output = template[[*KEYS, *[k for k in FEATURES if k not in SENSOR]]].copy()
    order = pd.MultiIndex.from_frame(output[KEYS])
    if not order.is_unique or not order.isin(count.index).all():
        raise ValueError("Required protocol window missing or repeated")
    data = pd.DataFrame(
        {
            ENERGY: grouped.energy.apply(lambda v: float(v.fillna(0).sum()) * 60.0 / 30),
            COVERAGE: grouped.energy.apply(lambda v: v.notna().mean()),
            "apple_hr_mean": mean,
            "apple_hr_sd": h.apply(lambda v: v.std(ddof=0)).where(enough),
            "apple_hr_range": (h.max() - h.min()).where(enough),
            "apple_hr_slope": h.apply(_linear_slope),
            "apple_hr_missing_fraction": h.apply(lambda v: v.isna().mean()),
            "seconds": count,
        }
    ).reindex(order)
    data.index = output.index
    data["apple_hr_mean_fraction_hrmax"] = data.apple_hr_mean / output.age_years.map(tanaka_hr_max)
    output[SENSOR] = data[SENSOR]
    return output, data.seconds


def check_schedule(template, grid, energy, heart, seconds, cfg):
    if not template.activity.map(ACTIVITY_FAMILIES).equals(template.activity_family):
        raise ValueError("Activity labels differ")
    samples = sample(grid, energy, heart, cfg)
    known = seconds[[ID, "activity", "segment_start", "timestamp"]]
    restricted = samples.merge(
        known, validate="1:1", on=[ID, "activity", "segment_start", "timestamp"]
    )
    if len(restricted) != len(known):
        raise ValueError("Unmatched within-protocol time")
    ref, n0 = overlay(template, restricted)
    np.testing.assert_allclose(template[SENSOR], ref[SENSOR], rtol=0, atol=1e-11, equal_nan=True)
    independent, n1 = overlay(template, samples)
    changes = pd.DataFrame(
        ~np.isclose(template[SENSOR], independent[SENSOR], atol=1e-10, rtol=0, equal_nan=True),
        index=template.index,
        columns=SENSOR,
    )
    if (n1 < n0).any() or (changes.any(axis=1) & (n1 == n0)).any():
        raise ValueError("Unexplained change on identical sampling support")
    return independent, {
        "scheduled_seconds_for_scored_windows": int(n1.sum()),
        "reference_rows_for_scored_windows": int(n0.sum()),
        "windows_adding_scheduled_seconds": int((n1 > n0).sum()),
        "windows_with_changed_inputs": int(changes.any(axis=1).sum()),
        "changed_by_feature": changes.sum().to_dict(),
    }
