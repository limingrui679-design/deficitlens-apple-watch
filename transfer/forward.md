# Would the result survive a cutoff at the end of each window?

**Yes against raw Apple energy. The advantage over an activity median is much less clear.** A model frozen after the first seven people reduced average error on the next ten from 1.793 to 0.917 active kcal/min. A simple median using the activity family alone reached 0.973. The model outperformed this median for six people, and the aggregate ordering could reverse when one scoring date was left out.

[Change the clock](https://limingrui679-design.github.io/deficitlens-apple-watch/transfer.html#forward) · [All estimates](forward.json) · [Alignment audit](audit_e4.verified.json) · [Chronological replay](forward.py)

## The clock matters twice

The [original retrospective analysis](e4.md) used the closest Apple heart rate within 15 seconds on either side. That is a reasonable offline reconstruction. For a decision at a window boundary, the system would need to wait for some of those readings.

* Across the 811 evaluated windows, 24,275 seconds had a reference row. The original alignment matched 8,447 seconds to 1,371 distinct Apple timestamps. A reading can serve multiple seconds.
* Of 3,269 matches later than the individual second, **398 in 136 windows** were at or beyond the exclusive window end. Searching again among eligible earlier readings kept 177 and lost 221. The value or missingness actually changed on 363 seconds in 117 windows. The other reassigned seconds had identical values.
* At window close, 8,226 seconds had an eligible reading. A stricter streaming alignment, which allows only observations at or before each individual second, covered 7,449. Both left 501 windows without any aligned Apple heart rate. Neither borrows from beyond the window. We allow readings from just before its start, within the same 15-second tolerance.
* An [independent implementation](audit_e4.py) matched all 19,464 heart-rate feature values or missing markers across the four original study arms. The historical slope uses the index of observed values. Compressing gaps changes one retrospective Apple slope and none at window close. We retain that feature definition to isolate the clock comparison.

## Hold out later participants together

The archive covers seven recording dates over nine calendar days. Use the first three dates for initial training (7 people, 362 windows). Test the remaining four whole dates in order (10 different people, 449 windows). Each person appears on a single date. The frozen model never sees later outcomes. The expanding fit adds previous dates only, assuming their labels are available by the next date. There are no same-day updates.

All stacks use the original 16 inputs and grouped inner fitting. This is a new point-estimation exercise with no conformal calibration or interval claims. Refit the Apple stack for each alignment rule. For gap filling, hold that stack fixed and use the aligned E4 value only where the Apple reading is missing. All controls see the same evaluation rows. Daily updates also re-estimate the baselines from earlier dates.

| Input or method | Frozen MAE | Expanding MAE |
|---|---:|---:|
| Raw watch | 1.793 | 1.793 |
| Linear energy correction | 1.667 | 1.708 |
| Median by activity family | 0.973 | 0.955 |
| Linear correction by family | 1.083 | 1.018 |
| Nearest reading, retrospective | 0.943 | 0.985 |
| Available at window close | 0.917 | 0.943 |
| At close, fill gaps from E4 | 0.909 | 0.934 |
| Past readings only at each second | 0.909 | 0.943 |
| Past readings only, fill gaps from E4 | 0.900 | 0.933 |

Each value averages within participant, then across participants. The activity median uses earlier reference windows in the same broad family with no watch readings. For a family absent in training, the simple controls fall back to the pooled estimate. The study assumes known activity family, time-stamped readings and reference-based window eligibility. Actual device reporting delays and label availability are unknown.

## How stable was the advantage?

Holding predictions fixed and omitting one evaluation date at a time, the frozen window-close model minus raw error ranged from −1.131 to −0.657. Against the family median the range was **−0.132 to +0.015**. Filling gaps from E4 helped five people, tied for three and increased error for two. Its mean improvement was only 0.008. The effect differs from the 17-person retrospective comparison because the split, training size and timing rule all change.

These are sensitivity ranges on four scoring dates. Repeated windows do not provide independent replication. The temporal split stays within [WEEE](https://doi.org/10.5281/zenodo.6420886) and leaves transport of the full model to another laboratory open. [Independent data screen](sources/README.md)

## Reproduce

Use the [pinned Python 3.12 stack](../requirements/verified-py312.txt) with this package installed. Set `DEFICITLENS_WEEE_ARCHIVE` to the original dataset ZIP. No per-person records are written.

```sh
python -m transfer.audit_e4 --check
python -m transfer.audit_e4 --compare --check
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python -m transfer.forward --check
python -m pytest -q tests/test_forward.py
```
