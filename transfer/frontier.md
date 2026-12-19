# Could a different mix of participants rescue the correction?

The [original comparison](README.md) measured how a single cycling multiplier travels between laboratories. Here we deliberately favour that correction: refit on any subset of WEEE riders, then choose the external sessions where that refit does best relative to the raw watch. Both methods are scored on identical target sessions.

## How much selection would it take?

Keep at least **8 of 16 source riders**. Even the most favourable **31 of 41 external sessions** leave a sizeable penalty on every device. Each entry below is the smallest possible corrected minus raw mean absolute error in kcal/session; positive favours raw. Each brand and column can choose a different subset.

| Device | All 41 | ≥31 | ≥21 | Fewest target exclusions permitting a win |
|---|---:|---:|---:|---:|
| Apple | +62.09 | +48.70 | +36.49 | 36 |
| Garmin | +93.27 | +77.71 | +65.65 | 39 |
| Samsung | +90.72 | +80.61 | +70.73 | No win, even retaining just one |
| Fitbit | +34.51 | +14.83 | −5.01 | 18 |

For Fitbit the best difference is +1.50 kcal after up to 17 exclusions and −0.62 after 18. With **all** 41 external sessions retained, every brand needs at least 13 of the 16 source riders excluded before the correction can win. These are selection thresholds in observed data, not recommended exclusions or confidence bounds.

As a missing-device sensitivity check, use every available reference pair per brand instead of requiring all four watches. At the same 8-source / 10-target exclusion limits the minimum penalties are +50.19 (Apple, n=52), +85.26 (Garmin, n=51), +84.42 (Samsung, n=50) and +19.75 (Fitbit, n=44).

## Exact search

1. **Refit on the source.** Pool both cycling intensities within each person over the same 273 verified intervals. Take the reciprocal of the median watch-to-reference ratio for each eligible subset. For a minimum size m, examining sizes m and m+1 suffices: repeatedly dropping the smallest and largest ratios preserves the median. A middle rank or pair is feasible whenever there are enough observations on both sides. At m=8 there are 53 distinct multipliers; the smallest is 1.6033.
2. **Bound external error.** For each multiplier f and session with watch value x and reference y, compute |fx − y| − |x − y|. Sort these paired differences. The mean of the k smallest minimises the difference over all selections of at least k sessions: adding another value cannot decrease this mean. Take the minimum across feasible refits. This preserves pairs and avoids enumerating 2⁴¹ target subsets.
3. **Check the algorithm.** The tests independently enumerate all 65,535 nonempty source subsets, compare the two-dimensional search with brute force on a small example, and recover the published full-panel errors with no exclusions.

The target labels deliberately enter this worst-case diagnostic. It is a retrospective check on a scalar rule, not a new predictive model. The [external workbook](https://osf.io/tkf2v/) lacks the 30-second inputs needed for a full ensemble test. Differences in endpoints and cycling protocols remain even after case deletion.

## Reproduce

Install the package from the repository root. The [source predictions](../artifacts/verified/tables/loso_predictions.csv) come from [WEEE](https://doi.org/10.5281/zenodo.6420886). Download the [Kostrna et al. workbook](https://osf.io/download/tkf2v/) as paee.xlsx. The loader checks its SHA-256, excludes ID 58 and requires a K5 reference. The result file records both input hashes.

~~~sh
export DEFICITLENS_PAIRED_WORKBOOK=./paee.xlsx
python -m transfer.frontier --check
python -m pytest -q tests/test_transfer_frontier.py
~~~

[All 16 source budgets and every target threshold](frontier.json) · [Implementation](frontier.py) · [Tests](../tests/test_transfer_frontier.py)
