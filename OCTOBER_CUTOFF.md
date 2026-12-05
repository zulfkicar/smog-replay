# October 31 freeze: replay and live trial

Development targets must be dated on or before 31 October 2026. The four eligible training series yield 5,073 feature/label examples; their actual last target is 28 February 2025. Moving the ceiling did not add rows. The fitted coefficients are frozen in [the manifest](docs/research/oct31-freeze.json). The seven-day station correction was conceived after studying November–December; this is **not** a model demonstrably pre-registered on October 31.

### Exposure audit before the extended replay

| Target dates | What we found in prior project artifacts |
|---|---|
| Nov 1–10 | No scored daily PAQI pairs in the earlier run. The monthly station retrieval script requested November, but the saved network-history series contain no usable station-days here. No evidence in this repository of tuning the daily challenger on these targets. Not proof that nobody inspected a public report. |
| Nov 11–14 | The geographic archive starts Nov 11. It displayed and evaluated hourly grid forecasts and archived station readings. These dates are exposed in another task. The earlier daily head-to-head first used **Nov 14 as issue day for the Nov 15 target**, not as a scored daily target. |
| Nov 15–Dec 4 | Previously scored and inspected: 3,729 pairs. The error-correction rule was motivated by those results. November 20–December 3 observations also informed live site enrollment. |

Evidence: [prior matched ledger](docs/research/paqi-daily-pairs.csv.gz), [dated grid catalogue](public/full/catalog.json), [hourly scorer](build_skill.py), [station histories](public/full/network-history.json), [enrollment rule](winter_enroll.py). The audit describes recorded use, not an exhaustive human-access log.

### Same station, target and unit: MAE in µg/m³

| Target window | Dates / pairs | Hawanama | 24h carry | Frozen adaptive |
|---|---:|---:|---:|---:|
| Nov 1–14, legacy timestamps | 13 / 2,061 | 44.18 | **38.17** | 38.87 |
| Nov 15–Dec 4, explicit issue provenance | 20 / 3,729 | 31.29 | **31.12** | 31.47 |
| November only | 29 / 5,012 | **32.86** | 33.19 | 33.95 |
| Dec 1–4 | 4 / 778 | 55.28 | 36.44 | **35.10** |
| Combined | 33 / 5,790 | 35.88 | **33.63** | 34.10 |

300 exact station IDs, 85 reported cities. The only unscored target is Nov 4: the archived run was generated after the target day began in Pakistan. For early runs, generated_at has no offset; we interpret it as UTC (consistent with later offset-aware metadata). The first three also lack an observation-as-of clock and member-station lists. Their ID matches cannot establish identical aggregation. Treat those legacy rows as sensitivity evidence, not strict clock parity. Inputs end at least two hours before the earlier available cutoff; historical arrival times are unknown. The correction uses errors of the unadjusted model from target days D−8 through D−2, with three zero-error pseudo-observations. The old Nov 15 experiment cold-started mid-month; the continuous replay carries early errors forward, explaining the different later score without changing coefficients. The pooled paired three-date-block interval for Hawanama MAE minus adaptive MAE is −5.30 to +8.33. No superiority claim.

Reproduce with `python october_archive.py`, then `python paqi_head_to_head.py --oct31` and `python check_oct31.py` in the research environment. The older results were not overwritten. [New paired rows](docs/research/oct31/paqi-daily-pairs.csv.gz) · [per-city/date/forecast-basis scores](docs/research/oct31/paqi-daily-scores.csv).

### Real-time: a separate ledger

Only one daytime issue per enrolled station and target. Inputs are archived as received; feature hours end at least two hours before our run. The station correction starts empty, then uses only prior settled live outcomes. At night, lock the exact-ID Hawanama forecast before target midnight and include it only if our own receipt predates PAQI issuance. After target end, settle once at ≥18 measured hourly intervals. The opportunity sets are asymmetric: we may issue hours **earlier**, not later, than PAQI. Record both timestamps. No late issuance or retrospective provider fills. Temperature remains default; this trial does not use the later 23:15 temperature prediction as a same-clock baseline. [Live benchmark](http://127.0.0.1:8796/benchmark.html#prospective).

### External research: comparison, not a leaderboard

| Study | Reported target and result | What to take from it |
|---|---|---|
| [STL ensemble, 2025, Tables 5–6](https://www.mdpi.com/2073-8994/17/11/1827) | Next-day city PM2.5; Karachi MAE 6.005, Lahore 10.120 µg/m³. Our matched station-day MAEs in those cities: 16.72 and 44.96. | Same pollutant and horizon, different dates, units of observation and evaluation. A useful seasonal baseline to reproduce on our training folds; no direct win/loss. |
| [Lahore mobile-monitor LSTM](https://www.sciencedirect.com/science/article/abs/pii/S1352231026003407) | One-day PM2.5, reported RMSE 38 µg/m³ and correlation 0.89. | Mobile sampling differs from fixed monitors. Compare RMSE with RMSE; correlation is not R². |
| [XAI-AirNet, ten Pakistani cities](https://www.thesesjournal.com/index.php/1/article/download/2966/2197) | 24-hour **AQI index** derived from PM2.5 and PM10; random forest MAE 29.00 AQI points, LightGBM 28.38. Category logistic regression macro-F1 0.506. | A reference for warning-category evaluation, not a numerical comparator for µg/m³. To reproduce it we would need the same index definition, pollutants and horizon. |
