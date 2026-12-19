# What changes at the same cycling workload?

**In the Bath study, the Apple model ranks 134 of 210 pairs correctly at the same workload. Body weight alone scores 133½.** The apparent reversal from the pooled comparison rests on half a pair. A tie earns half credit. An interval from resampling people includes both positive and negative differences.

[Change the comparison mix](https://limingrui679-design.github.io/deficitlens-apple-watch/transfer.html#protocol) · [Counts and uncertainty](protocol.json) · [Run the analysis](protocol.py) · [Independent arithmetic](check_bath_exact.py)

## A comparison that changes the question

The [Bath protocol](https://doi.org/10.1371/journal.pone.0171720) assigned 75 W to the 15 women and 100 W to the 15 men for ten minutes of cycling. We mapped the published groups to those prescribed settings. The workbook gives activity totals, so this comparison cannot verify each rider's delivered power. Power and group membership vary together. Neither can be isolated as the cause of a difference.

This follow-up uses exactly the [previously published model and comparison](https://github.com/limingrui679-design/deficitlens-apple-watch/tree/0c16e9a67939ad95afac390c3f3d2239ea4eefea/transfer). Rank inputs once over all 30 riders. Compare the same scores with the COSMED order, splitting the pairs after prediction. Sex and workload never enter the four inputs. The workbook provides 105 pairs per setting and 225 between settings. Every method sees the same pairs.

| Cycling pairs | Pairs | Weight | Raw Apple | Apple model | Raw Fitbit | Fitbit model |
|---|---:|---:|---:|---:|---:|---:|
| 75 W only | 105 | 62.86% | 60.00% | 62.86% | 42.86% | 49.52% |
| 100 W only | 105 | 64.29% | 58.57% | 64.76% | 60.95% | 70.48% |
| Same power | 210 | 63.57% | 59.29% | 63.81% | 51.90% | 60.00% |
| Different power | 225 | 91.56% | 88.44% | 87.11% | 47.33% | 58.22% |
| All | 435 | 78.05% | 74.37% | 75.86% | 49.54% | 59.08% |

With different settings, weight leads the Apple model by ten correct pairs. That accounts for the entire pooled lead of nine and a half. At the same setting, the Apple model gains **0.24 percentage points** (95% interval −16.67 to +15.98). Leaving one rider out changes the estimated difference to between −3.32 and +3.32 points. The data offer little basis for choosing the Apple model over weight on this task.

### A precise threshold for this sample

Let p be the weight given to comparisons across settings. Keep the two measured within-stratum rates fixed. The Apple model's score minus the weight score is

```text
(1 − p) × (0.5 / 210) + p × (−10 / 225).
```

It is zero at **3/59 (5.08%)**. The observed mix is 225/435 (51.72%). The threshold describes a reweighting of recorded pairs. It is sensitive to the tiny within-setting difference. It cannot estimate a future population's break-even point.

### Check the same people in another activity

During jogging everyone received the same treadmill speed of 8.4 km/h. We kept the cycling groups as an exploratory check. Weight still ordered more pairs across groups (92.00%) than within groups (73.10%). The Apple model reached 81.78% and 65.71%, respectively. A common treadmill speed does not guarantee the same physiological demand. This comparison helps explain why the cycling contrast alone cannot identify a power effect.

### Verification

For the uncertainty intervals, sample 15 people with replacement within each of the original groups. Recalculate input ranks across all 30 sampled people, then score all devices on that draw. Repeat 4,000 times. The intervals are pointwise percentile ranges conditional on the frozen fit and the fixed group sizes. The [earlier pooled intervals](bath.md) resample all riders without imposing group counts. Reference ties, including repeated observations of one person, do not enter a denominator. The deletion analysis removes each person once and recomputes all ranks.

The independent script derives signed ranks from pair counts, computes model scores as exact fractions and reconciles 48 group counts across both activities with the original 80 agreement estimates.

```sh
python -m transfer.protocol bath.xlsx --check
python -m transfer.check_bath_exact bath.xlsx
python -m pytest -q tests/test_protocol.py
```

[Workbook download and checksum instructions](bath.md#reproduce). Source data from E. Chowdhury (2017), [University of Bath Research Data Archive](https://doi.org/10.15125/BATH-00248). Only aggregate results are included.
