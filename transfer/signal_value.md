# What does the device add beyond a physical profile?

**The easiest benchmark to beat is the raw watch.** On 811 WEEE windows, average absolute error fell from 1.585 to 1.032 active kcal/min. Against the same learning procedure using only physical traits and activity, the gain shrank to 0.026. A lookup using just the activity family had the lowest average error, 0.964. The full model beat that lookup on later dates. Either comparison with the lookup can reverse when one person is omitted.

[Change the comparison](https://limingrui679-design.github.io/deficitlens-apple-watch/transfer.html?signalRef=median#signals) · [Aggregate scores](signal_value.json) · [Replay](signal_value.py) · [Independent checks](test_signal_value.py)

## What each model knows

Mass converts relative oxygen uptake to an absolute rate. Estimated resting expenditure is subtracted to express active energy. A model with access to both, as well as the known activity, can approximate part of the reference even when the watch provides no signal. The four fits below isolate how much predictive performance changes as the inputs expand.

| Inputs | Available to the model | Additional information |
|---|---|---|
| 8 | Profile and activity | Mass, height, age, BMI, body fat, estimated resting rate, sex and broad activity |
| 10 | Add coverage | Fraction of seconds with energy recorded and fraction missing heart rate |
| 11 | Add energy | Active energy rate from the device |
| 16 | Full model | Mean, spread, range, slope and normalized mean heart rate |

For each split the fits use identical people, outcomes, four participant-grouped inner folds, seeds and learner settings. Ridge, Extra Trees and histogram gradient boosting produce out-of-fold predictions to estimate convex stacking weights. Each pipeline learns imputation on its own training data. The model receives no identity, exact exercise stage, speed, time, oxygen uptake or test labels. Retained features follow the full model’s column order. The changes below are descriptive. Relearning weights and tree splits can change a prediction even when an added channel has no variation in the test lab.

## Same lab, two evaluation designs

Each cell is mean absolute error in active kcal/min, first averaged across each person's eligible 30-second windows, then equally across people. The lookup uses only the training median for rest, cycling or running. Every method sees the same windows in each row. Lower is better.

| Apple Watch | People | Windows | Raw | Lookup | Profile | + Coverage | + Energy | Full |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Held-out people | 17 | 811 | 1.585 | **0.964** | 1.058 | 1.061 | 1.068 | 1.032 |
| Cycling | 16 | 305 | 2.184 | **1.451** | 1.503 | 1.523 | 1.532 | 1.455 |
| Running | 16 | 198 | 2.604 | 1.784 | **1.712** | 1.748 | 1.769 | 1.736 |
| Rest | 16 | 308 | 0.632 | **0.086** | 0.197 | 0.184 | 0.201 | 0.180 |
| Later dates | 10 | 449 | 1.793 | 0.973 | 0.996 | 0.973 | 0.943 | **0.917** |
| Cycling | 9 | 175 | 2.501 | 1.761 | 1.712 | 1.675 | 1.678 | **1.662** |
| Running | 9 | 99 | 2.906 | 1.758 | 1.348 | 1.389 | 1.367 | **1.310** |
| Rest | 9 | 175 | 1.014 | **0.095** | 0.129 | 0.149 | 0.141 | 0.131 |

* **Leave one person out.** In each of 17 folds, the same 12 participants train every model and supply the lookup. Four remain reserved for the original interval calibration. The held-out participant supplies only evaluation windows. Nearest heart rate readings can fall up to 15 seconds beyond the window. This is a retrospective comparison.
* **Freeze at the third date.** Fit on 362 windows from seven people. Evaluate on 449 windows from ten different people across the next four dates. Heart rate matching stops at each window’s close. This [calendar split](forward.md) reuses WEEE participants from the preceding analysis. It changes both the fit and the timing rule, so it cannot identify an effect of time alone.

| Full minus comparator | People with lower error | Difference | Omit one person | Omit one recording date |
|---|---:|---:|---:|---:|
| Held-out vs. profile | 11/17 | −0.026 | −0.108 to +0.008 | −0.113 to +0.033 |
| Held-out vs. lookup | 7/17 | +0.067 | −0.011 to +0.123 | −0.011 to +0.123 |
| Later vs. profile | 5/10 | −0.079 | −0.099 to −0.001 | −0.114 to −0.004 |
| Later vs. lookup | 6/10 | −0.056 | −0.106 to +0.015 | −0.132 to +0.015 |

A negative difference favors the full model. Differences use paired, unrounded losses, with ties within 1e−10. Omission ranges drop one evaluation cluster at a time and keep predictions fixed. They quantify sensitivity to who is scored, with no claim of population coverage. The JSON also reports the alternative average that weights windows equally.

## Does the right signal reach the right window?

Keep each person's profile, activity and fitted model fixed. Move all eight device fields together among that person’s windows in the same activity family. The model then produces a permutation of its original predictions. For a block of size n, each observed target has probability 1/n of receiving each prediction. Averaging all n² absolute differences gives the exact expected error over uniform permutations, including the original order. The code checks that the non-device inputs stay constant. A second version restricts swaps to the same exercise stage, keeping sitting separate from standing and high intensity separate from low intensity.

| WEEE test | Aligned | Within family | Within stage | Increase at fixed stage |
|---|---:|---:|---:|---:|
| Held-out people | 1.032 | 1.123 | 1.047 | +0.015 |
| Later dates | 0.917 | 0.940 | 0.924 | +0.008 |

Moving signals across intensity or posture changes the comparison substantially. Once the stage stays fixed, alignment still helps on average. The held-out stage difference favors alignment for 13 of 17 people. This retrospective diagnostic uses the observed signal distribution. It imposes no independence assumption on successive windows and supplies no permutation p-value.

## One waist sensor, two scoring formulas

The [Northwestern replay](northwestern.md) trains each model on all 17 WEEE participants once. Freedson and VM3 transform the **same ActiGraph waist counts** into two energy estimates. These rows share people, time windows and cart targets. The study provides no matched Apple Watch channels. The full input contract uses WEEE medians for body fat and five heart rate summaries. Energy coverage and heart rate missingness both equal one for every window. An apparent gain from the coverage-only fit therefore cannot be attributed to variation in sensor availability here.

| Waist recording | People | Windows | Raw | Lookup | Profile | + Coverage | + Energy | Full | Within-family shuffle |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Freedson · running | 15 | 130 | 2.609 | 2.620 | 3.477 | 3.485 | 2.386 | 2.433 | 2.546 |
| VM3 · running | 15 | 130 | 2.136 | 2.620 | 3.477 | 3.485 | 2.533 | 2.511 | 2.564 |
| Freedson · recovery | 21 | 2,154 | 0.625 | 0.610 | 0.628 | 0.499 | 0.546 | 0.609 | 0.609 |
| VM3 · recovery | 21 | 2,154 | 0.610 | 0.610 | 0.628 | 0.499 | 0.546 | 0.606 | 0.607 |

The full model improved on the profile for 13 of 15 runners under each formula. Against the raw waist estimate the change was −0.176 for Freedson and +0.375 for VM3. Even the Freedson advantage disappeared after the first two minutes were excluded in the original replay. Recovery periods can span multiple logged breaks and remain separate from running. The groups overlap. Changes in population, protocol, device and missing channels travel together in this experiment.

## Reproduce

Use Python 3.12 and the repository’s [verified dependencies](../requirements/verified-py312.txt). Download [WEEE](https://doi.org/10.5281/zenodo.6420886) and [Northwestern](https://doi.org/10.5281/zenodo.14858226) outside the repository. The script checks both SHA-256 values before loading data, repeats the cross-study profile screen and emits aggregates only. The original [inclusion and timing checks](northwestern.md) apply throughout.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  python -m transfer.signal_value --weee /path/to/dataset.zip \
  --input "/path/to/Phase 2 - Data.zip" --check
python -m pytest -q transfer/test_signal_value.py
node --test tests/signal-value.test.mjs
```

The replay checks all 811 saved targets, raw watch rates and full predictions by participant, activity and start time within 1e−7 kcal/min. It also checks the previously published calendar and waist results at six decimals. Without archives the tests reconstruct the training-only medians and full-model scores from the released WEEE evaluation, enumerate small permutations, verify feature isolation and check all 80 interactive comparisons. The CI jobs run these offline checks and compare the two aggregate files byte for byte.
