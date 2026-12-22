# How well the models do

Every score behind the summary in the README: the smog-day chance, PAQI's maps, this project's own forecast, the comparison with published studies, and the chat's AI.

[← Back to the README](../README.md)

The site shows four kinds of prediction, and this project adds a fifth of its own, a next-day forecast for each monitor (section 4). None of them is a live forecast: every score below is retrospective, on archived data. Section 5 sets the results beside published studies of the same cities.

| Prediction | Whose | Scored on | Headline | Simple baseline |
|---|---|---|---|---|
| Smog-day chance, 2021–2025 (24 h horizon) | This project's research | 2,096 held-out forecasts, 4 cities | Brier 0.079, 1,851 right at 50% | Persistence got 1,870 right. See [new crossings](#new-crossings-and-continuations). |
| Smog-day chance, Oct–Dec 2026 (24 h ahead) | This project, experimental | 253 days, 4 cities, **in-sample** | Brier 0.069; 92% right | Always the commoner answer: 58% right |
| Daily estimate map (district values) | PAQI | 18,703 district-days with a measurement, 2025–2026 | MAE 19.7 µg/m³, r 0.84, same smog-day call 89% | Measured mean 64 µg/m³ |
| Forecast map at monitors, 3-hourly | PAQI | ~37,000 monitor-readings at 24 h, 11 Nov – 4 Dec 2026 | MAE 56 µg/m³ at 24 h; reads 17 µg/m³ low | The reading when it was issued: MAE 45 µg/m³ |
| Next-day daily mean at each monitor, 2025–2026 | This project, frozen before scoring | 53,341 held-out monitor-days, up to 380 monitors | MAE 15.9 (2025) and 15.4 (2026) µg/m³; same smog-day call 91% | Tomorrow = today: MAE 15.9 and 15.6; 91% |

![Figure 3: Brier loss of the 13 models, calibration, and held-out days called right by city](images/fig3-results.png)

**Figure 3.** **a** Brier loss of the 13 probability models (lower is better), 24 h (filled) and 72 h (open). Dark orange: the three components; light orange: the recurrent networks; black: the ensembles; grey: baselines. Values quoted from the research's model comparison. **b** Calibration of the chances on held-out days, 2021–2025: the mean chance given in each band against the share of those days that were smog days (marker area ∝ days). **c, d** Held-out days by city at 24 and 72 hours: smog days called, clean days called, smog days missed and false alarms.

Every number in this section that is not marked as cited is recomputed from the files the site ships:

```powershell
python pipeline/model_scores.py   # writes docs/model-scores.json; reads only public/full
python pipeline/own_forecast.py   # trains and scores this project's next-day forecast; writes docs/own-forecast.json
python pipeline/figures.py        # redraws Figures 1-3 into docs/images (needs matplotlib)
```

**Terms.**

- **Brier**: the mean squared error of a probability (0 is perfect; always saying 50% scores 0.25).
- **Skill**: 1 − Brier ÷ the Brier of always saying the period's own smog-day rate. Above 0 beats that constant; the constant is in-sample, so this baseline is generous.
- **Right at 50%**: the share of days called correctly when a chance of 50% or more counts as "smog".
- **Commoner answer**: always saying whichever of "smog" or "no smog" happened more often in that period. Any useful forecast should beat it.
- **Hit rate**: the share of smog days that were called.
- **False alarms**: the share of "smog" calls that turned out wrong.
- **Right / wrong**: a day counts as right when the forecast lands on the same side of 75 µg/m³ as what was measured. For a chance, "smog" means 50% or more. **Caught** and **missed** split the smog days; a **false alarm** is a smog call on a clean day.

## 1. The smog-day chance (probability of a smog day)

The research behind it asks how well an exceedance of Pakistan's 75 µg/m³ target can be forecast as a probability, 24 and 72 hours ahead, issued at 08:00 Pakistan time for Lahore, Karachi, Islamabad and Peshawar. It uses one US reference monitor per city. A past-only replay, with monthly test blocks from January 2021 until the monitors' records end in March 2025 (Islamabad is extended to December 2025), compares thirteen probability models on identical forecasts. Figure 2 shows the model.

**The model comparison** (cited from the research). Brier loss, equal-city and equal-month, on the months all four cities share (16 at 24 hours, 14 at 72):

| Model | 24 h | 72 h |
|---|---:|---:|
| 90-day event rate | 0.1872 | 0.1850 |
| persistence (latest completed mean) | 0.1166 | 0.1790 |
| point forecast + threshold | 0.1391 | 0.1721 |
| calendar-neighbourhood rate | 0.1053 | 0.1103 |
| seasonal Fourier logistic | 0.0984 | **0.1040** |
| SARIMAX, annual Fourier terms | 0.1008 | 0.1072 |
| residual ECDF | 0.1011 | 0.1290 |
| Gaussian residual | 0.1025 | 0.1294 |
| LightGBM event classifier | 0.1003 | 0.1523 |
| LSTM sequence classifier | 0.1010 | 0.1453 |
| GRU sequence classifier | 0.0907 | 0.1537 |
| three-component ensemble | 0.0955 | 0.1269 |
| hybrid ensemble (with GRU) | **0.0889** | 0.1265 |

At 24 hours the hybrid ensemble, which averages three probability estimates with a gated recurrent network, had the lowest Brier loss (0.0889, against 0.1008 for SARIMAX and 0.1010 for an LSTM). At 72 hours a seasonal model led (0.1040). The ensembles beat a 90-day event rate at both horizons.

A two-stage rule, in which other cities propose a recalibration and earlier local outcomes can veto it, did not show a measurable gain: its intervals included zero. It was about 0.001 better than the plain ensemble at 24 hours, interval −0.005 to +0.002. On calibration, low and very high chances sit close to the diagonal. Mid-range chances ran high: days given about 80% turned out to be smog days only about 50–65% of the time.

![Calibration by probability band and alert-cost sensitivity](images/research-calibration-cost.png)

![Brier-loss differences for the ensemble against baselines, and for the updating rules against their base](images/research-baselines-updates.png)

**As shown on the site, 2021–2025.** The chances on the site are the paper's three-component ensemble (residual ECDF, Gaussian residual and LightGBM classifier, without the GRU) with the two-stage rule (`p_two_stage` in the paper's operational predictions), scored against the US monitor's [24-hour target window](DATA.md). These scores are pooled over all days that have an outcome, so they are not comparable with the equal-month table above.

| City | Horizon | Days | Smog days | Brier | Skill | Right at 50% | Commoner answer | Hit rate | False alarms |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Lahore | 24 h | 511 | 340 | 0.071 | 0.68 | 89% | 67% | 93% | 9% |
| Karachi | 24 h | 394 | 96 | 0.094 | 0.49 | 86% | 76% | 79% | 32% |
| Islamabad | 24 h | 627 | 110 | 0.052 | 0.64 | 92% | 82% | 72% | 18% |
| Peshawar | 24 h | 564 | 209 | 0.106 | 0.55 | 85% | 63% | 87% | 25% |
| **All four** | 24 h | 2,096 | 755 | 0.079 | 0.66 | 88% | 64% | 86% | 18% |
| **All four** | 72 h | 1,847 | 683 | 0.097 | 0.59 | 86% | 63% | 87% | 21% |

Islamabad runs to December 2025 on the extended embassy record; the other cities end when their monitors did (February–March 2025). The per-city 72-hour rows are in `docs/model-scores.json`.

### New crossings and continuations

See the [threshold sweep and calibration study](WARNINGS.md) for the full tradeoff at matched false alarm counts and the probability bands for each prior state.

**The model caught 42% of new crossings and 94% of continuations.** Of 653 correct smog alerts, 606 came when the previous 24-hour mean was already above 75 µg/m³. These are changes between two averages. They do not locate the first polluted hour or prove how much warning a reader would have had.

Run `python pipeline/crossings.py` from the repository root. This is a new breakdown of previously inspected predictions. One row is one city at one 08:00 PKT issue time. The [library](../public/full/alert-library/index.json) has 2,785 such 24 h forecasts including both Islamabad feeds. Excluding 689 with filled or missing outcomes leaves 2,096. The experimental 2026 series is separate.

- A **new crossing** starts with `past ≤ 75` and ends with `mean > 75`. A **continuation** has both means above 75. [Window definitions](DATA.md) give the exact hours.
- The model alerts at `p ≥ 0.5` using the original probability. **Persistence** alerts whenever `past > 75`. Both use the same rows. The two false alarm columns count alerts with an outcome at or below 75, grouped by the same starting state.

| City | Issues | New hits/events | New false alarms | Continued hits/events | Continued false alarms | Model right | Persistence right |
|---|---:|---:|---:|---:|---:|---:|---:|
| Lahore | 511 | 7/27 | 10 | 310/313 | 21 | 457 | 458 |
| Karachi | 394 | 10/21 | 16 | 66/75 | 20 | 338 | 350 |
| Islamabad | 627 | 11/23 | 7 | 68/87 | 10 | 579 | 585 |
| Peshawar | 564 | 19/41 | 26 | 162/168 | 33 | 477 | 477 |
| All four | 2,096 | 47/112 | 59 | 606/643 | 84 | 1,851 | 1,870 |

Of 1,339 forecasts starting at or below 75, persistence missed all 112 crossings with zero false alarms. The model caught 47, missed 65 and raised 59 false alarms. Of 757 starting above 75, persistence caught all 643 continuations with 114 false alarms. The model missed 37 continuations and reduced false alarms to 84. With equal costs for misses and false alarms, persistence made **19 fewer errors**. This comparison concerns binary calls at one cutoff. It does not rank probability calibration.

**Sensitivity to filled inputs.** Requiring `input_estimated = false` removes 827 more forecasts with a filled value anywhere in the preceding 72 hours of PM inputs. This changes the mix of dates. On the remaining 1,269 forecasts, persistence again has slightly more correct calls. It catches 0/67 new crossings and 364/364 continuations, with 63 false alarms.

| City | Issues | New hits/events | New false alarms | Continued hits/events | Continued false alarms | Model right | Persistence right |
|---|---:|---:|---:|---:|---:|---:|---:|
| Lahore | 291 | 4/18 | 6 | 165/167 | 12 | 257 | 259 |
| Karachi | 222 | 7/11 | 6 | 50/56 | 11 | 195 | 199 |
| Islamabad | 424 | 8/15 | 1 | 39/53 | 6 | 396 | 397 |
| Peshawar | 332 | 13/23 | 16 | 88/88 | 18 | 288 | 284 |
| All four | 1,269 | 32/67 | 29 | 342/364 | 47 | 1,136 | 1,139 |

### Experimental low-cost forecast

**The experimental 2026 model (October to December 2026).** The paper's reference monitors stopped reporting in 2025 (Islamabad's in February 2026). The 2026 chances therefore come from a separate model:

- It uses the paper's code, retrained on AirGradient low-cost sensors, which are corrected towards the embassy monitor with a monthly bridge fitted while both ran.
- Its final probability blends the two-stage model with persistence. The weight was tuned on these same October–December issues, so **the scores below are in-sample**.
- They are also scored against the corrected sensors, not a reference monitor.
- The site labels these chances experimental.

| City | Days | Smog days | Brier | Skill | Right at 50% | Commoner answer | Hit rate | False alarms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Lahore | 64 | 47 | 0.029 | 0.85 | 97% | 73% | 98% | 2% |
| Karachi | 64 | 6 | 0.083 | 0.03 | 89% | **91%** | 33% | 60% |
| Islamabad | 64 | 15 | 0.054 | 0.70 | 94% | 77% | 87% | 13% |
| Peshawar | 61 | 37 | 0.110 | 0.54 | 87% | 61% | 100% | 18% |
| **All four** | 253 | 105 | 0.069 | 0.72 | 92% | 58% | 93% | 12% |

These are the 24-hour scores. At 72 hours, Karachi (skill −0.03) and Peshawar (−0.02) do no better than the constant rate. In Karachi, smog days are rare: always saying "no" was right more often than the model.

The correction itself, scored only on months after its fit, is cited from the research:

- daily correlation with the embassy monitor 0.95, MAE 10.6 µg/m³ (23.0 uncorrected);
- same smog-day call on 90% of days (81% uncorrected).

All of these fall short of the gates the paper set for its own monitor feed, such as a daily MAE of 5 or less.

The strictest check scored the model against Islamabad's embassy monitor over its last winter (October 2025 to February 2026). It **failed** the preregistered calibration rule at both horizons: chances of 20–50% (24 hours) and 50–80% (72 hours) were each more than 25 points off. Its Brier was 0.126 at 24 hours, against 0.150 for persistence. The daily runs were stopped on 6 December 2026, when the site became a fixed archive.

**Right and wrong, by city.** How many days the 24-hour chance called right and wrong (a chance of 50% or more counts as a "smog" call):

| City | Days | Right | Wrong |
|---|---:|---:|---:|
| Lahore | 511 | 457 | 54 |
| Karachi | 394 | 338 | 56 |
| Islamabad | 627 | 579 | 48 |
| Peshawar | 564 | 477 | 87 |
| **All four, 2021–2025** | **2,096** | **1,851** | **245** |
| All four, Oct–Dec 2026 (experimental, in-sample) | 253 | 232 | 21 |

The full breakdown, with both horizons and how the wrong days split into missed smog days and false alarms: "Always the commoner answer" is how many days a forecaster would get right by always saying whichever of smog or no smog was more common there; a useful forecast has to beat it.

| City | Horizon | Days | Right | Wrong | Smog days | Caught | Missed | False alarms | Always the commoner answer |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **2021–2025, held out** | | | | | | | | | |
| Lahore | 24 h | 511 | 457 (89%) | 54 | 340 | 317 | 23 | 31 | 340 (67%) |
| Karachi | 24 h | 394 | 338 (86%) | 56 | 96 | 76 | 20 | 36 | 298 (76%) |
| Islamabad | 24 h | 627 | 579 (92%) | 48 | 110 | 79 | 31 | 17 | 517 (82%) |
| Peshawar | 24 h | 564 | 477 (85%) | 87 | 209 | 181 | 28 | 59 | 355 (63%) |
| **All four** | 24 h | 2,096 | 1,851 (88%) | 245 | 755 | 653 | 102 | 143 | 1,341 (64%) |
| Lahore | 72 h | 448 | 402 (90%) | 46 | 311 | 297 | 14 | 32 | 311 (69%) |
| Karachi | 72 h | 338 | 279 (83%) | 59 | 87 | 63 | 24 | 35 | 251 (74%) |
| Islamabad | 72 h | 576 | 514 (89%) | 62 | 102 | 71 | 31 | 31 | 474 (82%) |
| Peshawar | 72 h | 485 | 400 (82%) | 85 | 183 | 161 | 22 | 63 | 302 (62%) |
| **All four** | 72 h | 1,847 | 1,595 (86%) | 252 | 683 | 592 | 91 | 161 | 1,164 (63%) |
| **Oct–Dec 2026, experimental, in-sample** | | | | | | | | | |
| Lahore | 24 h | 64 | 62 (97%) | 2 | 47 | 46 | 1 | 1 | 47 (73%) |
| Karachi | 24 h | 64 | 57 (89%) | 7 | 6 | 2 | 4 | 3 | **58 (91%)** |
| Islamabad | 24 h | 64 | 60 (94%) | 4 | 15 | 13 | 2 | 2 | 49 (77%) |
| Peshawar | 24 h | 61 | 53 (87%) | 8 | 37 | 37 | 0 | 8 | 37 (61%) |
| **All four** | 24 h | 253 | 232 (92%) | 21 | 105 | 98 | 7 | 14 | 148 (58%) |
| Lahore | 72 h | 62 | 57 (92%) | 5 | 47 | 43 | 4 | 1 | 47 (76%) |
| Karachi | 72 h | 62 | 54 (87%) | 8 | 6 | 1 | 5 | 3 | **56 (90%)** |
| Islamabad | 72 h | 62 | 56 (90%) | 6 | 15 | 11 | 4 | 2 | 47 (76%) |
| Peshawar | 72 h | 59 | 43 (73%) | 16 | 37 | 30 | 7 | 9 | 37 (63%) |
| **All four** | 72 h | 245 | 210 (86%) | 35 | 105 | 85 | 20 | 15 | 140 (57%) |

Over 2021–2025 the chance beat the commoner answer in every city at both horizons, by about 22 points in Lahore and Peshawar, where smog days are common, and about 10 in Islamabad and Karachi, where they are rarer. Islamabad's are also the most often missed: 31 of 110 at 24 hours. At 24 hours the [matched persistence comparison](#new-crossings-and-continuations) puts the advantage over a constant in context. In Karachi in 2026, always saying "no smog" would have been right more often than the model.

## 2. PAQI's daily estimate map

From 2025 the map fills districts without a monitor, so it matters how close it is where a district does have one. The comparison takes the map's value for the district on each day that also has a measured value:

| Period | District-days | MAE | Bias | r | Same AQI level | Same smog-day call | Measured mean |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2025, all | 6,250 | 20.9 | −0.2 | 0.84 | 55% | 90% | 71 |
| 2025, smog season (Nov–Feb) | 2,117 | 33.0 | +1.1 | 0.72 | 61% | 85% | 124 |
| 2026, all | 12,453 | 19.1 | −3.7 | 0.84 | 54% | 89% | 61 |
| 2026, smog season (Nov–Feb) | 2,818 | 34.9 | **−18.2** | 0.78 | 54% | 84% | 118 |

The units are µg/m³; bias is map minus measured. The map is PAQI's model, and it probably draws on the same PAQI monitors, so this is a consistency check, not an independent test. PAQI's own figure for 2026 (MAE 19.4, r 0.86) is quoted under [The data](#the-data). As PAQI says, the map reads low in the 2026 smog season. Its AQI level matches the measured one on only about half of days.

## 3. PAQI's forecast map

- **Per district, 4 December 2026**: the site uses the forecast map as a district value only on 4–7 December, and only 4 December has measurements to check it against. That day's value is the mean of the shortest-lead forecast for each 3-hourly time, mostly issued 3 hours ahead. In the 48 districts with a measurement, it read **91 µg/m³ low on average** (MAE 92, measured mean 204), and still called the smog day correctly in 88%.
- **At the monitors, 11 November – 4 December 2026**: PAQI's archived forecast grids (from `hawanama.org/api/v1/open/forecast/grid/{run}/{lead}`, each a map for one valid hour), read at each monitor, against the monitor's reading at that hour. These are the pairs behind the chat's "did the forecast get it right?" answers. The baseline is the monitor's own reading when the forecast was issued, which at 24, 48 and 72 hours is the same hour of the day.

| Lead | Readings | PAQI forecast MAE | Reading when issued, MAE | Forecast bias |
|---|---:|---:|---:|---:|
| 3 h | 40,119 | 61.1 | **40.1** | −27.6 |
| 6 h | 39,372 | 59.0 | 58.5 | −24.4 |
| 12 h | 38,159 | **56.7** | 67.8 | −21.4 |
| 24 h | 37,057 | 56.2 | **44.8** | −17.2 |
| 48 h | 34,391 | 56.9 | **50.6** | −26.4 |
| 72 h | 32,052 | 58.2 | **55.3** | −31.1 |

The MAEs are on the same readings: those with both a forecast and a reading at the issue time. The bias is over all of the lead's forecasts.

Single 3-hourly readings in a smog season are noisy, and the forecast reads low at every lead. Simply repeating the reading at the issue time beat it at 3, 24, 48 and 72 hours. The forecast was better only at 12 hours, where the day–night cycle defeats persistence, and was level at 6.

## 4. This project's next-day forecast for each monitor

A forecast of each monitor's daily mean PM2.5 for tomorrow, made from the archive alone, so anyone can rerun and score it (`python pipeline/own_forecast.py`). Its design was written down in the script before any test score was seen:

- **What it forecasts**: tomorrow's daily mean at every PAQI and US monitor, the value the site shows. Low-cost sensors are left out, because they are uncorrected.
- **What it knows**: that monitor's daily means up to today (today, the two days before, 3- and 7-day means, today's change), its city's mean today and over the week, and the day of the year and week.
- **The model**: LightGBM on the log of the target, with the research paper's settings.
- **How it is tested**: model A is trained on everything up to 31 December 2024 and scored on all of 2025; model B is trained up to 31 December 2025 and scored on 2026. Nothing from a test year is used to fit or choose anything.
- **What it is compared with**: tomorrow = today (persistence), the 7-day mean, and, where they overlap, PAQI's forecast map at the same monitor (the mean of its 24-hour-lead 3-hourly forecasts for the day).

The test years were not touched while choosing the design, but the earlier station studies (below) did look at the 2025–26 winters, so treat this as exploratory. Training support is thin: 51 monitors before 2025, against 380 scored in 2026.

**Result: it ties tomorrow = today.** Mean absolute error, µg/m³, and the share of monitor-days on the right side of 75:

| Period | Monitors | Monitor-days | Ours | Tomorrow = today | 7-day mean | Ours right | Tomorrow = today right |
|---|---:|---:|---:|---:|---:|---:|---:|
| **2025 (model A)** | 154 | 15,276 | 15.9 | 15.9 | 18.9 | 92% | 91% |
| Lahore | 48 | 7,225 | 18.9 | 19.1 | 22.7 | 90% | 89% |
| Islamabad | 8 | 1,354 | 10.9 | 10.8 | 14.3 | 95% | 95% |
| Rawalpindi | 12 | 700 | 10.5 | 10.0 | 13.3 | 96% | 96% |
| Karachi | 13 | 1,576 | 8.2 | 8.4 | 9.4 | 93% | 93% |
| Peshawar | 11 | 675 | 17.1 | 17.3 | 21.0 | 93% | 93% |
| **2026 to 7 Dec (model B)** | 380 | 38,065 | 15.4 | 15.6 | 18.6 | 91% | 90% |
| Lahore | 75 | 12,842 | 19.8 | 20.2 | 23.4 | 88% | 87% |
| Islamabad | 29 | 2,561 | 9.5 | 9.6 | 13.2 | 94% | 93% |
| Rawalpindi | 18 | 2,042 | 9.7 | 9.7 | 12.0 | 94% | 94% |
| Karachi | 24 | 3,001 | 6.3 | 6.2 | 8.4 | 94% | 94% |
| Peshawar | 13 | 903 | 18.2 | 18.7 | 23.9 | 88% | 88% |
| **Smog season only (Nov–Feb), both years** | 347 | 14,281 | 26.4 | **25.6** | 32.8 | 91% | 90% |
| Lahore | 74 | 5,751 | 31.7 | **30.5** | 38.8 | 94% | 93% |

"All monitors" rows include every city, not only those listed. In the smog season, when forecasts matter most, the model is slightly *worse* than tomorrow = today. It mostly learned to repeat today's value.

**Right and wrong smog-day calls, by city** (2025 and 2026 together). In short:

| City | Monitor-days | Right | Wrong |
|---|---:|---:|---:|
| Lahore | 20,067 | 17,837 | 2,230 |
| Islamabad | 3,915 | 3,690 | 225 |
| Rawalpindi | 2,742 | 2,596 | 146 |
| Karachi | 4,577 | 4,300 | 277 |
| Peshawar | 1,578 | 1,419 | 159 |
| **All monitors** | **53,341** | **48,515** | **4,826** |

In full, beside tomorrow = today:

| City | Monitor-days | Smog days | Ours: right | Wrong | Missed smog days | False alarms | Tomorrow = today: right | Wrong |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **All monitors** | 53,341 | 17,181 | 48,515 (91%) | 4,826 | 3,179 | 1,647 | 48,296 (91%) | 5,045 |
| Lahore | 20,067 | 8,658 | 17,837 (89%) | 2,230 | 1,532 | 698 | 17,674 (88%) | 2,393 |
| Islamabad | 3,915 | 780 | 3,690 (94%) | 225 | 146 | 79 | 3,680 (94%) | 235 |
| Rawalpindi | 2,742 | 555 | 2,596 (95%) | 146 | 73 | 73 | 2,593 (95%) | 149 |
| Karachi | 4,577 | 554 | 4,300 (94%) | 277 | 151 | 126 | 4,299 (94%) | 278 |
| Peshawar | 1,578 | 615 | 1,419 (90%) | 159 | 84 | 75 | 1,418 (90%) | 160 |

**Against PAQI's forecast map, on identical monitor-days** (14 November – 4 December 2026, the days with PAQI forecasts in the archive). The comparison is not quite even: PAQI's 24-hour-lead forecast for 02:00 tomorrow was issued at 02:00 today, while ours and tomorrow = today use all of today, about half a day more information on average.

| City | Monitor-days | Ours | Tomorrow = today | PAQI forecast map | Ours right | Tomorrow = today right | PAQI right |
|---|---:|---:|---:|---:|---:|---:|---:|
| **All monitors** | 3,622 | 28.6 | 26.8 | 45.2 | 93% | 93% | 88% |
| Lahore | 947 | 37.9 | 33.6 | 58.4 | 99% | 99% | 99% |
| Islamabad | 443 | 14.5 | 13.2 | 21.0 | 89% | 89% | 82% |
| Rawalpindi | 214 | 16.2 | 16.3 | 32.1 | 89% | 89% | 90% |
| Karachi | 298 | 15.4 | 15.2 | 19.9 | 76% | 77% | 58% |
| Peshawar | 143 | 33.9 | 34.7 | 40.9 | 87% | 84% | 90% |

Our forecast had a lower error than PAQI's map on all 21 days, with the information advantage above, and tomorrow = today beat both. PAQI's map is a regional model sampled at a point, not a station forecast; here it reads low in Lahore (−21 µg/m³) and high in Rawalpindi (+19). PAQI's separately published *station* forecasts are a different product: in an earlier comparison on other station-days (below) they scored level with tomorrow = today.

**Earlier station studies (cited).** These come from the earlier next-day station studies. Their per-row predictions are not in this repository, so they are quoted, not recomputed. They are not shown as live values on the site.

- **616 held-out station-days, 22 monitors, 4 cities**: a frozen temperature model reduced MAE from 19.22 to 18.34 µg/m³ against persistence. An "evening" challenger reached 17.00 but missed 76 of 81 sharp rises.
- **Against PAQI's published next-day station forecasts** (3,729 identical station-days, 15 November – 4 December 2026): PAQI 31.29, persistence 31.12, this project's ridge model 31.86, its station-adaptive version 30.44. The adaptive model won on only 7 of 20 dates, and the interval of its advantage includes zero.
- **A model of changes from carry-forward, corrected with archived forecast weather**: 30.91 against 33.63 for carry-forward, on 5,790 matched station-days. This is exploratory and not used on the site.

## 5. Compared with published studies

Published studies of PM2.5 forecasting in these cities report errors for a daily concentration, not a probability, and rarely include a "tomorrow = today" baseline. To give a common footing, each study's own numbers (read from the papers) are set beside what this project's forecast and tomorrow = today score at the cities' US monitors as archived here. **These are context, not a ranking**: the papers' days, gap filling and data sources differ from this archive's.

| Study | What it forecasts | Test | Their best model, MAE (RMSE), µg/m³ | Here, same monitors: ours / tomorrow = today, MAE (RMSE) |
|---|---|---|---|---|
| Iftikhar et al. 2024 | Daily mean, 1 day ahead, data "primarily from sensors located at United States embassies"; 1.9–3% missing days filled | 1 Jun 2022 – 31 May 2023, chronological | See the table below | See the table below |
| Qureshi et al. 2025 | Daily mean, 1 day ahead, the four cities, data from IQAir, 2019–2023 | Split not stated in the text | Islamabad – (7.9); Lahore 10.1 (12.5); Karachi 6.0 (7.7); Peshawar 10.9 (13.6) | Tomorrow = today at the US monitors, 2019–2023: Islamabad 10.4 (15.5); Lahore 32.4 (49.7); Karachi 12.0 (21.4); Peshawar 23.1 (39.0) |
| Waseem et al. 2022 | Daily and hourly, Lahore, Islamabad, Karachi | 30 days, Jan–Feb 2021 | Reports percentage error (MAPE) only: daily 28.2% Lahore, 15.1% Islamabad, 42.1% Karachi | Not comparable; no absolute error is given |
| Murad et al. 2021 | Probability that PM2.5 exceeds 15 µg/m³ (the CAQI "very low" limit) over the next 24 h, Trondheim, Norway | January 2020 | Brier 0.02–0.04 across four stations; recall 0.00–0.46 (share of exceedances caught) | The smog-day chance here: Brier 0.079 at 24 h, 86% of smog days caught (653 of 755) |

**Iftikhar et al., city by city**, over their test year. MAE (RMSE), µg/m³:

| City | Their best model (ESMV), 365 days, gaps filled | Days scorable here | This project's forecast | Tomorrow = today |
|---|---:|---:|---:|---:|
| Islamabad | 15.3 (20.3) | 226 | 10.5 (16.7) | 10.1 (15.5) |
| Lahore | 34.2 (48.3) | 96 | 22.7 (32.8) | 24.5 (36.0) |
| Karachi | 16.1 (23.0) | 130 | 4.9 (6.8) | 4.8 (6.7) |
| Peshawar | 24.1 (35.1) | 213 | 24.7 (45.2) | 25.1 (49.3) |

What this shows:

- **Iftikhar et al.** is the closest match: the cities' US monitors, daily means, one day ahead, and a test year after its training years. But the series are not the same. The paper reports under 3% of days missing; the archive here has a complete daily mean for only 165 (Lahore) to 277 (Islamabad) of that year's days, and 96 to 226 that also have the previous days a forecast needs. So the error levels cannot be compared directly. The paper's own relative measure is its MASE, the error divided by that of a one-step naive forecast "made in the sample": 0.89–0.92. Ours, on the archived days, ranged from 7% better (Lahore 22.7 against 24.5) to 4% worse (Islamabad 10.5 against 10.1) than tomorrow = today.
- **Qureshi et al.** report errors two to four times *smaller* than tomorrow = today scores at these cities' US monitors over the same years (Lahore RMSE 12.5 against 49.7). Their data come from a different source (IQAir), and the text does not state how the test days were chosen, so the numbers cannot be put side by side.
- **Murad et al.** is the closest probabilistic study found, but for a rare, low threshold in Norway: a low Brier is easier when exceedances are rare, and their models caught under half of them. It is listed for method, not as a benchmark.
- No published study found here reports a probability for Pakistan's 75 µg/m³ daily target, so the smog-day chance has no like-for-like published comparison. The thirteen-model table in section 1 is its closest benchmark.

Sources: Iftikhar, H. et al. (2024) [Short-term PM2.5 forecasting using a unique ensemble technique for proactive environmental management initiatives](https://www.frontiersin.org/journals/environmental-science/articles/10.3389/fenvs.2024.1442644/full), *Front. Environ. Sci.* 12:1442644. Qureshi, M. et al. (2025) [A hybrid STL-based ensemble model for PM2.5 forecasting in Pakistani cities](https://www.mdpi.com/2073-8994/17/11/1827), *Symmetry* 17:1827. Waseem, K. H. et al. (2022) [Forecasting of air quality using an optimized recurrent neural network](https://www.mdpi.com/2227-9717/10/10/2117), *Processes* 10:2117. Murad, A. et al. (2021) [Probabilistic deep learning to quantify uncertainty in air quality forecasting](https://www.mdpi.com/1424-8220/21/23/8009), *Sensors* 21:8009. The "same monitors" numbers are in `docs/own-forecast.json` (`literature_window`); the comparison year's fit was trained only on days before 1 June 2022.

## 6. The chat's AI

- **Type of question**: on 36 test questions (English and Urdu, including questions about what things mean), the in-browser model picked the right type for 34. This was measured across two runs, because the GPU dropped the model once partway and the remaining 14 were rerun. The two misses were "Where does the data come from?" in both languages, called off-topic, which the app overrides. This measures `classify()` only; the questions and the script are in [tests/chat-classify-eval.js](../tests/chat-classify-eval.js).
- **Numbers**: the model never supplies them. Its English summaries are discarded if they contain a number that is in neither the computed facts nor the question.

## Not used

The Copernicus CAMS global model was tried as a filler for districts with no sensor. It put Lahore's winter days at about half the measured level and matched the AQI level on only 35% of days.

## 7. Conformal prediction intervals

90% intervals for hourly PM2.5 at the US monitors in Lahore, Karachi and Islamabad, monthly test blocks 2021–2025, pooled over the cities. Coverage is the share of outcomes inside the interval (the promise is 90%); width is the mean interval width in µg/m³. "Smog season" is November to January; "rest" is February to October. The values are in `docs/conformal-intervals.csv`; they are cited from the research, not recomputed here.

| Method | Horizon | Coverage, rest | Coverage, smog season | Width, rest | Width, smog season |
|---|---|---:|---:|---:|---:|
| Split conformal | 1 h | 90.0% | 73.6% | 79 | 126 |
| Conformalized quantile regression | 1 h | 91.5% | 86.3% | 61 | 151 |
| Adaptive conformal (ACI, step 0.01) | 1 h | 91.2% | 89.4% | 68 | 179 |
| ACI, ensemble of step sizes | 1 h | 90.7% | 89.2% | 65 | 171 |
| Normalized by recent volatility | 1 h | 89.8% | 88.7% | 67 | 179 |
| Mondrian (calibrated per season) | 1 h | 92.1% | 90.2% | 80 | 189 |
| Gaussian errors (not conformal) | 1 h | 92.9% | 77.5% | 94 | 136 |
| Split conformal | 24 h | 88.6% | 73.9% | 114 | 206 |
| Conformalized quantile regression | 24 h | 91.3% | 85.0% | 92 | 224 |
| Adaptive conformal (ACI, step 0.01) | 24 h | 90.0% | 87.4% | 106 | 278 |
| ACI, ensemble of step sizes | 24 h | 88.9% | 85.8% | 104 | 275 |
| Normalized by recent volatility | 24 h | 88.2% | 89.7% | 100 | 309 |
| Mondrian (calibrated per season) | 24 h | 91.8% | 90.2% | 117 | 302 |
| Gaussian errors (not conformal) | 24 h | 90.6% | 74.9% | 126 | 206 |
| Split conformal | 72 h | 86.6% | 75.6% | 119 | 231 |
| Conformalized quantile regression | 72 h | 90.8% | 84.8% | 103 | 244 |
| Adaptive conformal (ACI, step 0.01) | 72 h | 88.5% | 84.8% | 121 | 300 |
| ACI, ensemble of step sizes | 72 h | 87.0% | 83.1% | 122 | 313 |
| Normalized by recent volatility | 72 h | 87.4% | 89.2% | 109 | 341 |
| Mondrian (calibrated per season) | 72 h | 91.9% | 90.1% | 132 | 335 |
| Gaussian errors (not conformal) | 72 h | 88.8% | 75.6% | 130 | 230 |

Online methods (ACI and its ensemble) learn only from outcomes that would already have been known: a 24-hour forecast's outcome arrives 24 hours later. Mondrian uses only earlier forecasts from the same season whose outcomes were known by the start of the test month.
