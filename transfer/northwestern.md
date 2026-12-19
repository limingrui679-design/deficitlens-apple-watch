# Does the Apple calibration travel to a waist sensor?

**Keep the original ActiGraph estimate as a running benchmark.** A WEEE-trained correction lowered mean absolute error for one of two ActiGraph scoring rules. That small advantage reversed when we removed the first two minutes of each bout. Both running intervals included zero. Twenty of the 21 people tested had a BMI outside the training range.

We used the same 30-second active energy target throughout. Northwestern recorded waist counts and breath-by-breath oxygen consumption. The original training lab recorded Apple Watch signals. This comparison measures how a frozen model behaves when the population, sensor, activity protocol and channel availability change together.

## What changed on matched windows?

Mean absolute error in kcal/min. Each participant contributes equally within an activity. Recovery intervals remain separate because the source lab used seated and standing rest, while Northwestern participants rested between physical tasks.

| Activity | Scoring rule | Raw | Original stack with missing channels | Nine-input stack | WEEE activity median |
|---|---|---:|---:|---:|---:|
| Running · 15 people · 130 windows | Freedson | 2.609 | 2.433 | 3.360 | 2.620 |
| Running · 15 people · 130 windows | VM3 | 2.136 | 2.511 | 3.405 | 2.620 |
| Recovery · 21 people · 2,154 windows | Freedson | 0.625 | 0.609 | 0.624 | 0.610 |
| Recovery · 21 people · 2,154 windows | VM3 | 0.610 | 0.606 | 0.623 | 0.610 |

Freedson and VM3 score the same accelerometer epochs. Each window counts once. The running and recovery groups overlap.

| Running comparison | Change in MAE | Paired 95% interval | People with lower error | Leave-one-person-out range |
|---|---:|---:|---:|---:|
| Original stack minus Freedson | −0.176 | −1.236 to +0.917 | 8 of 15 | −0.467 to +0.043 |
| Original stack minus VM3 | +0.375 | −0.524 to +1.260 | 5 of 15 | +0.124 to +0.604 |

We resampled whole participants 10,000 times, carrying each person's paired errors together. The intervals describe variation across these participants under the fixed source fit. Omissions drop one test person at a time. No target data enter training, selection or imputation.

### Timing and energy conventions matter

* After the [study’s two-minute transition period](https://doi.org/10.1038/s41598-025-99963-0), 12 people contributed 72 running windows. Calibration raised MAE from 2.450 to 2.723 for Freedson and from 1.927 to 2.747 for VM3.
* On the same 102 interior running windows, moving the Freedson input 15 seconds earlier changed the error difference from −0.104 to +0.089 kcal/min. The primary analysis uses the recorded clocks. No shift was selected to maximize agreement.
* ActiGraph records zero kcal below the observed count thresholds. The primary calculation uses its exported values directly. Subtracting estimated resting expenditure once and flooring the result at zero as an alternative convention gave running differences of +0.102 and +0.586 kcal/min.
* The [aggregate report](northwestern.json) includes four-second interpolation gaps, complete 30-second coverage, dated activity logs and directly measured absolute oxygen uptake. Each diagnostic has its own denominator. Among the 39 running windows with complete reference coverage, mean error rose after calibration for both scoring rules.

## Data and screening

[Wei et al., Northwestern in-lab dataset](https://doi.org/10.5281/zenodo.14858226) · 12 February 2025 · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · [study](https://doi.org/10.1038/s41598-025-99963-0). We aligned and summarized the public files independently. The original authors assessed wrist movement and METs. Here the model input comes from their waist-worn ActiGraph. The Fossil watch's optical waveform is not a validated heart-rate series.

1. We checked all 26 folders. The AGD settings contained 21 distinct ages, 25 weights, 12 heights and both sex codes. All 26 combinations were unique. The maximum discrepancy between recorded mass and each person's median mass inferred from paired absolute and mass-normalized oxygen uptake was 0.272% after rounding upward. No external profile was within one year, two centimeters and two kilograms of a WEEE profile simultaneously. Separate study origins and this overlap check support cohort separation. Anonymous metadata cannot prove identity.
2. We required a common date across cart and ActiGraph, and a matching log date when supplied. Two dates conflicted. Two other records had a discontinuity between cart time and elapsed time. One clock moved backwards. The 21 remaining recordings entered the activity screen.
3. We used only the logged treadmill run and recovery periods. The study’s inclusion flags removed four runs and eleven rest periods. We excluded two more run entries with notes referring to walking. We stopped at the earliest of the planned end, actual stop, five minutes or the next logged activity. The analysis concerns scheduled exercise bouts and makes no claim about individual gait or compliance.
4. We aligned 2,540 non-overlapping, full 30-second windows to the start of each eligible period. We required every waist epoch. We averaged simultaneous breaths and interpolated positive oxygen values onto a one-second grid **within each window**, with no extrapolation and no gap above six seconds bridged. The 70% support rule requires 21 measured or bracketed seconds. It removed 256 windows. A stricter replay shortens the allowable gap to four seconds.
5. The reference follows [WEEE](https://doi.org/10.5281/zenodo.6420886). Convert mL/kg/min to L/min using the recorded mass, multiply by five kcal/L, subtract Mifflin–St Jeor resting kcal/day divided by 1,440, floor each supported second at zero and average. The same comparison using direct L/min checks sensitivity to mass rounding.

## Model and input checks

The [replay](northwestern.py) uses the repository configuration and cross-fits the stack on 811 WEEE windows from 17 people, using four participant-grouped inner folds. The full source fit stays fixed for both scoring rules. Its 16-column contract contains nine shared inputs, an HR missing fraction of one and six unavailable inputs.

* **Shared fields** include energy rate and observed fraction, weight, height, age, BMI, estimated resting expenditure, sex and activity family. Every second has a recorded value, including zeros. We convert kcal per epoch to kcal/min by doubling the sum over 30 seconds.
* **Unavailable fields** include body fat and five HR summaries. These remain missing until each fitted pipeline applies its own WEEE medians. The nine-input alternative refits the same architecture on WEEE after dropping all HR fields and body fat. Neither analysis reconstructs pulse rates from optical data.
* **Units** were verified for 371,122 one-second epochs per scoring rule. We reconstructed the exported kcal from the raw vertical count or three-axis Euclidean norm scaled to counts/min and the recorded mass in kg. At 1,952 counts/min and above, the vertical formula is `(0.00094 × counts + 0.1346 × kg − 7.37418) / 60`. At 2,453 counts/min and above, VM3 uses `(0.001064 × counts + 0.087512 × kg − 5.500229) / 60`. Lower counts produce zero for these exports. All results agree within 0.000501 kcal. This checks scale and file pairing. It cannot guarantee equivalence to Apple active energy.

## Reproduce

Use Python 3.12 and the project dependencies. Keep both original ZIPs outside the checkout. From the repository root, supply the [WEEE ZIP](https://zenodo.org/records/6420886) and [Northwestern ZIP](https://zenodo.org/records/14858226). The script verifies SHA-256 before loading either archive and emits only aggregate statistics. The tests run offline without the ZIPs.

```sh
python -m pytest -q transfer/test_northwestern.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  python -m transfer.northwestern --weee /path/to/dataset.zip \
  --input "/path/to/Phase 2 - Data.zip" --check
```
