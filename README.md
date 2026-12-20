# DeficitLens for Apple Watch

How closely do Apple Watch energy estimates track measured oxygen uptake? Compare watch readings and model corrections for people held out of training, across six recorded activities.

| Start here | What you can check |
|---|---|
| [Quick start](#reproduce) | Recompute the activity errors from the bundled predictions. The [source replay](PROJECT_GUIDE.md#quick-start) also explains installation and data access. |
| [Case paths](docs/case-paths.md) | Choose a held-out prediction task, a device comparison, a private Apple Health audit or a planning scenario. |
| [External evidence](transfer/sources/README.md) | Check which cohorts supply watch signals and reference measurements at the same time resolution. The [evidence guide](docs/evidence-levels.md) distinguishes device agreement from full-model validation. |

**[Try one activity before choosing a watch](https://limingrui679-design.github.io/deficitlens-apple-watch/trial.html)** · Eight of 30 people would have switched to Fitbit after one walk. All eight had higher average errors on their other paired activities. [Compare missing outcomes and matched assignments](transfer/TRIAL.md).

[**What does the watch add?**](https://limingrui679-design.github.io/deficitlens-apple-watch/transfer.html?signalRef=median#signals) With 17 people held out one at a time, the full model reduced mean absolute error from 1.058 to 1.032 active kcal/min compared with an equally trained model using physical traits and activity. The training median for each activity did better at 0.964. On four later dates the full model led, 0.917 to 0.973. [Compare matched inputs, timing and the waist sensor](transfer/signal_value.md).

[**Test the correction in a new lab**](https://limingrui679-design.github.io/deficitlens-apple-watch/transfer.html#north) · On 130 running windows at Northwestern, the direction of the change depended on how waist counts were converted to calories. Both paired intervals include zero. [See the missing inputs and exclusions](transfer/northwestern.md) or [swap watch signals on later dates](https://limingrui679-design.github.io/deficitlens-apple-watch/transfer.html#minute).

[**How many setup mistakes erase the gain?**](transfer/SETUP_CHOICE.md) Selecting the recording stream by activity cut mean absolute error from 128.02 to 106.87 W across 24 held-out wearers. Reversing seven of 156 trials in the worst case erases that advantage.

[**Compare two watch settings at Stanford**](https://limingrui679-design.github.io/deficitlens-apple-watch/transfer.html#slade) · Selecting the activity reduced mean error for cycling and increased it for walking. In a scenario with 25% cycling, 14 of 24 people saw smaller errors, yet the group mean rose by 8.36 W. [Inspect the paired analysis](transfer/slade.md).

[**Can a minute hide a reversal?**](https://limingrui679-design.github.io/deficitlens-apple-watch/transfer.html#envelope) On 376 held-out half-minutes, an even division of Fitbit energy gives model error of 0.906 against 0.991 with Apple inputs. Other divisions of the same observed minute totals can reverse that result. [The model error limits](transfer/split_envelope.md) span 0.820 to 1.056 active kcal/min, with the same ambiguity under a second coverage assumption.

**What happens on later dates?** For ten new participants at the same lab, the [window-close model](transfer/forward.md) cut average absolute error from 1.793 to 0.917 kcal/min. A lookup by activity reached 0.973. Leaving out one date could switch their order.

**[Can a new data source reconstruct BMI?](transfer/profile/README.md)** For 2 of 17 participants, BMI calculated from height and weight differed from the supplied value by more than 0.5 kg/m². Recalculating BMI during both training and scoring lowered the error in leave-one-person-out tests but raised it on later dates. On a separate clock built from activity times, the refitted model with recalculated BMI scored 0.919 kcal/min against 1.797 for raw Watch energy.

In [Dublin](transfer/sources/calendar_replay.md), a separate test of whole-session energy favored keeping the Pixel Watch 3 reading. Daily recalibration increased error at all three starting points. [Compare the same eight runners across starting dates](https://limingrui679-design.github.io/deficitlens-apple-watch/transfer.html?testset=common_tail_mae#calendar).

[**Explore activity and interval coverage**](https://limingrui679-design.github.io/deficitlens-apple-watch/) · [Verified report](artifacts/verified/report.html) · [Project guide](PROJECT_GUIDE.md)

![Raw-watch and held-out ensemble errors across six WEEE laboratory activities](showcase/activity-errors.png)

Giving equal weight to each of 811 paired windows from 17 participants, mean absolute error fell from 1.65 to 1.08 kcal/min. At higher-intensity running, the gap was much smaller: 2.60 versus 2.53 across 65 windows from 13 people. Switch between equal weighting per window and per participant to see where the average changes. The explorer also compares observed coverage and width for two prediction intervals.

**[Bound missing time ↗](https://limingrui679-design.github.io/deficitlens-apple-watch/stress.html)** · 17 people · 811 windows · 94 unknown tails

Across 90 laboratory bouts, the ensemble reduces absolute error by 1.70 to 2.43 kcal per bout, depending on when each activity ended. During high-intensity running, the watch stays ahead. [Methods and results](validation/README.md)

**[Compare two laboratories ↗](https://limingrui679-design.github.io/deficitlens-apple-watch/transfer.html)** · 2 laboratories · 4 watch brands · 41 matched sessions

The frozen cycling correction increases error for all four watches. With ten local reference sessions, a selector avoids that correction in all 300 splits per device. The local median alone still performs best on average. [Methods and results](transfer/README.md)

**[How many exclusions would reverse that result?](transfer/frontier.md)** Even refitting on the most favourable 8 or more of 16 source participants and scoring on the most favourable 31 or more of 41 external sessions, the correction adds at least 48.70 kcal of mean absolute error on Apple. Fitbit is the first watch for which a reversal becomes possible, after excluding 18 external sessions.

**[Which watch travels better?](https://limingrui679-design.github.io/deficitlens-apple-watch/field.html)** Choosing a watch for each activity with five local wearers gives 19.77% error on those five and 21.82% on the other 25. Across all 142,506 splits, that choice never beat using Apple throughout on the same test wearers. [Study design and independent enumeration](transfer/FIELD_CHOICE.md)

**[Would the calibration travel outdoors?](transfer/outdoors.md)** The outdoor study releases percentage errors without their signs. Even the most favourable directions leave the fixed correction worse on both devices across 26 paired rides. The conclusion becomes uncertain after refitting on selected source subsets.

[**Does a band detect a change in cycling effort?**](transfer/load_steps/README.md) Twenty riders moved from 30 to 60 W in 10 W steps. Across 57 steps recorded by both KEEP and Xiaomi, the typical change for other riders predicted the change in measured energy within 0.73 kcal on average. Both bands beat assuming no change. Neither improved on the workload benchmark. [Check which devices reproduce the published table](transfer/load_steps/README.md#source-audit).


**[Do 109 of 114 windows cover both wearers?](https://limingrui679-design.github.io/deficitlens-apple-watch/bands.html)** All five misses fell on one person. The raw watch covered both sessions at the cost of wider intervals. [Review the calibration split](transfer/BANDS.md)

## What changes when only the heart-rate sensor changes?

Using the same Apple-trained models on 17 held-out participants, substituting Zephyr chest readings reduced person-weighted error from 1.032 to 0.981 kcal/min. When both inputs covered the same seconds, Zephyr's error rose to 1.037. [See how Wahoo compared across six activities](transfer/sensors.md) · [Replay the paired test](transfer/sensors.py)

**[Swap wrist sensors ↗](https://limingrui679-design.github.io/deficitlens-apple-watch/transfer.html#wrist)** · 17 people · 811 paired windows

Keeping Apple energy fixed, using Empatica E4 only to fill gaps in Apple heart rate reduced participant-weighted error from 1.032 to 0.959 kcal/min. Twelve people improved. On windows with complete Apple coverage, replacing every reading increased error. [Read the paired sensor experiment](transfer/e4.md).

## Can a smaller model rank riders in another laboratory?

The [paired ranking test](https://limingrui679-design.github.io/deficitlens-apple-watch/transfer.html#ordering) compares five methods across four watches on the same 41 riders. Body weight alone agreed with the laboratory on 552 of 812 pairs. The four-input model trained on laboratory measurements got 550 right with Apple. Changing the penalty could reverse their order. [See the resampling intervals and 656 paired omissions](transfer/ranking.md).

In a [third laboratory](transfer/bath.md), we applied the same coefficients to 30 riders without refitting. Weight alone again led the Apple model, 78.05% to 75.86%. The lead can reverse when a single rider is omitted. [Explore eight activities](https://limingrui679-design.github.io/deficitlens-apple-watch/transfer.html#bath).

The Bath study used different cycling workloads for the two groups. Across the 210 pairs at the same prescribed power, the model led by just half a correct pair. [Change the mix of pairs](https://limingrui679-design.github.io/deficitlens-apple-watch/transfer.html#protocol) · [Interval estimates and the protocol check](transfer/protocol.md).

## Energy over a measured bout

Of 811 assessed windows, 717 intervals had a following start that certified a full 30 seconds in the same activity. They provided 90 continuous bouts among 17 people. The mean absolute bout error, giving each person equal weight, was 5.56 kcal for the raw watch, 6.00 for the affine correction, 27.10 for the protocol MET comparator and 3.68 for the ensemble. The ensemble improved the person-average absolute bout error for 13 of the 17 people. These are laboratory-derived reference estimates over the supported spans.

Would the result change if one person were left out? Across all 17 exclusions, the ensemble reduced mean absolute error by **1.59–2.10 kcal per bout**. Higher-intensity running told a different story. The watch had the smaller error in 10 of the 11 exclusions. Choose an activity and omit one participant to inspect the difference.

[Explore measured bouts and inspect signed error](https://limingrui679-design.github.io/deficitlens-apple-watch/#new-evidence) · [Protocol and calculations](docs/bout-totals.md)

## Reproduce

This command uses the included leave-one-participant-out predictions and checks the pooled errors against the independent model summary.

```bash
git clone https://github.com/limingrui679-design/deficitlens-apple-watch.git
cd deficitlens-apple-watch
python scripts/activity_replay.py
```

[Methods](docs/methodology.md) · [Model card](docs/model-card.md) · [Data provenance](PROJECT_GUIDE.md#data-provenance) · [Apple Health export workflow](PROJECT_GUIDE.md#audit-your-own-apple-health-export-locally) · [中文概览](docs/README.zh-CN.md)
