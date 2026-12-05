# Forecasting the next Pakistan calendar day
Local research snapshot, 5 December 2026. This experiment is separate from both the hourly PAQI grid evaluation and the original station replay.

## Sources and sampling
OpenAQ v3: country PK, parameter 2; 584 locations returned; five spanning four years, already tracked. Dates of first/last measurement are not counts of usable days. PAQI: screen the retained Pakistan directory on 15–16 Dec 2021, then backfill twelve candidate IDs from Jan 2018 through Nov 2026 using /api/v1/reports/stations/history, max 25 IDs and 31 days per request. This is a targeted sample, not an exhaustive Pakistan census. Use raw/OK nonnegative PM2.5; provider hours are hour-ending, with midnight belonging to the previous day. Require 18 distinct hours per PKT day. Keep each provider ID separate; possible hardware changes and retrospective QC remain unknown. Cache raw JSON by request. Twelve series in public/full/network-history.json. DHA Phase 5, Quaidabad, Kachnar Park and Lahore American School have first/last qualifying days at least four years apart. Only DHA has at least 1,460 qualifying days.

Weather: https://open-meteo.com/en/docs/previous-runs-api , GFS seamless 2 m temperature previous_day2 (48-hour lead), four city points, November–February 2021/22 through 2025/26. Use mean, minimum, maximum and change of mean for complete 24-hour PKT days; never replace missing archived forecasts with reanalysis. Source is a fixed-lead reconstruction, not exact archived publication timestamps. The latest initialization contributing to a target day's temperature precedes local midnight by at least 25 hours. Nearby stations share a city weather series; this is not microclimate modelling.

## Design and limitations
Fixed residual histogram gradient booster, absolute loss and 0.6 shrinkage toward yesterday. Inputs include only previous station days, rolling level/variability, season and forecast temperature. Test December–February; within each winter freeze training strictly before December. Historical station input delivery latency not verified. Joint spatial/temporal folds exclude the target city from fitting but use its recent measurements at inference; not an experiment at stations with no history. Other-network evaluation uses five named Lahore stations excluded from training. The experiment was designed after earlier exploratory results; not a prospective trial. Keep the matched ledger, including bad folds. Seven-day block bootstrap preserves same-day cross-station dependence and resamples within winters; descriptive intervals only, not national generalization bounds. No deep learning or SOTA claim.

Rebuild from this directory with winter_inputs.py weather, winter_inputs.py stations (existing OpenAQ key), screen_history.py, build_winter_stations.py, winter_eval.py. Dependencies: project pm25-conformal environment, curl. export_osm.py regenerates the vector map; check_winter.cjs and check_research.cjs verify local UI. public/full/winter-skill.json stores per-city/winter scores; winter-cache/held-out-predictions.csv stores matched rows.

| Comparison | Matched days | Model / persistence MAE | Paired improvement, approximate 95% block interval |
|---|---:|---|---|
| Future winter | 432 | 33.05 / 33.82 | -0.15 to 1.54 |
| Future winter, training excludes city | 432 | 33.68 / 33.82 | -0.68 to 0.90 |
| Other Lahore instruments, future winter | 360 | 33.08 / 35.21 | 0.60 to 3.82 |

Next: verify vintage wind, boundary-layer height and precipitation coverage; pre-register a later untouched winter and an external city. Do not select a replacement model on the reported test rows.
