# How many recording mistakes would erase the gain?

**Seven targeted trial reversals can erase the average advantage.** If mistakes fall uniformly across trials, the expected error first reaches the comparison at 25 reversals. If an entire person's setup is reversed for all activities, three strategically chosen people suffice. These are stress tests on paired recordings.

## Choose the setup before scoring the wearer

Using the [five locked arrays from Slade et al.](slade.md), hold out one of 24 wearers at a time. Each of the other 23 people gets equal total weight, spread over their available trials. Search all 16 mappings from four protocol activities to the two recorded streams. Minimize weighted absolute error in watts, then evaluate only the excluded person's measurements. Repeat with the worst possible reversals of up to 5% or 10% of training trials, rounding the count up. Break ties by the original error and then the binary rule in ascending order.

Every fold chose the default setup for walking and running and the activity-specific setup for stairs and cycling. All three training budgets gave the same answer. At 30 seconds the rule lowered error for 20 wearers and raised it for four relative to always using the activity-specific recording.

| Window | All default | All specific | Held-out rule | Worst 6 reversals | Worst 7 reversals |
|---|---:|---:|---:|---:|---:|
| 30 s | 221.96 | 128.02 | 106.87 | 127.13 | 129.99 |
| 60 s | 220.41 | 124.81 | 103.24 | 123.67 | 126.58 |
| 180 s | 216.23 | 117.38 | 93.40 | 114.48 | 117.39 |

Mean absolute error in W, first averaged within a trial, then within a person. Each setting uses the same 156 six-minute trials. The 180-second reversal clears the threshold by just 0.012 W. Three window sizes are sensitivity checks on the same recordings.

## Why the mistakes matter

For each held-out trial compute the change in weighted error from taking the opposite stream. The exact worst case adds the largest positive changes up to the reversal budget. An independent take-or-skip recursion verifies all 157 budgets. Group the signed changes by person *before* optimizing to ask what happens if an entire setup is inverted. For a uniform sample of exactly k trials, the expected change equals k times the average signed change.

The calculation assumes the protocol activity is known. Left versus right wrist, sampling frequency and mode change together. The authors interpolated both streams. The comparison tests stream selection on a separate watch cohort. A real setting change, causal benefit or validation of the full WEEE predictor would require additional data.

[Results and curves](setup_choice.json) · [Code](setup_choice.py) · [Checks](test_setup_choice.py) · [Source and commands](../.github/workflows/device-switch.yml)

```sh
python -m pytest -q transfer/test_setup_choice.py
python -m transfer.setup_choice --input /path/to/stanford --check
```
