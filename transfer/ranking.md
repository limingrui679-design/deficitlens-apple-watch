# Can two laboratories agree on the order of riders?

On 41 people with all four watches, ordering riders by body weight alone got **552 of 812 pairs** right. Our four-input model trained on lab measurements got 550 right using Apple and 477 using Samsung. It improved on three of the four watch rankings. Every paired interval for that comparison crosses zero. A portable substitute trained to imitate the original ensemble ranked fewer pairs correctly than the raw watches on all four devices.

[Compare watches](https://limingrui679-design.github.io/deficitlens-apple-watch/transfer.html#ordering) · [Fitted coefficients](rank_fits.json) · [Full paired results](rank_results.json) · [Run the analysis](rank_bridge.py)

## What we could test across laboratories

The first lab measured active energy in short windows. The second measured energy over a whole session. Ranking riders within each lab lets us compare order without assuming that the two energy scales coincide. The outcome here is agreement with the ordering of the second lab’s COSMED K5 session totals. It gives no estimate of calorie accuracy. The comparison is exploratory. We used the same external cohort for the earlier [scale transfer](README.md), and all four devices share the same participants.

| Watch | Watch alone | Weight alone | Weight, height, age | Add watch, lab target | Add watch, model target |
| --- | ---: | ---: | ---: | ---: | ---: |
| Apple | 66.44% | 67.98% | 55.67% | 67.73% | 56.77% |
| Garmin | 56.71% | 67.98% | 55.67% | 59.11% | 50.62% |
| Samsung | 53.33% | 67.98% | 55.67% | 58.74% | 48.28% |
| Fitbit | 64.78% | 67.98% | 55.67% | 64.41% | 55.91% |

**Training.** The [WEEE release](https://doi.org/10.5281/zenodo.6420886) supplies body measurements. We joined them to the [participant-held-out table](../artifacts/verified/tables/loso_predictions.csv) and required another window starting exactly 30 seconds later in the same phase and person. This leaves 273 cycling windows for 16 riders. First average each intensity within a rider, then give the two intensities equal weight. The lab target uses the estimated active-energy reference. The model target uses the original ensemble's predictions for each rider when they were held out. Fitting this second, smaller model measures how well it reproduces useful ordering on shared inputs. The original 16-input estimator still requires time-aligned signals absent from the external workbook.

**Transfer.** Take the average rank for ties in each column, subtract (n+1)/2, then divide by n. Fit ridge coefficients on the 16 source people by solving (XᵀX + 0.02 n I)b = Xᵀy. The body-only model uses the lab target. Each four-input model adds Apple in training, then substitutes the target device without refitting. Rank inputs separately in the unlabeled target cohort. This procedure needs a comparison group and cannot produce an individual reading. The second lab's reference only enters scoring.

**Scoring.** Follow the [PAEE exclusions](../docs/data-cards.md), then restrict to the 41 people with all four watches. The 820 possible pairs include eight pairs with equal K5 totals. Score the other 812 once each. Equal model scores receive half credit. An independent calculation with rational midranks and Gaussian elimination reproduced all 20 agreement rates. The tests pin twice the number of matches plus prediction ties.

## How fragile is the ordering?

| Lab target minus raw, percentage points | Observed | Target resampling, 95% | Omit one person from each lab, range |
| --- | ---: | ---: | ---: |
| Apple | +1.29 | −6.16 to +8.59 | −3.63 to +6.02 |
| Garmin | +2.40 | −4.68 to +10.29 | −2.27 to +9.97 |
| Samsung | +5.42 | −1.39 to +12.97 | +0.39 to +11.40 |
| Fitbit | −0.37 | −6.19 to +6.46 | −5.56 to +6.60 |

Resample the 41 people with replacement 2,000 times with seed 91271. Keep all devices together, rerank the inputs and reuse each draw for every method. The intervals are marginal percentiles conditional on one fitted source model. They account for shared people across pairs. For training sensitivity, refit with each source person omitted and remove each external person in turn (656 combinations). Samsung's positive deletion range and its bootstrap interval answer different questions.

For Apple, the primary lab-target model trails body weight alone by 0.25 points (paired interval −10.03 to +9.86). Changing the ridge penalty to 0.005 or 0.08 gives 65.89% or 69.58% agreement. The order relative to body weight changes. The sensitivity results stay separate from the primary comparison. In the JSON, each penalty table follows the device order above, with columns for body only, lab target and model target.

## Reproduce

Install the repository from its root. Set `DEFICITLENS_PAIRED_WORKBOOK` to the [PAEE workbook](https://osf.io/tkf2v/) and `DEFICITLENS_WEEE_ARCHIVE` to the [original WEEE ZIP](https://zenodo.org/records/6420886). The first command can use the published coefficients with the workbook alone. The second also rebuilds the coefficients from the WEEE archive and frozen predictions.

```sh
python -m transfer.rank_bridge --check
python -m transfer.rank_bridge --refit --check
python -m transfer.check_rank_exact
python -m pytest -q tests/test_rank_bridge.py
```

The two original releases are credited in the [data cards](../docs/data-cards.md). This analysis transforms the source measurements into ranks, model coefficients and group comparisons. Only aggregate outputs accompany the analysis.
