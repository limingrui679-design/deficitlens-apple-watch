# Does a different heart-rate sensor change the same model's error?

In the [WEEE study](https://www.nature.com/articles/s41597-022-01643-5), participants wore an Apple Watch and two chest sensors at the same time. We replayed each held-out session three ways, keeping Apple energy and participant characteristics unchanged. The question is whether the heart-rate **input** travels, not whether a whole alternative device works in a new population.

### Mean absolute error in active kcal/min

Average the windows within each person, then give each person equal weight. The raw column uses uncorrected Apple energy. The other columns use the same fitted ensemble with the indicated heart-rate source.

| Windows | n | Raw | Apple | Wahoo | Zephyr |
|---|---:|---:|---:|---:|---:|
| All | 811 | 1.585 | 1.032 | 0.977 | 0.981 |
| All, restricted to Apple-aligned seconds | 811 | 1.585 | 1.032 | 1.008 | 1.037 |
| At least half the seconds aligned for every sensor | 283 | 1.621 | 1.081 | 1.011 | 1.125 |
| Sitting | 150 | 0.604 | 0.152 | 0.148 | 0.139 |
| Standing | 158 | 0.660 | 0.209 | 0.208 | 0.207 |
| Lower cycling | 152 | 1.621 | 1.243 | 1.310 | 1.185 |
| Higher cycling | 153 | 2.742 | 1.699 | 1.467 | 1.400 |
| Lower running | 133 | 2.345 | 1.619 | 1.579 | 1.712 |
| Higher running | 65 | 2.764 | 2.231 | 1.959 | 2.220 |

Both substitutions reduced average error across all windows. They improved individual MAE for only **9 of 17** and **8 of 17** people respectively. Removing any one person's predictions from the aggregate left Wahoo's change between −0.095 and −0.016 and Zephyr's between −0.064 and −0.022. This is a sensitivity check on the scored sample, without retraining. On the 283 windows with better common coverage, Zephyr's direction reversed. That subset changes activity mix as well as data completeness.

### Is the difference about the readings or their availability?

Keep all 811 windows but hide each chest reading wherever Apple lacked an aligned heart-rate value. Neither chest stream introduced additional missing seconds. Wahoo's reduction shrank from 0.055 to 0.024 kcal/min; Zephyr went from a 0.051 reduction to a 0.005 increase. The Zephyr advantage depends on using the extra observations. This control holds availability fixed after alignment, not the underlying sensor sampling rates.

### Protocol and reproduction

1. Verify the registered [WEEE input](https://doi.org/10.5281/zenodo.6420886). Use the Wahoo HR stream in DataAverage and the Zephyr HR field from each participant's Summary file (nearest timestamp within one second). Treat nonpositive substitutes as missing. Apple retains the original 15-second nearest-match tolerance. Alignment is retrospective, not real-time.
2. Rebuild six heart-rate features including missingness and slope. Assert every other column, target and key stays identical. Split by participant as in the original pipeline: train on 12 Apple participants with group cross-fitting, leave the same four calibration participants unused for point prediction, and freeze the stack before scoring the 17th. Rotate the test person through all 17 folds. Neither chest stream enters training.
3. Match every Apple prediction, raw rate and reference by participant, activity and window start against the published benchmark within 0.00001 kcal/min. Report person- and window-weighted errors separately. Activity rows are subsets of the total. The second laboratory still has session totals only.

Use Python 3.12 with the pinned [benchmark environment](../requirements/verified-py312.txt) and the project installed in editable mode.

```sh
export DEFICITLENS_WEEE_ARCHIVE=./dataset.zip
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python transfer/sensors.py --check
python -m pytest -q tests/test_sensor_swap.py
```

[Aggregate results](sensors.json) · [Source](sensors.py) · [Cross-laboratory study](README.md)
