# Five misses on a single wearer

[Change the calibration rank](https://limingrui679-design.github.io/deficitlens-apple-watch/bands.html) · [Aggregate results](../showcase/bands.json) · [Replay](bands.py) · [Rank checks](../tests/test_bands.py)

The last recording day contains 114 half-minute windows from two people. Intervals around the frozen Apple model covered 109 windows. All five misses belonged to one wearer. Intervals around raw energy covered every window and were about 53% wider. A high window count can hide a missed session.

## Compare identical windows

The [WEEE archive](https://doi.org/10.5281/zenodo.6420886) supplies seven dates. The [window-close study](forward.md) fixed the training dates and features. Keep that model frozen. Use three subsequent dates for calibration and the final date for testing. No participant crosses any boundary.

| Role | Days | People | Windows |
|---|---:|---:|---:|
| Fit | 3 | 7 | 362 |
| Calibrate | 3 | 8 | 335 |
| Test | 1 | 2 | 114 |

Each person's score is the largest absolute error over their session. Use the eighth smallest of eight calibration scores as a common radius. Truncate each lower endpoint at zero. The table reports the mean interval width in active kcal/min, averaged first within wearer and then equally across the two wearers.

| Estimate | Windows covered | Complete sessions | Mean width |
|---|---:|---:|---:|
| Raw watch energy | 114 | 2 | 12.823 |
| Training median by activity | 109 | 1 | 8.697 |
| Apple model | 109 | 1 | 8.358 |
| Add E4 heart rate at test only | 109 | 1 | 8.358 |
| Add E4 at calibration and test | 109 | 1 | 8.358 |

E4 fills missing Apple heart rate at matching seconds. All other features and the fitted stack stay fixed. Applying the new input policy only at test can shift the score distribution. Matching summary counts here cannot establish equivalence. This is a temporal check in the same study. A separate 16-input replication still needs an independent cohort with aligned reference windows.

## Which unit gets the interval?

Rank the eight calibration maxima together with one future maximum. Under exchangeable people with distinct scores, the chance of covering the complete new session at rank k is k/9. For two future people, pick their positions among ten ranks. Both fit if both positions fall in the first k+1 ranks. This gives C(k+1,2)/C(10,2), or 36/45 at k = 8. Ties at the cutoff count as covered. Chronological drift or a sensor switch can break exchangeability.

A 90% request for one person needs rank 9. With eight calibration people, no finite order statistic meets that request. The highest finite rank supports 8/9 for one person and 8/10 for two together under the stated assumptions. The [historical capped estimate](../docs/methodology.md#conformal-uncertainty) is retained separately.

## Does a narrower band travel to the last day?

Divide each error by one plus the predicted rate, take the same participant maximum and rank, then multiply the cutoff by one plus the new prediction. For the Apple model at rank 8, scaling reduces average width across all 45 ways to reserve two people from 8.467 to 7.699. On the final day it increases width from 8.358 to 8.616 and covers one fewer window.

The 45 pairs reuse ten people. The 36 covered pairs for a fixed scoring rule with distinct maxima follow directly from the rank calculation. Only one pair respects the original time split. The explorer shows all eight ranks and both scale choices without selecting a winner from these comparisons.

## Rebuild

Use the [registered WEEE source](../PROJECT_GUIDE.md#quick-start), Python 3.12 and the archived macOS ARM numerical stack. The replay checks four original point errors to six decimals before producing any intervals. Other numerical environments can change tree splits. The [portability audit](profile/README.md) investigates this separately.

```sh
python -m pip install -c requirements/verified-py312.txt -e . pytest
export DEFICITLENS_WEEE_ARCHIVE=/path/to/dataset.zip
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 python -m transfer.bands --check
python -m pytest -q tests/test_interval_inputs.py tests/test_bands.py
```

For every split a second calculation counts calibration scores strictly below each test maximum. It checks the same decision without selecting a quantile. Source-free tests enumerate future rank positions, perturb hidden labels, exercise ties and changed sensors, and check all 9,900 combinations of 1–100 observations and whole percentages from 1 to 99.
