# From 30-second errors to energy totals

Use the released leave-one-person-out predictions with their laboratory-derived active-energy reference. Form uninterrupted bouts within person and protocol activity. Break a bout at any gap other than 30 seconds. Add the measured and predicted energy rates multiplied by 0.5 minutes across each bout. Compare the raw watch, cohort affine correction, protocol MET comparator and ensemble on identical windows. The primary measure is the mean absolute bout-total error (kcal) giving each participant equal weight. Also report signed error and counts of people improving or worsening relative to the watch for each activity. Overall means include all observed bouts; no gap is filled. Preselect the largest absolute ensemble-versus-watch disagreement for drill-down, breaking ties by chronological case ID. This is a laboratory evaluation of the recorded intervals.

**Source audit before computing model errors.** Four adjacent activity pairs have start times less than 30 s apart at a phase boundary. Window-level exports omit exact phase-end times. Require a following window exactly 30 s later in the same phase to certify duration, dropping each run’s final window across every model. Integrate the window reference rate over that supported interval. The resulting estimand is energy over the supported portion of a laboratory bout.

## Results

Of 811 assessed windows, 717 intervals had a following start that certified a full 30 seconds in the same activity. They provided 90 continuous bouts among 17 people. The mean absolute bout error, giving each person equal weight, was 5.56 kcal for the raw watch, 6.00 for the affine correction, 27.10 for the protocol MET comparator and 3.68 for the ensemble. The ensemble improved the person-average absolute bout error for 13 of the 17 people. These are laboratory-derived reference estimates over the supported spans.

[Explore measured bouts and inspect signed error](https://limingrui679-design.github.io/deficitlens-apple-watch/#new-evidence) · [Matched bout totals](../showcase/bout-totals.json)

## Does one participant drive the result?

For each participant, average the paired difference in absolute errors across their supported bouts. Subtract the ensemble error from the raw watch error. A positive value favours the ensemble. Average these differences equally across people, then remove each person in turn from that average. Repeat within each activity. The predictions stay fixed throughout this sensitivity analysis. Training and calibration stay unchanged.

| Activity | People | Mean difference (kcal) | Range when omitting one person (kcal) | Exclusions favouring ensemble |
| --- | ---: | ---: | ---: | ---: |
| All activities | 17 | +1.88 | +1.59 to +2.10 | 17/17 |
| Higher-intensity cycling | 16 | +4.14 | +3.48 to +4.56 | 16/16 |
| Lower-intensity cycling | 16 | +1.76 | +1.28 to +2.31 | 16/16 |
| Higher-intensity running | 11 | −0.92 | −1.62 to +0.59 | 1/11 |
| Lower-intensity running | 15 | +1.95 | +1.33 to +2.50 | 15/15 |
| Sitting | 16 | +1.86 | +0.88 to +2.02 | 16/16 |
| Standing | 16 | +1.99 | +1.02 to +2.20 | 16/16 |

In higher-intensity running, the watch averaged 5.44 kcal absolute error per supported bout and the ensemble averaged 6.36. Omitting P02 reversed their order. This is a sensitivity check on a small laboratory sample. The range describes sensitivity to the participants included in the score. It has no nominal confidence level.

The window study includes 13 people for higher-intensity running. The duration rule leaves 11 with supported bouts. The window analysis averages rate errors, while the bout analysis sums rates over time before taking an absolute difference. Opposite errors within a bout can cancel.

Run `python scripts/bout_totals.py` to verify the input, then `node --test tests/bout-influence.test.mjs` to check the [interactive calculation](../showcase/influence.mjs). A separate implementation rebuilds the two model scores from the remaining rows in all 114 full and reduced groups.
