# DeficitLens for Apple Watch

How closely do Apple Watch energy estimates track measured oxygen uptake? Compare watch readings and model corrections for people held out of training, across six recorded activities.

[**Explore activity and interval coverage**](https://limingrui679-design.github.io/deficitlens-apple-watch/) · [Verified report](artifacts/verified/report.html) · [Project guide](PROJECT_GUIDE.md)

![Raw-watch and held-out ensemble errors across six WEEE laboratory activities](showcase/activity-errors.png)

Across 811 paired windows from 17 participants, mean absolute error fell from 1.65 to 1.08 kcal/min. At higher-intensity running, the gap was much smaller: 2.60 versus 2.53 across 65 windows from 13 people. Switch between equal weighting per window and per participant to see where the average changes. The explorer also compares observed coverage and width for two prediction intervals.

## Reproduce

This command uses the included leave-one-participant-out predictions and checks the pooled errors against the independent model summary.

```bash
git clone https://github.com/limingrui679-design/deficitlens-apple-watch.git
cd deficitlens-apple-watch
python scripts/activity_replay.py
```

[Methods](docs/methodology.md) · [Model card](docs/model-card.md) · [Data provenance](PROJECT_GUIDE.md#data-provenance) · [Apple Health export workflow](PROJECT_GUIDE.md#audit-your-own-apple-health-export-locally) · [中文概览](docs/README.zh-CN.md)
