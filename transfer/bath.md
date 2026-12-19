# Does the rider ranking replicate in a third laboratory?

**Body weight alone still leads on cycling.** In the [first external laboratory](ranking.md), body weight correctly ordered 67.98% of comparable rider pairs. The Apple model scored 67.73%. At Bath, the same comparison was 78.05% against 75.86%. The difference at Bath can change sign when one person is removed.

[Activity comparison](https://limingrui679-design.github.io/deficitlens-apple-watch/transfer.html#bath) · [All 80 estimates](bath.json) · [Study and data](https://doi.org/10.15125/BATH-00248)

## What traveled

The [published WEEE coefficients](https://github.com/limingrui679-design/deficitlens-apple-watch/blob/8f03bb2f81149747a0cfd17b6f693a5192a9d8ec/transfer/rank_fits.json) predate this test. We kept the original ridge penalty, coefficients, device substitution and tie rules. The four inputs are weight, height, age and watch energy. We rank each input within the activity without consulting lab outcomes. The main model learned from lab measurements in WEEE. The other two fitted methods use body variables alone or learn from the original ensemble's held-out predictions.

Cycling is the matching activity. We also applied the coefficients unchanged to seven other structured tasks. The outcome is agreement with the order of COSMED energy totals within a task, expressed as a percentage. Higher values indicate more correctly ordered pairs. A prediction tie counts for half. Reference ties are excluded. There were none in these eight samples.

| Activity | People | Weight | Apple | Apple model | Fitbit | Fitbit model |
|---|---:|---:|---:|---:|---:|---:|
| Cycling | 30 | 78.05 | 74.37 | 75.86 | 49.54 | 59.08 |
| Typing | 28 | 78.17 | 66.14 | 68.52 | 65.74 | 70.37 |
| Dishwasher | 30 | 74.37 | 65.40 | 67.59 | 70.57 | 67.59 |
| Sweeping | 30 | 71.38 | 73.91 | 67.82 | 67.47 | 66.21 |
| Stairs | 30 | 80.34 | 62.64 | 70.57 | 80.57 | 79.54 |
| Walking | 30 | 79.66 | 74.25 | 72.41 | 77.13 | 71.49 |
| Load Carriage | 27 | 76.21 | 80.48 | 74.64 | 80.06 | 72.08 |
| Jogging | 30 | 82.87 | 74.02 | 74.02 | 74.48 | 76.09 |

For every activity, keep participants with both watches, COSMED and all three body measures. This drops two rows for typing and three for load carriage. The same people performed several activities. Treat the seven additional rows as exploratory comparisons. For example, both raw watches outperform the fitted rules on load carriage. Averaging across activities would obscure the change of direction.

## How stable is the cycling result?

We resampled the 30 people 4,000 times with replacement, recomputing ranks within each draw and keeping both devices and the criterion together. The 435 pairs share participants. All intervals are pointwise percentile ranges conditional on the published fit. The final column drops each person in turn. Positive values favor the fitted model.

| Model relative to | Difference (points) | 95% interval | Leave-one-out range |
|---|---:|---:|---:|
| Apple reading | +1.49 | −8.65 to +11.20 | −0.86 to +3.57 |
| Weight, Apple model | −2.18 | −13.10 to +8.11 | −4.06 to +0.37 |
| Fitbit reading | +9.54 | −2.49 to +20.38 | +6.65 to +11.58 |
| Weight, Fitbit model | −18.97 | −35.31 to −5.01 | −21.92 to −15.89 |

Weight is an important comparator whenever the target is **total** energy. These rankings cannot determine absolute calorie error, the effect of body weight on expenditure, or the accuracy of the full 30-second estimator. Bath provides activity totals. Its free-living daily reference and recovery blocks are outside this comparison.

## Reproduce

```sh
curl -fLsS --retry 3 'https://researchdata.bath.ac.uk/248/1/PlosOne%20dataset.xlsx?download=1' -o bath.xlsx
python -m transfer.bath bath.xlsx --check
python -m transfer.check_bath_exact bath.xlsx
```

Both scripts check the workbook and coefficient hashes. The independent check uses pairwise comparisons and exact fractions to rebuild every point estimate. Only aggregate results are published here.

**Source.** Chowdhury, E. (2017). [Assessment of laboratory and daily energy expenditure estimates from consumer multi-sensor physical activity monitors](https://researchdata.bath.ac.uk/248/). University of Bath Research Data Archive. [Protocol](https://doi.org/10.1371/journal.pone.0171720). We matched rows, ranked measurements and calculated the model comparisons and resampling intervals above.
