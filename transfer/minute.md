# How much does the energy channel matter?

A frozen model trained on seven Apple Watch users had mean absolute error of **0.998 kcal/min** on ten later participants. Changing the heart-rate stream alone moved that figure to 0.996. Changing the calorie input and its availability flag moved it to **0.890**. The gain depends on how the watch reports low expenditure.

[Compare the signals](https://limingrui679-design.github.io/deficitlens-apple-watch/transfer.html#minute) · [Full paired estimates](minute.json) · [Replay code](minute.py) · [Independent lab](northwestern.md)

## One minute, one reference, two watches

The [WEEE archive](https://doi.org/10.5281/zenodo.6420886) includes Apple Watch and Fitbit Sense streams from the same lab. Each minute needs 60 distinct seconds, one person, one phase and complete oxygen-based reference data. This stricter clock leaves 334 minutes. We refit the 16-input architecture on 146 minutes from the first three dates, with inner fits grouped by person. The remaining 188 minutes span four later dates and ten different people. Score each person's mean absolute error first, then give each person equal weight. All comparisons within a panel share the same rows.

| Inputs or baseline | Mean absolute error, active kcal/min |
|---|---:|
| Apple energy as recorded | 1.728 |
| Fitbit energy after estimated rest | 1.089 |
| Training median by activity | 1.013 |
| Apple model | 0.998 |
| Substitute Fitbit heart rate only | 0.996 |
| Substitute Fitbit energy only | 0.893 |
| Substitute heart rate and the availability flag | 0.994 |
| Substitute Fitbit energy and its availability flag | 0.890 |
| Change the availability flag alone | 0.998 |
| Substitute both signals, retain Apple's coverage fraction | 0.898 |
| Substitute both signals and change the flag | 0.894 |
| Retrain on Fitbit using the same early participants | 0.987 |

Six of ten people improved with both signals switched. Omitting one scoring date at a time gives changes of −0.141 to −0.049 kcal/min. Removing 67 minutes at the training minimum of 0.98 kcal leaves 121 minutes from nine people. Error falls from 1.496 to 1.442, but the date-deletion range now runs from −0.087 to **+0.008**. These are sensitivity checks. A low reading can reflect genuine rest and the exclusion changes the population.

## Timing and units

- Match on the recorded wall clock with no time-zone offset. Use the nearest heart-rate reading within 15 seconds for each second, with a backward fallback if a reading would fall at or beyond the window close. A prior reading can carry into the window. Seven test minutes contain no native Fitbit heart-rate sample and six have no aligned reading. Restricting the panel to aligned heart rate leaves 182 minutes.
- The main conversion treats each Fitbit calorie entry as a minute total beginning at its timestamp. Subtract the participant's estimated Mifflin resting kcal/day divided by 1,440 and clip at zero. A reported value sets availability to one. A minute value gives no direct evidence of continuous wear. [Fitbit's intraday notes](https://dev.fitbit.com/build/reference/web-api/intraday/get-activity-intraday-by-date-range/) describe resting estimates. We do not observe a native active/rest split.
- The controls also test an offset of 0.98, no resting subtraction, and the convention that each label ends its minute. These use the same model and test rows. No later labels select the convention.

## What can a 30-second comparison establish?

The reference and heart-rate streams support both halves of each minute. Fit on 292 half-minutes, then score 376. Replacing heart rate alone changes model error from 0.991 to 0.987 kcal/min. Fitbit supplies only the minute calorie value.

For converted minute rate m, any nonnegative half-minute rates x and 2m − x preserve that total. Given half-minute references a and b, the smallest possible average absolute error is |m − (a + b)/2|. Dividing the total proportionally to a and b attains it. When both are zero, any division works. Convexity puts the maximum at x = 0 or x = 2m. Each minute can attain its bounds independently. Averaging first within people yields **1.089 to 3.021 kcal/min** for the converted Fitbit reading. These bounds concern the raw input only. No half-minute calorie trajectory was inferred.

[What changes after calibration?](split_envelope.md) The fitted 30-second model can improve or worsen under different divisions of these same minute totals. The [interactive comparison](https://limingrui679-design.github.io/deficitlens-apple-watch/transfer.html#envelope) separates that question from the raw-reading error.

## Reproduce

Use the repository's pinned transfer environment and the original WEEE ZIP. The program checks its digest and compares the full output with the published JSON.

```sh
export DEFICITLENS_WEEE_ARCHIVE=./dataset.zip
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m transfer.minute --check
python -m pytest -q tests/test_minute.py
cmp transfer/minute.json showcase/minute.json
```
