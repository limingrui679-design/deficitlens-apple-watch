# Does a wristband help once the cycling load is known?

Twenty riders completed four stages in the same order. When the load rose by 10 watts, how much more energy did a rider expend? **Using the typical change for that step in other riders gave a mean absolute error of 0.73 kcal.** Simply predicting no change missed by 4.53 kcal. Both bands with fully reproducible published error summaries improved on that simple rule. Neither matched the workload benchmark.

[Aggregate tables](results.json) · [Python replay](replay.py) · [Independent R calculation](check.R) · [Offline tests](test_replay.py)

## What changed between adjacent stages?

The two bands below have matching counts, mean absolute percentage errors and standard deviations at all four loads in [Table 2](https://doi.org/10.1371/journal.pone.0331399.t002). They share 57 observed steps across 20 riders. The outcome is the difference in **kcal** between adjacent stage totals. We average absolute prediction errors within each rider first. Lower values indicate more accurate estimates.

| Rule for a new rider | MAE | Added error vs workload | 95% refitted range for added error |
| --- | ---: | ---: | ---: |
| Assume the same energy as before | 4.533 | 3.800 | — |
| Median change at this step in other riders | 0.733 | 0 | — |
| KEEP B4 Lite, direct change | 4.108 | +3.375 | +2.258 to +4.705 |
| Xiaomi Band 8, direct change | 3.325 | +2.592 | +1.893 to +3.117 |
| Workload plus KEEP reading | 0.800 | +0.066 | −0.200 to +0.145 |
| Workload plus Xiaomi reading | 0.790 | +0.057 | −0.186 to +0.204 |

A direct change subtracts a rider's previous band reading from the current reading. The last two rows use the band only to estimate how much this rider differs from others at that same step. Both refitted ranges span zero. With KEEP, eight riders improved, one tied and 11 did worse under this adjustment. Dropping and refitting without any one rider left the average added error between +0.011 and +0.075 kcal. Removing one rider and resampling an entire cohort address different sensitivities. Differences use unrounded estimates.

For the **stage totals** on the same two devices, there were 77 comparable stages. The workload median achieved 2.233 kcal MAE, compared with 13.046 for KEEP and 9.075 for Xiaomi. Adding a band to the workload benchmark gave 2.340 and 2.233 respectively. The Xiaomi correction matched the benchmark on every rider.

## Source audit

[Liu et al., PLOS ONE 2025](https://doi.org/10.1371/journal.pone.0331399) describe 20 young women cycling at 60 rpm. Each stage lasted six minutes. The watches ran from minute 1 to minute 6, a five-minute recording interval. The authors paired these totals with CORTEX METAMAX 3B indirect calorimetry using the Weir equation. The release contains stage totals. It gives no second-by-second timestamps for auditing the interval boundaries and no basis for recovering separate active and resting calories.

**Source and licence.** Shenglong Le (2025), [Data for EE estimates by four low-cost smartwatches and golden standard](https://scidata.sjtu.edu.cn/records/620cp-8sj36), Shanghai Jiao Tong University, CSTR 32010.11.sjtu.scidata.00000053, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). This reanalysis decodes the energy file, checks summary statistics and computes new held-out comparisons. It uses no profile data. Only aggregates are distributed here.

The published data statement points to this deposit. We used the 3,126-byte [EE data.sav](https://scidata.sjtu.edu.cn/api/records/620cp-8sj36/files/EE%20data.sav/content) and its SPSS variable labels. An unsuffixed EE column gives the laboratory reading at the wattage in the name. The suffixes below identify the bands. Values are positive whole kcal. Each row corresponds to one rider with a unique key.

| SAV suffix and label | Number observed at 30 / 40 / 50 / 60 W | Recalculated MAPE (%) | Published MAPE (%) |
| --- | --- | --- | --- |
| K · KEEP KPB4L | 19 / 20 / 20 / 20 | 49.5 / 51.1 / 54.8 / 57.4 | 49.5 / 51.1 / 54.8 / 57.4 |
| X · Xiaomi XMB8 | 19 / 20 / 20 / 19 | 30.5 / 34.4 / 41.6 / 40.1 | 30.5 / 34.4 / 41.6 / 40.1 |
| H · Huawei HWB8 | 20 / 20 / 20 / 20 | 19.9 / 20.4 / 19.2 / 19.7 | 18.6 / 15.4 / 13.3 / 12.5 |
| R · Honor HNB7 | 19 / 19 / 20 / 20 | 22.7 / 16.4 / 16.0 / 14.4 | 23.0 / 16.2 / 15.1 / 15.0 |

The methods and table footnote list 19 Huawei observations at 40 and 60 W. The file contains 20 at both loads. Honor counts agree, but its percentage errors differ. We cannot determine the cause. For each cell the replay calculates 100 times absolute error divided by the paired laboratory measurement, then the mean and sample standard deviation. We check the numerical table at one decimal place. The abstract's Xiaomi upper bound also differs from Table 2. No rows were changed to improve agreement.

We report the original four-band comparison alongside the two-band check chosen after this source audit. Keeping every available common row across all four bands leaves 75 stages and 55 adjacent steps. The workload-only MAEs are **2.321 and 0.733 kcal**, respectively. The numbers below describe the deposit as supplied.

| Band | Stage, direct | Stage, workload + reading | Change, direct | Change, workload + reading |
| --- | ---: | ---: | ---: | ---: |
| KEEP | 13.133 | 2.436 | 4.042 | 0.792 |
| Xiaomi | 9.238 | 2.321 | 3.142 | 0.789 |
| Huawei | 4.767 | 2.379 | 1.792 | 0.823 |
| Honor | 3.996 | 2.321 | 1.575 | 0.760 |

The energy file also supports a separate check on each band's own available rows. Those samples differ between bands. [Results](results.json) include counts under all masks, method comparisons and deletion ranges.

## How the comparison works

1. **Match before fitting.** For totals, use stages with a reference and every requested device. For a change, require both original endpoints for the same rider. Never bridge a gap. At 30→40, 40→50 and 50→60 W the two-band comparison has 18, 20 and 19 pairs. The four-band comparison has 17, 19 and 19.
2. **Hold out a whole rider.** For each load or load transition take the median laboratory outcome among the other riders. Use the same training rows to learn the band adjustment. The change benchmark uses the median of paired changes, which can differ from subtracting two medians. No laboratory measurement from the held-out rider is used for prediction.
3. **Ask what the band adds.** In training, center laboratory values and readings separately on their own load-specific medians. For each band and outcome fit one slope from 0 to 1 across loads. Minimize absolute residuals, giving each rider equal total weight. The fitted slope is the lower weighted median of centered laboratory values divided by centered readings, weighted by the absolute centered reading divided by that rider's number of usable rows, then clipped to the allowed range. Zero readings after centering contribute constant loss. If every weight is zero choose zero. Add the slope times the held-out reading's deviation from its training median to the laboratory benchmark. This evaluates a particular linear adjustment.
4. **Preserve pairing.** First average absolute errors within rider and then across riders. Draw 4,096 equal-size bootstrap samples of riders with replacement, carrying all stages and devices together. For each distinct test rider remove every copy of that rider before recomputing the medians and slopes. Keep multiplicities when fitting and scoring. The ranges are the 2.5th and 97.5th percentiles of paired MAE differences, conditional on the selected panels. They are exploratory, with no multiplicity adjustment. Separately drop each rider once and refit all remaining folds.

All riders followed the same order, so workload, elapsed time and fatigue vary together. This test concerns known loads under one protocol. There are no Apple Watch streams, continuous HR features or synchronized 30-second active-energy labels in the release. The [original model's external validation](../sources/README.md) remains open.

## Reproduce

With the project's Python environment, run from the repository root.

~~~sh
python -m pytest -q transfer/load_steps/test_replay.py
python -m transfer.load_steps.replay --check
python -m transfer.load_steps.replay --check --independent-r
~~~

Tests use generated fixtures and the aggregate report. Replay retrieves the single pinned file into memory. Supply the downloaded file with the --input option for offline use. A change in its SHA-256 stops the replay before decoding. The final command additionally uses R with haven and jsonlite to parse the same bytes independently. It checks all 16 summary cells, 12 masks and 40 held-out rule comparisons by enumerating the breakpoints of the absolute-loss objective. Resampling and deletion ranges are generated in Python. The offline tests compare the weighted solver with exact rational brute force on repeated draws.

SHA-256 · 6e4ac5bfb8e89f80bbcea9cdff2a03d93d5521a5863cfe93e8a71f6be2af13c3
