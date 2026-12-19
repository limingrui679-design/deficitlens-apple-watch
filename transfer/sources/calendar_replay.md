# Does daily recalibration help the next group of runners?

**The unadjusted Pixel reading matched or beat both selection strategies at all three starting points.** When only five calibration results were available, the selector chose a constant prediction. Updating after each test day cut that policy's error by 37.64 kcal per session, yet still left it 3.68 kcal above the watch itself.

This is an exploratory replay of [Lambe et al.'s Dublin treadmill study](https://doi.org/10.1371/journal.pone.0356808) on a fifth watch brand. It evaluates a **rule for choosing a session-level correction**. The trial compares total energy from the Google Pixel Watch 3 and COSMED Quark CPET during maximal treadmill tests. The original WEEE model predicts active energy rates in 30-second windows. No full-model predictions are made here.

## Earlier participants calibrate predictions for later dates

All errors below are mean absolute differences from COSMED in kcal per session. Each person contributes once. The February–July 2025 records provide 30 complete pairs on 19 test dates. The three test groups overlap.

| Minimum labels | Actual labels through | First test | Later people / days | First rule | Raw | Frozen | Daily |
|---:|---|---|---:|---|---:|---:|---:|
| 5 | 5 by 19 Mar | 9 Jun | 25 / 15 | Local median | 22.400 | 63.720 | 26.080 |
| 10 | 10 by 18 Jun | 19 Jun | 20 / 12 | Raw | 21.400 | 21.400 | 22.650 |
| 20 | 22 by 11 Jul | 17 Jul | 8 / 5 | Raw | 19.125 | 19.125 | 20.188 |

The twentieth label arrived on a three-person date. Waiting until that day ended provided 22 outcomes. Comparing rows as a learning curve would mix differences in calibration size and test population. **On the same final eight people** the frozen strategies scored 46.375, 19.125 and 19.125. All daily strategies saw the same history by then, so all scored 20.1875 against raw 19.125.

## Which predictions competed?

For each calibration panel we reproduced the four candidates and tie order from [the original small-panel analysis](../replay.py). Each rule faces one held-out person at a time **within the eligible training history**. Choose the first rule minimizing total absolute error, equivalent to minimizing MAE on the same people. Refit the winning rule on that history.

| Candidate | Formula fit on eligible training people | Test MAE after 5 / 10 / 22 labels, fit once |
|---|---|---:|
| Raw | Use the Pixel total | 22.400 / 21.400 / 19.125 |
| WEEE scale | Multiply by the fixed source factor 4.25614422 | 474.708 / 482.560 / 533.959 |
| Local offset | Add the median of COSMED minus Pixel and floor the prediction at zero | 42.560 / 24.700 / 16.625 |
| Local median | Predict the median COSMED total without using the watch | 63.720 / 47.750 / 25.875 |

The multiplier comes from 273 eligible Apple cycling windows across 16 people in [WEEE](https://doi.org/10.5281/zenodo.6420886). Applying it to a different brand, protocol and energy definition deliberately tests a risky transfer. Its large errors reflect those differences jointly. At the last starting point the offset beat raw on the subsequent eight sessions, but the preceding data selected raw. Choosing the offset after seeing those eight outcomes would give a misleading account of the selector.

**Frozen** holds both the initial rule and its parameters fixed. **Daily** repeats selection and fitting before each new test date using every complete pair from strictly earlier dates. It assumes earlier lab results are available by the next test day, so it uses additional labels as time passes. Everyone on the same date is scored before that date's outcomes enter the history. No fixed label budget is claimed for the daily strategy.

## Can one date explain the result?

Differences below are daily MAE minus raw MAE. Positive values favor raw. The first deletion check removes one day from scoring while holding all past predictions fixed. The second removes a whole day anywhere in the record and repeats the entire analysis, including the calibration cutoff, fitted coefficients and selection. These are sensitivity ranges, not confidence intervals.

| Minimum labels | Main difference | Drop one scored date | Drop any date and rerun | Equal weight per test day |
|---:|---:|---:|---:|---:|
| 5 | +3.680 | +1.042 to +4.250 | +1.229 to +6.042 | +5.467 |
| 10 | +1.250 | +0.278 to +1.842 | +0.868 to +3.250 | +1.250 |
| 20 | +1.063 | +0.071 to +2.286 | 0 to +2.500 | +1.700 |

The earliest frozen decision was fragile. Dropping a date changed the choice from median to raw in three of 19 reruns. For ten labels, four reruns switched from raw to the offset. At twenty labels, all 19 retained raw. The small, changing groups limit any conclusion about future sites or other workouts.

## Source and reproduction

The [pinned CSV](https://github.com/rorylambe/googlepixelwatch-validation/blob/f40a19c56166bec0b5f93c5d9cee96b64483f430/VO2max_EnergyExpenditure_data.csv) has 34 distinct participants and four incomplete energy pairs. We ignore the separate VO₂max eligibility flag. The [authors' notebook](https://github.com/rorylambe/googlepixelwatch-validation/blob/f40a19c56166bec0b5f93c5d9cee96b64483f430/BlandAltman_mae_mape.ipynb) explicitly uses day-first parsing. We parse the lab field `test_date` as D/M/YY, D/M/YYYY or DD-MM-YYYY and merge equivalent spellings of the same date. The date of the watch's VO₂max estimate plays no role.

From the repository root with the project installed, run the following. The three analysis commands also accept `--input PATH` for the same downloaded CSV. Each checks its SHA-256. The default reads it in memory.

```sh
python -m transfer.sources.pixel --check
python -m transfer.sources.calendar_replay --check
python -m transfer.sources.check_calendar_exact
python -m pytest -q transfer/sources/test_calendar_replay.py
```

The [independent calculation](check_calendar_exact.py) rebuilds the date splits, choices, errors and deletion ranges using exact fractions, a separate parser and the archived eight-decimal source multiplier. It checks 90 aggregate values within 0.000002 kcal to allow for the rounded multiplier and published output precision. The main calculation recomputes the multiplier from the original WEEE source table.

[Results](calendar_replay.json) · [Rolling implementation](calendar_replay.py) · [Source and session agreement](README.md)
