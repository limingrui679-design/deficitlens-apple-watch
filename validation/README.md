# Can a missing final interval reverse the result?

17 people · 811 windows · 94 unknown tails

Across 90 laboratory bouts, the ensemble reduces absolute error by 1.70 to 2.43 kcal per bout, depending on when each activity ended. During high-intensity running, the watch stays ahead.

![Error reduction by activity, Lower bound (kcal per bout)](comparison.svg)

Thirteen of seventeen people have a positive lower bound. Individual results vary even when the aggregate conclusion survives every admissible duration.

[Interactive comparison](https://limingrui679-design.github.io/deficitlens-apple-watch/stress.html) · [WEEE study records](https://github.com/limingrui679-design/deficitlens-apple-watch/blob/main/PROJECT_GUIDE.md#data-provenance) · [Replay](replay.py) · [All results](results.json)

## How the comparison works

1. Keep the held-out rates for each participant fixed. Use observed 30-second steps inside a bout. Allow its last row to contribute from zero up to 30 seconds, capped at the next observed start. Four early phase transitions tighten this bound.
2. Compute raw absolute error minus ensemble absolute error on integrated energy totals with one shared tail duration. This piecewise-linear difference reaches its extremes at an endpoint or where a signed error vanishes. Check those points and 41 equally spaced durations per bout.
3. Average bouts within person and then people equally. The primary set needs at least one fully timed interval. The second set includes the four additional singletons even at zero duration. Bounds condition on reported rates being constant over each included fragment. Sampling uncertainty is separate.

[Held-out predictions](../artifacts/verified/tables/loso_predictions.csv) · [Bouts and time boundaries](../docs/bout-totals.md)

Run from the repository root.

```sh
python validation/replay.py --check
```

## Results by condition

### 90 timed bouts

Positive values favour the ensemble. Negative values favour the watch. Bars show the most conservative gain for each activity.

| Comparison | People | Lower | No tail | Upper |
|---|---:|---:|---:|---:|
| All activities | 17 | 1.703 | 1.884 | 2.425 |
| Cycle high | 16 | 4.079 | 4.144 | 4.985 |
| Cycle low | 16 | 1.623 | 1.765 | 2.545 |
| Run high | 11 | -1.398 | -0.918 | -0.380 |
| Run low | 15 | 1.484 | 1.946 | 2.567 |
| Sit | 16 | 1.830 | 1.855 | 2.102 |
| Stand | 16 | 1.923 | 1.985 | 2.263 |

### All 94 bouts

Positive values favour the ensemble. Negative values favour the watch. Bars show the most conservative gain for each activity.

| Comparison | People | Lower | No tail | Upper |
|---|---:|---:|---:|---:|
| All activities | 17 | 1.639 | 1.818 | 2.378 |
| Cycle high | 16 | 4.079 | 4.144 | 4.985 |
| Cycle low | 16 | 1.623 | 1.765 | 2.545 |
| Run high | 13 | -1.273 | -0.777 | -0.136 |
| Run low | 15 | 1.295 | 1.756 | 2.379 |
| Sit | 16 | 1.824 | 1.850 | 2.096 |
| Stand | 16 | 1.923 | 1.985 | 2.263 |
