# Can a watch correction travel between labs?

[What does the device add?](signal_value.md) Fit four models on the same people and test whether the right signal reaches the right window. An activity median beats the full Apple model in the leave-one-person-out comparison. The order reverses on later dates. [Inspect both tests and the waist formulas](https://limingrui679-design.github.io/deficitlens-apple-watch/transfer.html?signalRef=median#signals).

[Independent 30-second test at Northwestern](northwestern.md) · Same target, new people and a waist accelerometer. During running, changing the count formula reverses the average effect of correction. [Compare assumptions](https://limingrui679-design.github.io/deficitlens-apple-watch/transfer.html#north).

[Paired watch inputs on later dates](minute.md) · Separate the contribution of heart rate, energy and coverage. Bound the possible 30-second errors when a watch reports only minute totals.

[Does the model still improve at 30 seconds?](split_envelope.md) The frozen model can do better or worse on the same Fitbit minute totals. [Switch between coverage assumptions](https://limingrui679-design.github.io/deficitlens-apple-watch/transfer.html#envelope).

[Stanford paired watches](slade.md) · Compare the same participants across walking and cycling, change the time mix and check a frozen WEEE rule against two baselines on another watch generation.

[Later WEEE dates](forward.md) · Restrict heart rate readings at prediction time and score the next four recording dates against activity-only estimates.

[Dublin treadmill replay](sources/calendar_replay.md) · Leave each new date intact when deciding whether to adjust the Pixel Watch 3. [Data compatibility across studies](sources/README.md)

[Wrist sensor replay](e4.md) · Hold Apple energy fixed and change the availability of heart rate.

[Workload check](protocol.md) · Does the ranking change when cyclists receive the same power setting?

[Third laboratory](bath.md) · Frozen rider rankings across eight activities at the University of Bath.

[Cross-lab ranking](ranking.md) · 41 riders with four devices each · Which rider used more energy when the absolute scales differ?

[Choose on five, score on 25](FIELD_CHOICE.md) · 109 paired outdoor records · [Compare local sample sizes](https://limingrui679-design.github.io/deficitlens-apple-watch/field.html)

[Outdoor follow-up](outdoors.md) · 26 riders with both watches · What can be learned from published errors without knowing their direction?

2 laboratories · 4 watch brands · 41 matched sessions

The frozen cycling correction increases error for all four watches. With ten local reference sessions, a selector avoids that correction in all 300 splits per device. The local median alone still performs best on average.

[How sensitive is that failure to participant selection?](frontier.md) Refitting the correction and reselecting the external panel together gives an exact lower bound on the error increase for each exclusion budget.

![Mean error on held-out sessions, MAE (kcal)](comparison.svg)

The first laboratory estimates active energy in windows. The second reports session energy. Differences in endpoints, protocols and devices can all affect transfer. The second workbook lacks part of the 16-input contract (14 numeric, 2 categorical). [The paired sensor replay](sensors.md) tests the complete estimator inside the first laboratory. Each chart uses its own scale.

[Interactive comparison](https://limingrui679-design.github.io/deficitlens-apple-watch/transfer.html) · [Second laboratory](https://osf.io/tkf2v/) · [Replay](replay.py) · [All results](results.json)

## How the comparison works

1. Use 273 confirmed 30-second intervals from 16 WEEE participants with two cycling intensities. Invert the median participant ratio of watch total to reference total. Keep zero readings and repeat after dropping two participants with a zero phase.
2. Apply the frozen factor to four watches measured on the same 41 people in a different laboratory. Resample both cohorts by participant 3,000 times. Also report the result using all available pairs for each watch.
3. Explore adaptation after seeing the failure. Allocate 5, 10 or 20 target participants for calibration, choose a rule by inner leave-one-out error and score remaining participants. Repeat 300 times per budget with the same splits for every device.

[WEEE](https://doi.org/10.5281/zenodo.6420886) · [Input windows](../artifacts/verified/tables/loso_predictions.csv) · [Kostrna et al.](https://doi.org/10.1371/journal.pone.0353261) · [Download paee.xlsx](https://osf.io/download/tkf2v/) · [Protocol details](../docs/data-cards.md)

Install the repository in editable mode. Low and high use the respective cycling phases. Consensus moves from 1 only as far as both phases support. Local offset uses a median residual. Local median needs no watch. Calibration splits reuse participants and provide an exploratory check. The frozen comparison uses the same watch factor across brands and includes differences in reference definition and protocol. It cannot isolate a device effect.

Run from the repository root.

```sh
export DEFICITLENS_PAIRED_WORKBOOK=./paee.xlsx
python transfer/replay.py --check
```

## Results by condition

### Apple · 10 labels

Each split evaluates 31 people. The selector beats raw on 265/300 splits. Frozen transfer averaged 408.5 kcal and was selected 0 times.

| Comparison | MAE (kcal) | Times chosen |
|---|---:|---:|
| Raw | 31.39 | 25 |
| Local offset | 30.23 | 47 |
| Local median | 21.83 | 228 |
| Selector | 24.39 | — |

### Garmin · 10 labels

Each split evaluates 31 people. The selector beats raw on 300/300 splits. Frozen transfer averaged 584.4 kcal and was selected 0 times.

| Comparison | MAE (kcal) | Times chosen |
|---|---:|---:|
| Raw | 65.77 | 0 |
| Local offset | 48.19 | 8 |
| Local median | 21.83 | 292 |
| Selector | 22.70 | — |

### Samsung · 10 labels

Each split evaluates 31 people. The selector beats raw on 299/300 splits. Frozen transfer averaged 555.0 kcal and was selected 0 times.

| Comparison | MAE (kcal) | Times chosen |
|---|---:|---:|
| Raw | 57.16 | 0 |
| Local offset | 38.18 | 19 |
| Local median | 21.83 | 281 |
| Selector | 23.20 | — |

### Fitbit · 10 labels

Each split evaluates 31 people. The selector beats raw on 242/300 splits. Frozen transfer averaged 321.6 kcal and was selected 0 times.

| Comparison | MAE (kcal) | Times chosen |
|---|---:|---:|
| Raw | 30.33 | 30 |
| Local offset | 32.58 | 24 |
| Local median | 21.83 | 246 |
| Selector | 24.25 | — |

### Apple · 5 labels

Each split evaluates 36 people. The selector beats raw on 217/300 splits. Frozen transfer averaged 408.7 kcal and was selected 0 times.

| Comparison | MAE (kcal) | Times chosen |
|---|---:|---:|
| Raw | 31.34 | 70 |
| Local offset | 32.18 | 52 |
| Local median | 23.19 | 178 |
| Selector | 26.84 | — |

### Garmin · 5 labels

Each split evaluates 36 people. The selector beats raw on 297/300 splits. Frozen transfer averaged 584.7 kcal and was selected 0 times.

| Comparison | MAE (kcal) | Times chosen |
|---|---:|---:|
| Raw | 65.69 | 1 |
| Local offset | 49.79 | 25 |
| Local median | 23.19 | 274 |
| Selector | 25.98 | — |

### Samsung · 5 labels

Each split evaluates 36 people. The selector beats raw on 299/300 splits. Frozen transfer averaged 555.1 kcal and was selected 0 times.

| Comparison | MAE (kcal) | Times chosen |
|---|---:|---:|
| Raw | 57.09 | 0 |
| Local offset | 39.62 | 47 |
| Local median | 23.19 | 253 |
| Selector | 25.91 | — |

### Fitbit · 5 labels

Each split evaluates 36 people. The selector beats raw on 177/300 splits. Frozen transfer averaged 322.1 kcal and was selected 0 times.

| Comparison | MAE (kcal) | Times chosen |
|---|---:|---:|
| Raw | 30.57 | 88 |
| Local offset | 35.09 | 29 |
| Local median | 23.19 | 183 |
| Selector | 27.11 | — |

### Apple · 20 labels

Each split evaluates 21 people. The selector beats raw on 285/300 splits. Frozen transfer averaged 408.5 kcal and was selected 0 times.

| Comparison | MAE (kcal) | Times chosen |
|---|---:|---:|
| Raw | 31.43 | 4 |
| Local offset | 28.87 | 24 |
| Local median | 21.17 | 272 |
| Selector | 22.50 | — |

### Garmin · 20 labels

Each split evaluates 21 people. The selector beats raw on 300/300 splits. Frozen transfer averaged 582.3 kcal and was selected 0 times.

| Comparison | MAE (kcal) | Times chosen |
|---|---:|---:|
| Raw | 65.64 | 0 |
| Local offset | 46.76 | 0 |
| Local median | 21.17 | 300 |
| Selector | 21.17 | — |

### Samsung · 20 labels

Each split evaluates 21 people. The selector beats raw on 300/300 splits. Frozen transfer averaged 553.8 kcal and was selected 0 times.

| Comparison | MAE (kcal) | Times chosen |
|---|---:|---:|
| Raw | 57.20 | 0 |
| Local offset | 37.88 | 1 |
| Local median | 21.17 | 299 |
| Selector | 21.26 | — |

### Fitbit · 20 labels

Each split evaluates 21 people. The selector beats raw on 274/300 splits. Frozen transfer averaged 321.4 kcal and was selected 0 times.

| Comparison | MAE (kcal) | Times chosen |
|---|---:|---:|
| Raw | 30.43 | 13 |
| Local offset | 31.81 | 3 |
| Local median | 21.17 | 284 |
| Selector | 22.06 | — |

### Apple · frozen

Combined multiplier 4.256. The 95% bootstrap range for raw minus corrected error is -750.7 to -70.9 kcal. Local rows use 40 other people.

| Comparison | Mean absolute | Median absolute |
|---|---:|---:|
| Raw | 31.32 | 23.00 |
| Combined | 408.96 | 358.94 |
| Low effort | 369.25 | 321.29 |
| High effort | 539.10 | 482.34 |
| Consensus | 369.25 | 321.29 |
| Local offset | 28.56 | 27.00 |
| Local median | 21.04 | 20.50 |

### Garmin · frozen

Combined multiplier 4.256. The 95% bootstrap range for raw minus corrected error is -1004.0 to -106.2 kcal. Local rows use 40 other people.

| Comparison | Mean absolute | Median absolute |
|---|---:|---:|
| Raw | 65.80 | 52.00 |
| Combined | 584.82 | 554.45 |
| Low effort | 531.34 | 503.13 |
| High effort | 760.07 | 730.40 |
| Consensus | 531.34 | 503.13 |
| Local offset | 44.26 | 43.00 |
| Local median | 21.04 | 20.50 |

### Samsung · frozen

Combined multiplier 4.256. The 95% bootstrap range for raw minus corrected error is -965.9 to -104.5 kcal. Local rows use 40 other people.

| Comparison | Mean absolute | Median absolute |
|---|---:|---:|
| Raw | 57.05 | 45.00 |
| Combined | 554.81 | 553.50 |
| Low effort | 503.68 | 499.51 |
| High effort | 722.37 | 717.48 |
| Consensus | 503.68 | 499.51 |
| Local offset | 38.48 | 36.00 |
| Local median | 21.04 | 20.50 |

### Fitbit · frozen

Combined multiplier 4.256. The 95% bootstrap range for raw minus corrected error is -596.0 to -41.8 kcal. Local rows use 40 other people.

| Comparison | Mean absolute | Median absolute |
|---|---:|---:|
| Raw | 30.51 | 25.00 |
| Combined | 322.49 | 275.31 |
| Low effort | 289.55 | 246.29 |
| High effort | 430.44 | 377.42 |
| Consensus | 289.55 | 246.29 |
| Local offset | 32.70 | 26.00 |
| Local median | 21.04 | 20.50 |
