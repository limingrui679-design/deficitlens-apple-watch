# When the same wearers choose and score a watch

**Reusing five wearers understates error by 2.06 percentage points on average.** Select the watch with lower mean error for each activity on those five, and error on the same five averages **19.77%**. The other 25 average **21.82%**. Using Apple for every activity scores **20.50%** across splits. The apparent advantage disappears.

[Interactive comparison](https://limingrui679-design.github.io/deficitlens-apple-watch/field.html) · [All results](field_choice.json) · [Five-person split counts](field_choice_five.json) · [Fast calculation](field_choice.py) · [Direct enumeration](check_field_choice.py)

## Transfer the laboratory decision

Use paired estimates in [Chowdhury et al., University of Bath](https://researchdata.bath.ac.uk/248/) to choose one setup per laboratory activity by mean absolute percentage error. The reference is the COSMED activity total. The outdoor comparison uses the [Harvard Slade Lab release](https://github.com/Harvard-Slade-Lab/Activity-specific-tracking-estimates-energy-expenditure-with-best-performance-outdoors/tree/90e00c2bcc1660ab7d608d70e5dbc56dfe04b810) and its [study](https://doi.org/10.3389/fdgth.2026.1926837). Each outdoor file belongs to one wearer. Read only pairing identifiers, activities and published errors. We include the additional cycling condition alongside the three walking and running conditions.

| Bath task | Lab MAPE, Apple / Fitbit | Lab choice | Outdoor task | Matched wearers | Field MAPE, Apple / Fitbit |
|---|---:|---|---|---:|---:|
| Walking | 24.39 / 72.48% | Apple | Overground walk | 30 | 13.29 / 28.66% |
| Walking | Same decision | Apple | Real-world walk | 28 | 13.31 / 35.38% |
| Jogging | 21.92 / 15.60% | Fitbit | Overground run | 25 | 21.60 / 23.35% |
| Cycling | 20.37 / 52.97% | Apple | Overground cycling | 26 | 35.33 / 47.86% |

Thirty participants contributed to each of the three Bath tasks. Giving each task equal weight selects Apple as the single laboratory default. The activity rule assigns both field walks to the same laboratory task. The jogging decision raises error outdoors, pushing the activity rule to 20.89% overall. Fitbit throughout gives 33.78%.

These are two different studies. Bath used Apple Watch and Fitbit Charge HR. The outdoor study compared Apple Watch Series 1 with activity tracking to Fitbit Charge 4. Hardware, participants, setting and protocols change together. This tests a choice between available setups. The source records lack the synchronized outdoor streams needed to evaluate the original 30-second prediction model.

## What does a local calibration sample buy?

Use the paired outdoor data for a retrospective comparison. Draw m **people** uniformly without replacement. For each activity choose either the lower mean error or the setup that wins for more calibration wearers. An unavailable pair abstains. An exact tie or no data retains the Bath activity choice. Score all remaining wearers, giving each person equal weight after averaging their available paired activities. Repeat the scoring on the calibration group to measure reuse bias.

| Calibration people | Mean rule, reused | Mean rule, unseen | Majority, unseen |
|---:|---:|---:|---:|
| 0 | — | 20.89% | 20.89% |
| 1 | 17.01% | 23.64% | 23.64% |
| 3 | 19.13% | 22.24% | 22.62% |
| 5 | 19.77% | 21.82% | 22.13% |
| 10 | 20.28% | 21.35% | 21.46% |
| 15 | 20.43% | 21.02% | 21.17% |
| 20 | 20.48% | 20.74% | 20.85% |
| 25 | 20.50% | 20.53% | 20.54% |

Every budget uses the same 30 people in different roles. The 109 paired observations include 19 people with all four conditions and 11 with three. Restricting to the 19 complete wearers, the five-person mean rule scores 19.37% on the selection group and 21.64% on the others, versus 20.27% with Apple throughout. This conditions on observed pairs and cannot recover missing watch outcomes.

## Check every split

The direct checker enumerates all **142,506** groups of five, fitting choices with the same wearers across all activities. It uses integer arithmetic for per-person losses. Against Apple on the same remaining 25, the mean rule wins 0 times, ties 65,239 times and loses 77,267 times. Majority voting wins 0, ties 46,698 and loses 95,808. Splits reuse people heavily. Their counts describe the fixed sample.

For larger budgets the fast implementation conditions on a focal wearer's role. When that person is outside calibration, choose m of the other n−1 people. When reused, choose m−1 and add the focal person's contrast. For each activity, split the remaining contrasts into two halves and count subset sums by group size using binary search. This integrates all **30,045,015** groups of ten without listing them. The mean of the sum equals the sum of the means, so per-activity counts recover the full participant-level expectation even though outcomes are dependent. This shortcut would not recover a joint distribution of wins across activities.

Each reported error is on a 0.001 percentage point grid. Let it vary by ±0.0005. For the mean rule, a calibration sum of paired contrasts can move by at most 0.001 times the number selected. The calculation also allows for rounding of the held-out errors. The resulting five-person test range is **21.822–21.825%** rounded outwards. All vote margins exceed the rounding tolerance. These ranges measure numerical sensitivity only.

## Reproduce

From the project root after installation:

```sh
curl -fsSL --retry 3 --retry-all-errors 'https://researchdata.bath.ac.uk/248/1/PlosOne%20dataset.xlsx?download=1' -o ../bath.xlsx
curl -fsSL --retry 3 https://codeload.github.com/Harvard-Slade-Lab/Activity-specific-tracking-estimates-energy-expenditure-with-best-performance-outdoors/zip/90e00c2bcc1660ab7d608d70e5dbc56dfe04b810 -o ../outdoor.zip
python -m transfer.field_choice ../bath.xlsx ../outdoor.zip --check
python -m transfer.check_field_choice ../outdoor.zip --check
python -m pytest -q tests/test_field_choice.py tests/test_outdoor_bounds.py
node --test tests/field-choice.test.mjs
```

Both input digests are checked before scoring. The first program verifies all budgets and both cohorts. The second reads the outdoor files independently and verifies both rules at five people. Only aggregate results are committed.
