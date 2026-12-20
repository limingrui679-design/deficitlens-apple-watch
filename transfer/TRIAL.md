# Can one trial walk guide a watch choice?

Eight of 30 people would have switched from Apple to Fitbit after comparing their errors on one overground walk. **All eight had higher mean error with Fitbit across their other paired activities.** The sample average rose from 23.09% to 27.64%. A good fit on one task did not carry over to the other tasks for those eight people.

[Try a different activity](https://limingrui679-design.github.io/deficitlens-apple-watch/trial.html) · [32 comparisons](trial.json) · [Replay](trial.py) · [Separate implementation](check_trial.py)

## Use one activity exactly once

The [Harvard Slade Lab archive](https://github.com/Harvard-Slade-Lab/Activity-specific-tracking-estimates-energy-expenditure-with-best-performance-outdoors/tree/90e00c2bcc1660ab7d608d70e5dbc56dfe04b810) reports absolute percentage errors against the study reference for an Apple Watch Series 1 and a Fitbit Charge 4. The [study](https://doi.org/10.3389/fdgth.2026.1926837) and [lab transfer](FIELD_CHOICE.md) describe the setups. The earlier analysis chose devices on a separate group of people. Here each person uses a paired trial to choose one device for their other activities. A real trial would require a reference measurement. Trial order is a retrospective assignment, independent of actual collection order.

Start with Apple, the single-device choice in the [Bath comparison](field_choice.json). Switch only if the trial error drops by more than a specified margin. Retain Apple on ties and missing trials. Withhold the trial from every score, including the constant-device and activity-specific Bath benchmarks. Average paired target errors within each wearer, then across wearers. All comparisons below use the published three-decimal errors.

| Trial at a zero margin | Switches among 30 | Change against Apple, percentage points |
|---|---:|---:|
| Overground walk | 8 | +4.553 |
| Real-world walk | 3 | +0.689 |
| Run | 10 | +9.078 |
| Cycle | 10 | +5.679 |

With the overground trial, dropping any single wearer leaves an increase of 3.72 to 4.71 points. The 19 wearers with all four paired activities show an increase of 3.43 points. These are sensitivity checks on a single cohort. The other trial directions and 5, 10 and 20 point margins reuse the same measurements.

## Does the trial choose well at a fixed switch count?

Keep the number of switches at eight. For each person, compute the difference between the two setups on their other activities. Sum the differences for every set of eight wearers. **5,045,436 of 5,852,925 assignments** match or improve on the trial rule. The average increase over all assignments is 3.396 points. This measures how the trial allocates a fixed number of switches. Device assignments were never randomised.

The fast calculation splits the people in half. For each possible number chosen on the left, count right-hand subsets below or at the required sum with binary search. Integer units of 1/6000 of a point represent every mean over one, two or three paired activities. An independent recursion prunes entire families of subsets using their smallest and largest attainable sums. Small tests enumerate all assignments, including ties.

## What if the missing measurements were observed?

The primary comparison scores 79 of 90 planned target pairs. A second question gives each of the 90 planned slots equal weight. Any missing outcome on a non-switcher cancels exactly in the difference. On switchers four Apple and three Fitbit outcomes are missing. Keep each observed value, even when its counterpart is absent. Bound only unavailable values between zero and the indicated cap.

| Assumed maximum for a missing error | Full-schedule change, points |
|---|---:|
| 50% | +2.469 to +6.358 |
| 100% | +0.247 to +8.025 |
| 200% | −4.198 to +11.358 |

An absolute percentage error can exceed 100%. These are conditional ranges, with no finite cap justified by the archive alone. The widest displayed assumption permits a reversal.

## Reproduce

Run in the installed repository. Only aggregate results are published.

```sh
curl -fsSL --retry 3 https://codeload.github.com/Harvard-Slade-Lab/Activity-specific-tracking-estimates-energy-expenditure-with-best-performance-outdoors/zip/90e00c2bcc1660ab7d608d70e5dbc56dfe04b810 -o ../outdoor.zip
python -m transfer.trial ../outdoor.zip --check
python -m transfer.check_trial ../outdoor.zip
python -m pytest -q tests/test_watch_trial.py
node trial-page.test.cjs
```
