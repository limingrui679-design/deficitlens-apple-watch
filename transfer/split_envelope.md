# Can minute totals establish a 30-second model gain?

**No.** On ten later participants, assigning half of each Fitbit minute to each half-minute gives a model error of 0.906 active kcal/min, below the Apple comparator of 0.991. Other allocations of the **same observed totals** can push error above the comparator. The model ranking is unresolved under both coverage assumptions.

[Aggregate estimates](split_envelope.json) · [Solver](split_envelope.py) · [Independent enumeration tests](test_split_envelope.py) · [Minute study and raw-reading bounds](minute.md)

| Coverage input with Fitbit heart rate | Lower limit | Even division | Upper limit | Original Apple model |
|---|---:|---:|---:|---:|
| Both halves marked available | 0.820364 | 0.905652 | 1.055529 | 0.991152 |
| Retain Apple’s observed fractions | 0.822939 | 0.907634 | 1.056745 | 0.991152 |

All entries are participant-weighted mean absolute errors in active kcal/min. In the first row, six people improve under an even division. Omitting any single scoring date still leaves the lower limit below the Apple result and the upper limit above it. These are bounds on the mean. A discontinuous model may skip values between them. Sampling uncertainty is separate.

## What changes

Use the [WEEE release](https://doi.org/10.5281/zenodo.6420886) and the [minute study](minute.md) eligibility rules. Each minute has 60 distinct, on-grid reference seconds within one participant and phase. Refit the original 16-input stack on the 292 complete Apple half-minutes from the first seven people, with inner folds grouped by person. Freeze it before scoring 376 half-minutes from ten different people on four later dates. Both groups come from the same laboratory.

Align Fitbit heart rate separately for each half. Match the nearest reading within 15 seconds, falling back to an earlier reading if the match reaches or passes the exclusive window end. Keep the six resulting heart-rate features fixed. Use the same participant profile, activity family and oxygen-based reference for all allocations. The first coverage convention assumes both halves of a reported minute are available. The second uses the original Apple fractions as a sensitivity check. Neither reconstructs native Fitbit wear time.

Treat each Fitbit entry as calories for the minute starting at its timestamp. Subtract estimated resting kcal/day divided by 1,440 and clip once at zero. This yields a minute rate *m*. For nonnegative half-minute rates *x* and *2m − x*, their combined energy is *x/2 + (2m − x)/2 = m* kcal. Allow every division independently within each minute. Fifty-six minutes have only the zero split. Total calories become known after the minute ends. This is a retrospective data-resolution study.

## Why the two limits are sharp

1. **Partition the possible divisions.** A tree score only changes at a split. There are 669 distinct ExtraTrees energy switches and 44 in histogram boosting. ExtraTrees converts inputs to binary32, so the effective switch lies halfway between the largest representable value at or below the stored threshold and its successor. Boosting uses the full-precision numeric threshold. Include every interior switch *t* for the first half and its reflection *2m − t* for the second. Stop on coincident or numerically inseparable switches that could create isolated outcomes. The frozen data yield 150,646 regions including the zero minutes.
2. **Solve each region.** Tree predictions are constant in its interior. Only the standardized ridge term varies. Its slope equals the fitted stack weight times the energy coefficient divided by the training scale. The second half has the opposite slope. Recover both unclipped scores at the midpoint. Clipping at zero and taking absolute error against each half’s reference introduces at most four more kinks. Evaluate these and both one-sided endpoints. Between consecutive kinks the loss is affine.
3. **Verify the limits.** A tree jump can prevent exact attainment. The reported limits are the infimum and supremum in the piecewise model. Each switch here assigns its tie to one adjacent region. For every minute and both limits, evaluate a feasible split again with the fitted stack. Move boundary candidates slightly inward, using 32 floating-point spacings at the scale of the larger of one and the two rates’ sum. Reject the result if any witness misses its limit by more than 10⁻⁸ kcal/min. Displayed values round to six decimals.
4. **Average the paired losses.** Take the two half-errors’ mean within each minute, then the mean within each participant, then the mean across participants. Every weight is positive. Choices in one minute leave all other minute inputs unchanged, so the per-minute limits can be approached jointly. Reference values enter only to bound the loss after fitting. Extremizing allocations are diagnostic and cannot be used to choose predictions.

The [tests](test_split_envelope.py) separately enumerate rational examples with jumps, clipping, positive, zero and negative slopes. They also compare a fitted test stack against 2,001 divisions per example, check binary32 switch locations and reject unresolved ties. The original [raw-reading analysis](minute.md) concerns the calorie input itself. Here the outcome is the **calibrated model's error**.

## Reproduce

From the repository root, use the pinned [Python 3.12 environment](../requirements/verified-py312.txt) and the original WEEE ZIP. The script verifies its digest and the shared Apple comparator. Only aggregate results are written.

```sh
export DEFICITLENS_WEEE_ARCHIVE=./dataset.zip
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m transfer.split_envelope --check
python -m pytest -q transfer/test_split_envelope.py
```
