"""Independent replay of Slade et al. (2021), doi:10.1038/s41467-021-24173-x.

NumPy reads the five published arrays. Scalar loops, math.fsum and an
independent comparison against the original plotting notebook do the rest.
Only cohort counts and aggregate errors are printed.
"""

import argparse
import json
import math
from pathlib import Path

import numpy as np

ACTIVITIES = ("walking", "running", "stairs", "cycling")
# plots.ipynb at 363f0a59fc1d8cc086be56e7881cd4eedc700e5d transposes the
# condition mask and reverses the filenames for the steady-state experiment.
FILES = ("watch_as_int", "watch_int")  # Smartwatch, Activity-Specific Smartwatch
EXPECTED_TRIALS = (24, 24, 13, 11, 22, 14, 24, 24)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def mean(values):
    return math.fsum(values) / len(values)


def read_array(folder, stem, shape):
    a = np.load(folder / (stem + ".npy"), allow_pickle=False)
    require(a.shape == shape and a.dtype.kind == "f", f"Invalid {stem} layout")
    return a.tolist()


def window_loss(series, reference):
    # Both series are interpolated at 1 Hz. Compare means in each 30 s
    # window, then take the mean of the 12 absolute differences in watts.
    return mean(
        [abs(mean(series[t : t + 30]) - mean(reference[t : t + 30])) for t in range(0, 360, 30)]
    )


def summarize(people):
    n_trials = sum(len(trials) for trials in people)
    modes = [mean([mean([trial[j] for trial in trials]) for trials in people]) for j in (0, 1)]
    return {
        "participants": len(people),
        "trials": n_trials,
        "windows": 12 * n_trials,
        "default_mae_w": round(modes[0], 6),
        "activity_specific_mae_w": round(modes[1], 6),
        "specific_minus_default_w": round(modes[1] - modes[0], 6),
    }


def replay(folder):
    flags = read_array(folder, "true_inds", (13, 24))
    require(all(v in (0, 1) for row in flags for v in row), "Nonbinary mask")
    steady = read_array(folder, "met_real", (24, 8))
    series = [read_array(folder, name, (24, 8, 540)) for name in ("met_int", *FILES)]
    participants = {name: [] for name in ("all", *ACTIVITIES)}
    tail_apes = ([], [])
    counts = [0] * 8
    for p in range(24):
        by_group = {key: [] for key in participants}
        for c in range(8):
            # The validity mask includes standing before the eight activities.
            valid = flags[c + 1][p] == 1
            truth = steady[p][c]
            traces = [source[p][c] for source in series]
            if not valid:
                require(
                    truth == 0 and all(v == 0 for trace in traces for v in trace),
                    "Excluded condition contains measurements",
                )
                continue
            require(
                math.isfinite(truth)
                and truth > 0
                and all(math.isfinite(v) and v > 0 for trace in traces for v in trace),
                "Missing or nonpositive value in included condition",
            )
            counts[c] += 1
            pair = tuple(window_loss(watch, traces[0]) for watch in traces[1:])
            for name in ("all", ACTIVITIES[c // 2]):
                by_group[name].append(pair)
            # Figure 2c uses a pooled trial mean over the final three minutes
            # of activity. Samples 360:540 represent the subsequent standing period.
            for errors, watch in zip(tail_apes, traces[1:], strict=True):
                errors.append(100 * abs(mean(watch[180:360]) - truth) / truth)
        for name, pairs in by_group.items():
            if pairs:
                participants[name].append(pairs)
    require(tuple(counts) == EXPECTED_TRIALS, "Unexpected valid trials per condition")
    groups = {name: summarize(people) for name, people in participants.items()}
    return {
        "participants": groups["all"]["participants"],
        "trials": sum(counts),
        "windows": 12 * sum(counts),
        "valid_trials_per_participant": sorted(len(x) for x in participants["all"]),
        "groups": groups,
        "official_mape_pct": {
            "default": round(mean(tail_apes[0]), 6),
            "activity_specific": round(mean(tail_apes[1]), 6),
        },
    }


def verify(actual, report, path="slade"):
    if isinstance(actual, dict):
        require(isinstance(report, dict), f"Expected an object at {path}")
        for name, item in actual.items():
            require(name in report, f"Missing {path}.{name}")
            verify(item, report[name], f"{path}.{name}")
    elif isinstance(actual, list):
        require(isinstance(report, list) and len(actual) == len(report), f"Invalid {path}")
        for index, (a, b) in enumerate(zip(actual, report, strict=True)):
            verify(a, b, f"{path}[{index}]")
    else:
        require(type(report) in (int, float) and actual == report, f"Mismatch at {path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--check", type=Path)
    args = parser.parse_args()
    result = replay(args.input)
    if args.check:
        verify(result, json.loads(args.check.read_text(encoding="utf-8")))
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
