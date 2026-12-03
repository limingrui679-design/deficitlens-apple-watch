# Changing watches during a cycling study

**Decision.** A study site has a correction measured with one device. Does using it on another watch improve session energy estimates for a new participant? Use the public Kostrna et al. experiment: each person completed one recumbent cycling bout with Apple Watch Series 8, Samsung Galaxy Watch 5, Garmin Forerunner 955 and Fitbit Sense 2 worn together, plus a COSMED K5. The release gives the four device estimates and a common reference in kcal per session. [Paper](https://doi.org/10.1371/journal.pone.0353261) · [OSF workbook](https://osf.io/tkf2v/)

## Evaluation design

1. Follow the source analysis script's main inclusion: exclude subject 58 globally and retain paired nonmissing readings. Use the same complete four-device panel for every direction in the primary comparison. For a second, pair-specific comparison retain all eligible participants with a source reading, a target reading and the reference. Keep reported device readings, including outliers. Record missingness and cohort sizes.
2. Hold out one participant and all of that person's readings. On the remaining participants estimate the source offset as the median of K5 minus the source watch. This constant minimises total absolute residual error in the training set. Freeze it, add it to the held-out person's target watch reading, and bound predicted energy below by zero. No test-person source reading, reference, body composition or demographic data enters this prediction.
3. Compare transferred, uncorrected and target-specific corrections on exactly the same test sessions. Also forecast the median of the other participants' K5 values without using a watch. Under a fixed exercise protocol this can be a competitive baseline. Repeat for all ordered device pairs, including the four same-device comparators.
4. The primary metric is mean absolute error in kcal per session, giving one vote to each observed person. Report median signed error and the count of sessions where the transfer improves, ties or worsens absolute error against raw. For each pair, drop each participant in turn from the full panel, refit every training fold and recompute the paired mean change in absolute error. The resulting minimum and maximum measure dependence on individual participants.
5. This is a new one-feature rule and a test of device exchange within one experimental cohort. The frozen WEEE window-level ensemble requires heart-rate, observation-quality and activity features unavailable in this release. Its original transfer gate remains applicable.

## What happened when the watch changed?

The experiment enrolled 58 people. The source script excludes one person globally; five further people lacked the criterion. Among the remaining 52, 41 had all four watches recorded. The table reports held-out mean absolute error (kcal per session) for those same 41 people. Each source row uses a median training offset learned with the named watch.

| Training rule | Apple test | Garmin test | Samsung test | Fitbit test |
| --- | ---: | ---: | ---: | ---: |
| Use test watch as read | 31.32 | 65.80 | 57.05 | 30.51 |
| Correct using Apple | 28.56 | 51.93 | 42.59 | 37.56 |
| Correct using Garmin | 39.60 | 44.26 | 35.89 | 57.49 |
| Correct using Samsung | 38.54 | 46.28 | 38.48 | 55.10 |
| Correct using Fitbit | 32.72 | 68.28 | 59.50 | 32.70 |
| Predict other participants’ median K5 | **21.04** | **21.04** | **21.04** | **21.04** |

Four of the 12 cross-brand directions improved on the raw target reading for this panel. For instance, the Apple offset reduced Garmin error by 13.88 kcal on average (34 of 41 improved). Applying the same Apple-trained corrections to Fitbit raised error by 7.05 kcal (13 of 41 improved). Dropping any one participant and refitting both analyses left these directions intact. When using all eligible pairs, the Apple-to-Garmin gain was 16.02 kcal across 51 people and the Apple-to-Fitbit loss was 5.82 kcal across 44. Two smaller comparisons with Fitbit as the source changed direction under the pair-specific inclusion rule. [All 32 comparisons](../artifacts/verified/tables/device_switch.csv) · [Sample accounting](../artifacts/verified/tables/device_switch_counts.json)

The no-watch median beat every device-offset rule in the common panel. A common, tightly prescribed cycling bout makes typical session energy a strong forecast. The finding supports benchmarking against protocol demand when assessing new watches. Free-living activities entail different workloads and need another test. The analysis estimates session energy errors; its comparison units are distinct from the 30-second WEEE ensemble's kcal/min.

## Reproduce

From a checkout with the project and its development dependencies installed, download the authors’ workbook and set `DEFICITLENS_PAIRED_WORKBOOK` to its local path. The analysis verifies its published SHA-256 hash and writes only aggregate results.

```sh
python -m deficitlens.evaluation.device_switch "$DEFICITLENS_PAIRED_WORKBOOK" --output /tmp/device-switch-results
python -m pytest -q tests/test_device_switch.py
```

The source test reads the original workbook independently and uses array masks to recompute the training medians, held-out predictions, error counts and every delete-and-refit sensitivity result.
