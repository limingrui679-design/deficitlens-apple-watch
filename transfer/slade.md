# When most people improve and mean error rises

[Explore the paired results](https://limingrui679-design.github.io/deficitlens-apple-watch/transfer.html#slade) · [Results and provenance](slade.json) · [Estimator](slade.py) · [Independent calculations](check_slade.py)

All 24 participants completed two walking trials and two cycling trials. Suppose each person spends 25% of the time cycling and the rest walking. The watch with the activity selected gives 14 people smaller absolute errors, yet its group mean error is 8.36 W higher (paired 95% interval −25.14 to 48.95 W). The count gives every improvement one vote. The mean also reflects how large each change was.

## Two watches on the same person

[Slade et al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC8277831/) measured two Series 1 watches alongside respirometry. The right wrist used default recording (roughly 60 s updates). The left used an activity setting (roughly 3 s). Hand, setting and update frequency vary together. These are comparisons of two recording setups. The authors interpolated power to seconds, so adjacent 30 s windows may share information.

| Measured activity | People | Trials | Default MAE, W | Selected MAE, W | Paired difference, W (95% interval) |
|---|---:|---:|---:|---:|---:|
| Walking | 24 | 48 | 56.14 | 118.13 | +61.98 (24.80 to 106.48) |
| Running | 13 | 24 | 139.76 | 150.14 | +10.39 (−17.80 to 34.89) |
| Stairs | 22 | 36 | 427.12 | 123.84 | −303.28 (−357.06 to −245.86) |
| Cycling | 24 | 48 | 283.10 | 130.60 | −152.50 (−184.30 to −117.69) |
| All recorded bouts | 24 | 156 | 221.96 | 128.02 | −93.94 (−121.58 to −58.28) |

For each nonoverlapping interval, average total power before taking the absolute difference from respirometry. Average errors within trial, then across a person's available trials, then across people. A positive difference means more error with the activity selected. Each interval above uses 20,000 paired participant bootstrap resamples, without adjustment for multiple exploratory comparisons. The 1,872 windows describe measurement coverage. Inference resamples people, preserving all within-person pairs.

## How the activity mix moves the comparison

Keep the same 24 people and vary only the cycling share p. Each person's error difference becomes (1 − p) × walking difference + p × cycling difference. The group mean crosses zero at 28.9% cycling. Omitting one person at a time retains the reversal in all 24 checks, with crossings from 22.3% to 31.2%. Using 60 s and 180 s windows moves the crossing to 28.5% and 28.7%. These scenarios reweight measured trials. An individual's daily routine and optimal setting remain unknown.

## A rule carried from WEEE to Stanford

For cycling and running, fit a separate zero-intercept slope for changes between consecutive 30 s windows. Source pairs must be adjacent within the same person and phase, with complete reference coverage. Multiply kcal/min by 4,184/60 to obtain watts. A difference cancels a constant resting offset within a trial. Differences can still reflect sensor lag, rounding and interpolation.

Minimize person-balanced absolute loss. For nonzero watch changes x, take the weighted median of reference change divided by x with weights |x| divided by the person's total pair count. Zero changes contribute constant loss. Constrain the slope to [0, 1]. Fit exclusively on [WEEE](https://doi.org/10.5281/zenodo.6420886), then compare with slopes zero (no change) and one (raw change) in the Stanford panel.

| Activity | WEEE people / pairs | Unconstrained slope | Frozen slope | Stanford pairs per setup |
|---|---:|---:|---:|---:|
| Cycling | 16 / 265 | −0.0386 | 0 | 528 |
| Running | 15 / 160 | −0.0444 | 0 | 264 |

Both rules match the no-change baseline exactly. This is a consequence of the fitted boundary, so there is no demonstrated incremental gain. Leaving one WEEE participant out raises the cycling slope to at most 0.0156. The target intervals condition on the frozen slopes. The original 16-input estimator needs active energy, raw HR, missingness and body measures unavailable together here. The released HR-based estimator reports watts.

## Reproduce

Use the [pinned arrays](https://github.com/pslade2/EnergyExpenditure/tree/363f0a59fc1d8cc086be56e7881cd4eedc700e5d/results/full_results). Follow the authors' steady-state notebook assignment even though the names suggest the reverse. `watch_int` is activity-specific and `watch_as_int` is default. Against `met_real`, the last 180 seconds reproduce the pooled steady-state mean absolute percentage errors of 25.22% and 43.28%, respectively. This check uses a different endpoint from the 30 s table. Apply `true_inds.T[:, 1:9]` to exclude 36 unobserved trial slots. Use seconds [0, 360) of each valid bout, excluding recovery.

From the installed project root, run the following. Each file is hash checked before loading. The second calculation uses independent trial loops and checks reported values.

```bash
set -e
directory="$(mktemp -d)"
revision=363f0a59fc1d8cc086be56e7881cd4eedc700e5d
for array in met_int met_real watch_int watch_as_int true_inds; do
  curl -fsSL --retry 3 "https://raw.githubusercontent.com/pslade2/EnergyExpenditure/$revision/results/full_results/$array.npy" -o "$directory/$array.npy"
done
python -m transfer.slade --input "$directory" --check
python -m transfer.check_slade --input "$directory" --check transfer/slade.json
python -m pytest -q tests/test_slade.py
```

To refit the source slopes, set `DEFICITLENS_WEEE_ARCHIVE` to the WEEE ZIP and run `python -m transfer.slade --input "$directory" --refit --check`. Only aggregate outputs are committed.
