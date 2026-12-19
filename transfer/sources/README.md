# Independent wearable data screen

Checked 19 December 2026. No independent release below supplied all 16 features and a synchronized 30-second reference. Evidence status describes what was checked. The sample sizes are study-specific and should not be summed.

The original estimator uses active energy and its observed fraction, six heart-rate (HR) features, weight, height, age, BMI, body-fat percentage, estimated resting expenditure, sex and activity family. The reference uses contemporaneous oxygen uptake and the same resting-energy convention. Whole-session totals, one-minute averages and peak oxygen uptake cannot recover those windows. A substitute watch would also change the input device.

| Source and evidence | Sample | Usable channels | Gap for the original model |
|---|---:|---|---|
| [Stanford](https://doi.org/10.1038/s41467-021-24173-x) · [paired replay](../slade.md) | 24 people, 156 valid bouts | Two Series 1 watch streams and respirometry, interpolated to seconds. Paired 30 s total power errors, activity mixes and a cross-study change rule. | Missing native active energy, raw HR and observation masks. The HR estimate is in watts. |
| [OpenMetabolics](https://doi.org/10.1038/s44172-026-00604-9) · [release](https://github.com/Harvard-Slade-Lab/A-smartphone-activity-monitor-that-accurately-estimates-energy-expenditure/tree/955f52ba106a98d622ee54d16243a1c9aaa70a88/2_real_world_validation_experiment) inspected | 28 walking folders | Apple HR, Fitbit energy and respiratory measurements. | Minute energy cannot recover native 30 s Apple values. Body fat is absent. Earlier training data overlap the Stanford study. |
| [WEEE](https://doi.org/10.5281/zenodo.6420886) · [versions](https://zenodo.org/api/records/6420886/versions) · ZIP inspected | 17 people, 811 scored windows | Apple Watch Series 6 active energy and HR, 1 Hz E4 HR, chest sensors, VO₂, body measures, activity phases. Also Fitbit HR and minute calories. | Original development sample. [Concept DOI](https://doi.org/10.5281/zenodo.6420884) points to the same study. E4 adds a sensor, Fitbit does not add independent participants or 30-second active energy. |
| [Garmin HRM-Dual and Empatica EmbracePlus](https://doi.org/10.21227/6d4b-st27) · [DataCite metadata](https://api.datacite.org/dois/10.21227/6d4b-st27) | Two protocols, counts unknown | COSMED K5, HR, respiratory measures, activity and METs. Protocol A includes VO₂. Protocol B includes wrist PPG. | No watch energy channel identified. Age, sex, height and weight were synthesized. Original dates removed. |
| [Fuller et al. Apple Series 2 and Fitbit](https://doi.org/10.7910/DVN/ZS2Z2J) · [metadata](https://api.datacite.org/dois/10.7910/dvn/zs2z2j) | 46 recruited, 3,656 Apple and 2,608 Fitbit minutes | Minute HR, steps, distance and calories, activity classification. Study used indirect calorimetry. | No paired 30-second watch and reference windows established. Public API file access could not be verified. |
| [Dublin Google Pixel Watch 3](https://doi.org/10.1371/journal.pone.0356808) · [pinned CSV](https://github.com/rorylambe/googlepixelwatch-validation/tree/f40a19c56166bec0b5f93c5d9cee96b64483f430) inspected | 34 rows, 30 energy pairs | Matched session kcal from the Pixel Watch and COSMED Quark CPET, VO₂max values. | Three example HR plots only. No numeric HR stream, synchronized energy series or body measurements in this CSV. |
| [Dublin Apple Series 9 and other models](https://doi.org/10.1371/journal.pone.0323741) and [Series 10](https://doi.org/10.1016/j.mcpdig.2026.100357) · [both CSVs](https://github.com/rorylambe/applewatch-validation/tree/6408f5d6586b723afc0504b00ccf92445699d554) inspected | 30 and 40 enrolled, 28 and 35 analyzed for VO₂max | Apple and COSMED VO₂max, device and inclusion flags. Series 10 adds sex and a percentile. | No energy pairs or HR series in either CSV. The [conference report](https://world.physio/congress-proceeding/accuracy-apple-watch-measuring-vo2max-heart-rate-and-energy-expenditure) describes more measurements than these releases supply. |
| [PAEE](https://doi.org/10.1371/journal.pone.0353261) · [workbook](https://osf.io/tkf2v/) inspected | 58 enrolled, 52 Apple pairs after study exclusion, 41 matched across watches | Apple, Garmin, Samsung, Fitbit and COSMED K5 cycling totals, body composition and demographics. | No aligned HR, energy or criterion time series. Session agreement and ranking are possible. |
| [Bath](https://doi.org/10.15125/BATH-00248) · [workbook](https://researchdata.bath.ac.uk/248/) inspected | 30 cycling pairs, 27–30 per task | Apple, Fitbit and COSMED activity totals, body measures. | No 30-second watch HR, active energy and criterion panel. Supports task-specific rankings. |
| [Harvard outdoor study](https://doi.org/10.3389/fdgth.2026.1926837) · [release](https://github.com/Harvard-Slade-Lab/Activity-specific-tracking-estimates-energy-expenditure-with-best-performance-outdoors/tree/90e00c2bcc1660ab7d608d70e5dbc56dfe04b810) inspected | 30 files, 29 cycling records, 26 with both watch errors | Apple Watch Series 1 and Fitbit Charge 4 absolute percentage errors by condition. | Missing signed energy pairs and synchronized model inputs. Supports bounds on scaling effects. |
| [Stanford seven-device study](https://doi.org/10.3390/jpm7020003) · published methods | 60 participants | ECG, calorimetry and watch measurements. Study analyzed the last minute of each stage. | No complete public 30-second stream identified. Analyses aggregate watch data to minutes. |
| [Korean resistance training](https://doi.org/10.3390/bioengineering13101099) · published methods and data statement | 70 men | Apple Series 8, Galaxy 5, Fitbit Charge 5, Garmin Vivosmart 5. Repeated HR measurements and session calorimetry. | Data by request. Energy measured over the workout. Resistance exercise lies outside the original activity families. |

## Independent session check

[Forward test by calendar day](calendar_replay.md) · [Aggregate results](calendar_replay.json)

[Pixel replication](pixel.py) verifies 34 unique participants and keeps 30 complete energy pairs without applying the separate VO₂max eligibility flag. It computes the watch minus COSMED difference and agreement limits using the sample standard deviation. All five estimates reproduce [the published results](https://doi.org/10.1371/journal.pone.0356808) at the reported precision.

| Measure | Estimate | Range after dropping one participant |
|---|---:|---:|
| Mean signed error, kcal | −8.43 | −10.59 to −5.59 |
| Mean absolute error, kcal | 26.10 | 23.86 to 26.90 |
| Mean absolute percentage error | 15.02% | 13.83% to 15.46% |
| Lower agreement limit, kcal | −72.75 | −74.16 to −63.18 |
| Upper agreement limit, kcal | 55.88 | 50.50 to 57.30 |

Run `python pixel.py --check` from this folder. The standard-library script checks the pinned CSV against SHA-256 in memory. An existing download can be supplied with `--input PATH`. [Aggregate output](pixel.json) contains no individual records. The deletion ranges measure sensitivity to the sample. They are distinct from confidence intervals. The measured quantity is **total energy per maximal treadmill test**.
