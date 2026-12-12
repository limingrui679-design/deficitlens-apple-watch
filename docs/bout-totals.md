# From 30-second errors to energy totals

Use the released leave-one-person-out predictions with their laboratory-derived active-energy reference. Form uninterrupted bouts within person and protocol activity. Break a bout at any gap other than 30 seconds. Add the measured and predicted energy rates multiplied by 0.5 minutes across each bout. Compare the raw watch, cohort affine correction, protocol MET comparator and ensemble on identical windows. The primary measure is the mean absolute bout-total error (kcal) giving each participant equal weight. Also report signed error and counts of people improving or worsening relative to the watch for each activity. Overall means include all observed bouts; no gap is filled. Preselect the largest absolute ensemble-versus-watch disagreement for drill-down, breaking ties by chronological case ID. This is a laboratory evaluation of the recorded intervals.

**Source audit before computing model errors.** Four adjacent activity pairs have start times less than 30 s apart at a phase boundary. Window-level exports omit exact phase-end times. Require a following window exactly 30 s later in the same phase to certify duration, dropping each run’s final window across every model. Integrate the window reference rate over that supported interval. The resulting estimand is energy over the supported portion of a laboratory bout.

## Results

Of 811 assessed windows, 717 intervals had a following start that certified a full 30 seconds in the same activity. They provided 90 continuous bouts among 17 people. The mean absolute bout error, giving each person equal weight, was 5.56 kcal for the raw watch, 6.00 for the affine correction, 27.10 for the protocol MET comparator and 3.68 for the ensemble. The ensemble improved the person-average absolute bout error for 13 of the 17 people. These are laboratory-derived reference estimates over the supported spans.

[Explore measured bouts and inspect signed error](https://limingrui679-design.github.io/deficitlens-apple-watch/#new-evidence) · [Matched bout totals](../showcase/bout-totals.json)
