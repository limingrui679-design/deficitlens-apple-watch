# Would the same cycling correction travel outdoors?

**Keep the raw readings for this comparison.** The original multiplier, 4.25614, increases mean absolute percentage error (MAPE) by at least 147.54 percentage points on Apple and 91.89 on Fitbit for the same 26 riders. These conservative minima allow for rounding of reported errors. They describe the effect of applying a fixed multiplier to the estimates represented in the release.

| Matched cycling records | Reported MAPE | Corrected MAPE compatible with printed values | Riders guaranteed to fare worse | First source deletion budget where direction becomes uncertain |
|---|---:|---:|---:|---:|
| Apple Watch | 35.33% | 182.88–475.97% | 23/26 | 7 of 16 |
| Fitbit | 47.86% | 139.76–529.29% | 18/26 | 6 of 16 |

### Why the ranges are wide

The [Harvard Slade Lab release](https://github.com/Harvard-Slade-Lab/Activity-specific-tracking-estimates-energy-expenditure-with-best-performance-outdoors/tree/90e00c2bcc1660ab7d608d70e5dbc56dfe04b810) contains 30 participant files. We select the cycling condition to match the source activity. The authors’ main analysis uses three walking/running conditions. This additional test uses 29 released cycling records, including 26 with both watch errors. We use no demographic fields. The release provides absolute percentage errors without signed readings or the full window inputs.

For estimate/reference ratio x and multiplier c ≥ 1, the corrected residual is c(x−1)+(c−1). Write e for the original mean absolute relative error as a fraction. The triangle inequality and its reverse place the corrected mean absolute relative error between **|ce−(c−1)|** and **ce+(c−1)**. The result also holds for averages of multiple observations with the same weights. Here every observed device e is at most 1, so constant ratios 1−e and 1+e attain the endpoints. We bound each rider before averaging. These are feasible ranges, not confidence intervals. Reference readings must be positive and scaling must precede the same percentage-error calculation.

### Three checks on that decision

1. **Hide and reveal.** Remove the direction from the [PAEE session measurements](https://osf.io/tkf2v/) and recover a range from each absolute error. All 52 Apple and 44 Fitbit comparisons contain the actual rescaled result. Those are device readings, with overlap between people. PAEE provides the direct check, while the outdoor analysis uses only the published errors.
2. **Missing and rounded values.** Minimise the lower limit minus e on the reported rounding interval (±0.0005 percentage points). Its minimum lies at the closest point to 1−1/c. Even granting each missing rider the largest possible improvement of 100(1−1/c) percentage points, the mean increase across a hypothetical complete 30-rider panel is at least 117.67 points for Apple and 78.30 for Fitbit. This sensitivity calculation adds no observed rides.
3. **Refit the source.** Test all 53 distinct WEEE pooled factors obtained by keeping at least eight of the 16 source people, using the [median order-statistic argument](frontier.md). At six exclusions the Fitbit lower limit crosses zero. Apple follows at seven. That leaves open a possible benefit for a different factor. It does not establish one. No target data are used to set the published multiplier.

The studies use different exercise protocols and energy endpoints. This comparison concerns a portable scalar correction. Testing the complete 30-second estimator still requires the 16 input variables and aligned reference values.

### Reproduce

Install the project, then run these commands from its root. Only source checksums and aggregates are stored.

```sh
curl -fsSL https://codeload.github.com/Harvard-Slade-Lab/Activity-specific-tracking-estimates-energy-expenditure-with-best-performance-outdoors/zip/90e00c2bcc1660ab7d608d70e5dbc56dfe04b810 -o ../outdoor.zip
curl -fsSL https://osf.io/download/tkf2v/ -o ../paee.xlsx
DEFICITLENS_PAIRED_WORKBOOK=../paee.xlsx python -m transfer.outdoors ../outdoor.zip --check
python -m pytest -q tests/test_outdoor_bounds.py
```

[Aggregate results](outdoors.json) · [Implementation](outdoors.py) · [Laboratory comparison](README.md)
