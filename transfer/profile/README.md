# When another source supplies height and weight but no BMI

**Recomputing BMI preserved the advantage over raw watch energy. Its effect on the model itself changed direction across evaluations.** Refitting with calculated BMI lowered the average error by 0.0093 kcal/min across 17 people held out individually. On ten later participants it raised the error by 0.0051. A training median for each activity family remained competitive in both tests.

[Aggregate results](results.json) · [Profile replay](replay.py) · [Independent clock](clock.py) · [Original benchmark](../../artifacts/verified/report.html) · [Chronological design](../forward.md)

## Change one input at a time

The [WEEE archive](https://doi.org/10.5281/zenodo.6420886) supplies BMI, weight and height as separate fields. We compared the recorded BMI with weight in kilograms divided by squared height in metres, without altering the original table. Of 17 profiles, 14 agreed within 0.05 kg/m² and two differed by more than 0.5. The largest difference was 2.1413. Both larger differences occurred in the later sample. These discrepancies alone cannot identify which measurement was more accurate.

The entries are mean absolute errors in **active kcal/min**, averaged first over windows for each person and then across people. The first column uses 811 windows. The second scores 449 windows on the last four dates.

| Method | Leave one person out | Later dates, at window close |
|---|---:|---:|
| Raw Apple energy | 1.5849 | 1.7928 |
| Median for each activity family, fitted on training data | 0.9644 | 0.9728 |
| Original model, recorded BMI | 1.0316 | 0.9165 |
| Recalculate BMI at scoring only | 1.0349 | 0.9156 |
| Recalculate and round to one decimal at scoring | 1.0347 | 0.9151 |
| Recalculate only differences over 0.5 at scoring | 1.0345 | 0.9169 |
| Recalculate BMI for training and scoring, then refit | 1.0222 | 0.9216 |

At entry, the unrounded substitution changed 26 later predictions by more than 0.1 kcal/min. The maximum change was 0.173. The average error changed by only −0.0010. A small average shift can coexist with substantial changes for individual windows. The 0.5 cutoff is a descriptive sensitivity check on the observed discrepancies. It requires both BMI values and is unsuitable as a rule for an incoming file without BMI.

For the refit, the change in average error relative to the recorded-BMI model ranged from −0.0166 to −0.0008 when dropping a scoring date from the retrospective comparison. On later dates it ranged from +0.0008 to +0.0113. Dropping dates keeps the forecasts fixed. The ranges describe the influence of these seven or four scoring dates, respectively. They have no confidence level. Timing, training size and participant mix all differ between columns.

## Which inputs are available at prediction time?

The [feature list](../../src/deficitlens/schemas.py) contains eight watch summaries, six numeric profile measurements or calculations, sex and activity family. Body fat is measured separately. The model uses the [Mifflin–St Jeor equation](../../src/deficitlens/physiology.py) to estimate resting energy from sex, weight, height and age. BMI enters the model directly. It does not enter the reference calculation. The reference converts oxygen uptake with weight and a 5 kcal/L equivalent, subtracts estimated resting expenditure and floors the result at zero for each second before averaging. Body size therefore influences both predictors and the constructed target. This shared calculation matters when interpreting the apparent value of profile inputs.

The feature matrix excludes measured oxygen uptake, target energy, participant identifiers, protocol intensity, speed and timestamps. Activity family comes from recorded stages. Using it assumes the distinction between rest, cycling and running is known. The comparator uses the same information. The tests replace future labels with missing and extreme values and verify unchanged scoring behavior in a controlled fixture.

- **Participant separation.** Each retrospective fold retains 12 development participants, reserves four for calibration and scores one different person. The point predictors use four participant-grouped inner folds, training-only imputation, the original seeds and no calibration outcomes. The replay checks the locked original targets, raw watch values and individual predictions against the [published ledger](../../artifacts/verified/tables/loso_predictions.csv) to absolute tolerance 0.00001. This study reports point estimates only.
- **Calendar separation.** Sixteen of 17 retrospective development sets include data later than the test participant's first window. The later-date check trains once on the first seven participants over three dates, then freezes the model. All ten subsequent people are new. The shortest gap between participants' reference streams was 1,709 seconds. The 15-second matching tolerance cannot bridge those sessions.
- **Heart-rate timing.** Nearest matching used 398 readings at or past the exclusive window end across 136 windows, counting repeat uses. The chronological check substitutes eligible earlier readings or marks a gap at close. Actual publication latency is unknown. See the [clock comparison](../forward.md).

## Remove dependence on the reference clock

The [original loader](../../src/deficitlens/data/weee.py) joins watch samples onto recorded calorimeter timestamps. A missing timestamp can change a predictor even when the reference value itself never enters the feature matrix. The independent clock expands the recorded activity intervals into one-second ticks, then joins watch energy and heart rate using their timestamps. The watch feature calculation runs without calorimeter readings. Restricting this implementation to the original timestamps reproduces all eight watch features at window close to an absolute tolerance of 1e-11.

Of 24,330 nominal seconds, four early phase endings clipped 21. The protocol grid had 24,309 seconds on the retained windows. The reference clock supplied 24,275. Restoring 34 scheduled seconds changed one or more inputs in 13 of the 16 affected windows. These are scheduled ticks, not imputed reference observations.

| Later-date prediction | Person MAE on scheduled inputs |
|---|---:|
| Raw watch | 1.7973 |
| Original fit with scheduled inputs at scoring | 0.9166 |
| Scheduled inputs during both training and scoring | 0.9189 |
| Scheduled inputs and recalculated BMI at scoring only | 0.9156 |
| Scheduled inputs and recalculated BMI throughout, with refitting | 0.9194 |

The last model improved on scheduled raw energy for all ten later participants, with an average difference of −0.878 kcal/min. Against the activity median, the difference ranged from −0.125 to +0.019 when omitting one scoring date. The model's advantage over this simple comparator remains sensitive to the evaluation dates. Both clock variants retain the same reference-based eligibility rule of at least 21 valid seconds per 30-second window. This isolates predictor construction on matched windows. It leaves the performance of excluded periods unknown.

## Missing values and missing channels

Nearest matching left 469 of 811 windows without a heart-rate reading and 122 with partial coverage. At close the corresponding counts were 501 and 90. Every participant had some observed heart rate. The original coverage feature also preserves incomplete energy coverage in 381 windows.

| Scoring stress with original fit | Leave one person out | Later dates |
|---|---:|---:|
| No HR channel, missing fraction set to one | 1.0464 | 0.9226 |
| No measured body fat | 1.0158 | 0.9136 |
| Neither channel, plus calculated BMI | 1.0369 | 0.9191 |

These interventions apply the training medians to missing numeric fields. The HR stress removes the five value summaries and records complete missingness. An improvement in one aggregate under masking does not establish that a channel is expendable. The combined stress moved 397 individual retrospective predictions by more than 0.1 kcal/min. An external source still needs an independent cohort, native watch timestamps and coverage, compatible profile and activity data, and synchronized calorimetry. This replay uses WEEE throughout.

## Why check two numerical implementations?

The [archived environment](../../artifacts/verified/run_manifest.json) used macOS on Apple silicon. The [first Linux run](https://github.com/limingrui679-design/deficitlens-apple-watch/actions/runs/50499296039/job/155818836561) matched the later-date person errors to six decimals. In the retrospective comparison, 362 of the 811 original predictions differed by more than 0.00001 kcal/min. The largest absolute difference was 0.170582. A fixed seed alone did not reproduce the original table.

One sensitivity test changes just the arithmetic of a single input. The original linear fit uses consecutive indices after dropping missing heart rates. With n readings yᵢ and zero-based indices i, its slope per minute equals

    360 × Σ (2i + 1 − n) yᵢ / [n(n² − 1)]

The [second implementation](portable.py) evaluates that expression as a rational number before converting it to a float. It preserves missing slopes when fewer than two readings remain. Of 336 observed slopes, 115 are exactly zero. A tiny perturbation can split a group of otherwise equal values into different bins in a tree model.

In a local refit, replacing only that slope changed **363 of 811** predictions beyond the same 0.00001 threshold, with a maximum change of 0.150585 kcal/min. Average error across people moved from 1.031555 to 1.029747. The experiment identifies a source of numerical sensitivity. It does not attribute all 362 Linux discrepancies to that source.

The original command and prediction table stay fixed. The workflow reruns the full historical check on macOS ARM. On both systems a separate job step logs the native differences, matches all reference values and raw readings, checks the chronological comparison, then verifies the ordered slope digest and the [new aggregate results](slope.json). A successful second check establishes agreement for that comparison only. Read the native difference count separately.

For the additional comparison the slope digest, keys, counts, clock and sample membership checks are exact. Continuous summary values may differ by one unit in their last published decimal (0.000001). The original historical comparison retains its per-window tolerance and exact report check.

## Reproduce

Use the [pinned Python 3.12 stack](../../requirements/verified-py312.txt) with this repository installed and the original WEEE ZIP. From the repository root, run the following commands.

~~~sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m transfer.profile.replay --input /path/to/dataset.zip --check
python -m transfer.profile.portable --input /path/to/dataset.zip --check
python -m pytest -q transfer/profile/test_profile.py
~~~

The archive must match the [registered digest](../sensors.py). The command also checks the original chronological anchors. It reads local data and writes no participant-level results. The default CI tests use synthetic fixtures and the published aggregates. The [source workflow](../../.github/workflows/weee-profile.yml) runs on relevant changes or by manual dispatch. It uses the project’s registered downloader and the pinned Python stack to refit the models from the public, 651,557,047-byte WEEE archive in temporary storage. It publishes no data artifacts. The source study by Gashi and colleagues is available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) from the linked Zenodo record.
