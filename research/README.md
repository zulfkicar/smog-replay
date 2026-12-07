# Pakistan Smog Replay

> **Archived.** These are the project's earlier station studies, kept as a record. When this was written they sat at the repository root, with their pages in `public/`. Those pages are now in [legacy-site/](legacy-site/) and are no longer served, and the scripts still assume the old layout. To run them, check out the first commit (`613d8ad`). The current site and its pipeline are described in the [main README](../README.md).

**Local repository:** source, documentation, the small [standalone demo](demo/README.md) and the historical alert explorer are versioned. Raw provider downloads, model binaries, forecast ledgers, full map/station bundles, research pair exports and generated ZIPs stay on disk outside Git. A fresh checkout does not include those full-data views or live reports.

[Explore the historical alert archive](http://127.0.0.1:8796/benchmark.html#alert-replay) · [Forecast series and provenance](../public/full/alert-library/index.json) · [Featured Lahore example](../public/full/alert-replay.json)

Choose a city and how far ahead to look. Move the warning cutoff from 0–100% (default 50%), then click **Events caught**, **Events missed** or **False alarms** to replay those dates. Only the decision changes: the saved probability stays fixed and the event is always a 24-hour mean strictly above 75 µg/m³. Of 5,242 saved probabilities, 3,943 have fully observed outcomes and are shown by default. The other 1,299 can be included under “About these warnings”. Earlier reliability counts remain separate by city, horizon and feed. Regenerate with `python build_alert_library.py` in the research environment.

At **08:00 PKT on 17 February 2025**, a held-out historical forecast assigned **94.2%** probability to the Lahore monitor’s next target 24-hour mean exceeding **75 µg/m³**. The preceding day averaged **136.8**; the subsequent target window averaged **173.8 µg/m³**, with all 24 hourly readings observed. Of 261 earlier Lahore forecasts in the same 90–100% band, 257 exceeded the threshold (**98.5%**, versus **97.6%** mean predicted probability). This is a retrospective probability study, separate from the prospective concentration forecasts. It is not evidence that residents received or acted on a warning.

**AISS — from probabilities to warnings people can interpret.** The replay lets a reader see what “94%” refers to, then reveal the outcome and see four occasions when similarly high probabilities did not lead to an exceedance. The next question is a service-design one: can people distinguish confidence from pollution severity, and how do they weigh missed events against false alarms? The archive can motivate that study; it cannot replace testing with residents.

**DEAI — from archived readings to a reproducible prediction.** A monitor value, an older weather record and a later outcome each have a timestamp, but only the first two belong on the input side. The [replay builder](build_alert_replay.py) joins one saved probability to its input window, checks it against the raw hourly monitor and weather files, and computes the historical comparison using only windows already completed. It illustrates why event time, source availability and lineage matter to ML, and where a real-time system would need delivery receipts rather than assumed reporting delays.

**Does forecast weather help predict tomorrow’s PM2.5 at a Pakistani monitor better than simply carrying yesterday forward?** Smog Replay builds next-day station forecasts, tests transfer to other monitors and cities, and lets a reader inspect the readings behind each score. The interactive station explorer and models are this project’s work. The separately labelled hourly spatial maps come from PAQI/Hawanama.

**616 held-out station-days · 22 monitors · 4 cities · 94 dates.** On identical rows, the frozen temperature model reduced mean absolute error from **19.22 to 18.34 µg/m³** (4.6%) versus persistence. Wind reached **18.20** pooled but helped in Karachi and hurt in Rawalpindi. A robust linear challenger reached **18.05**; its advantage over temperature was not conclusive. These are retrospective scores, **not** results from the ongoing as-issued benchmark.

[Download the offline explorer](station-holdouts-v1.zip) · [Inspect paired predictions](docs/research/challenger-pairs.csv) · [Reproduce city-level scores](verify_holdouts.py) · [Experiment and publication plan](RESEARCH_RESULTS.md)

![Winter 2025–26 measured versus forecast PM2.5 in Karachi and Rawalpindi, shown on the same concentration scale](docs/research/forecast-curves.png)

Each point is the mean across that date’s **matched** stations; the reporting mix can change. The curves show timing, including missed peaks. The metrics below use **station-day errors before averaging**, not errors of these city curves.

## Our models alongside published results

### Can we anticipate a sharp rise or fall?

![Day-to-day changes in Karachi and Rawalpindi: measured changes, frozen temperature, the evening challenger and the zero-change persistence baseline](legacy-site/change-panel.png)

For each station, subtract **yesterday’s measurement** from both today’s measurement and today’s forecast. The plot averages these paired changes by city; it does not shift the forecast curve. The new challenger uses yesterday’s final six hours to distinguish days that ended above or below their daily mean.

| Model | All 616 days: MAE | 81 sharp rises: MAE | 84 sharp falls: MAE | Rise hits / alerts | Fall hits / alerts |
|---|---:|---:|---:|---:|---:|
| Persistence | 19.22 | 42.03 | 43.72 | 0 / 0 | 0 / 0 |
| Frozen temperature | 18.34 | 41.91 | 39.44 | 0 / 0 | 0 / 3 |
| Evening challenger | **17.00** | **37.75** | **28.85** | 5 / 14 | 27 / 43 |

MAE in µg/m³; a sharp change is at least 25 µg/m³ in either direction. The challenger **missed 76 of 81 rises**. It beat temperature in Karachi and Rawalpindi, but did not beat persistence in Multan or Faisalabad. This is exploratory: the model was designed after inspecting the lag on these holdouts. It is not a replacement for the prospective default.

**Reproduce:** run `python change_study.py` with the local hourly archives. Ridge regression (α=10) predicts tomorrow’s change from yesterday’s mean, its change from the previous day, and its final-six-hour mean minus its daily mean. Training: 1,282 prior winter station-days, ending February 2025. Require 18 hourly readings per day and at least three in the evening window; use frozen temperature when inputs are missing (2/616). This historical end-of-day experiment assumes the prior day’s readings are available; a 23:15 operational forecast must instead use readings received by its issue time. [Paired predictions](docs/research/change-pairs.csv) · [Scores by city](docs/research/change-scores.csv) · [Local benchmark panel](http://127.0.0.1:8796/benchmark.html#daily-change).

### Frozen evening trial

The [prospective winter benchmark](http://127.0.0.1:8796/benchmark.html#prospective) now has a separate evening arm. Its [frozen coefficients and training hashes](docs/research/evening-2315-v1.json) use 1,275 historical training station-days, excluding the unfinished 23:00–00:00 interval from issue-day inputs. Historical receipt times are unavailable for training; live issuance requires both archived input receipts and predictions **by 23:15 PKT**. Capture starts at 23:05. Temperature remains the default; its paired forecast and persistence are calculated from the very same snapshot. Insufficient evening coverage means no triplet. After both daily means qualify, rise/fall hits, misses and false alarms are counted separately. Historical results above are not live scores.

### Published results

**New offline challenger:** a model of changes from carry-forward, corrected with archived forecast wind and temperature, reached **30.91 MAE versus 33.63 for carry** on 5,790 matched station-days. On the stricter issue-time subset it reached **29.29 versus 31.12**. [Model, matched results, event misses and uncertainty](CARRY_CHALLENGER.md). Not included in the live scores.

[October-cutoff replay, exposure audit and real-time head-to-head](OCTOBER_CUTOFF.md): on 5,790 matched station-days, the adaptive model scored 34.10 MAE versus Hawanama’s 35.88 and carry-forward’s 33.63. November alone favoured Hawanama. The earlier 20-date cold-start result below is retained for comparison.

**Direct comparison with Hawanama’s published next-day station forecasts.** On 3,729 identical station-days (288 stations, 82 reported cities, 15 Nov–4 Dec 2026), PAQI v23-median scored **31.29 MAE**, trailing-24-hour persistence **31.12**, our independent ridge model **31.86**, and our station-adaptive version **30.44 µg/m³**. The adaptive model won on only **7 of 20 dates**: its 0.85 pooled advantage is exploratory (paired three-date block 95% interval −6.10 to +8.14). A PAQI-dependent station correction scored **29.44**, not an independent win.

The independent model uses recent station levels, time of day and the last six hours’ departure from the 24-hour mean. Training used 5,073 historical examples across four cities. The adaptive correction adds the station’s mean recent forecast error, shrunk toward zero with three zero-error pseudo-observations. It uses only target days that ended before issue (seven-day window, at least two target dates behind). The correction rule was developed after inspecting the initial pooled result. Exact singleton IDs only; 3,728 of the matched forecasts used PAQI’s own-station model. Our latest input hour ends at least two hours before PAQI’s archived observation/issue cutoff; historical provider arrival and revision times are unknown. This is a replay, not as-issued evidence for our model. No change to the live default.

Source: [Pakistan Air Quality Initiative, daily station archive](https://hawanama.org/api/v1/open/forecast/daily/dates), CC BY 4.0. [Acquisition](fetch_paqi_daily.py) · [Fit and score](paqi_head_to_head.py) · [Paired rows](docs/research/paqi-daily-pairs.csv.gz) · [Scores by date, city and forecast basis](docs/research/paqi-daily-scores.csv).

MAE and RMSE below use the **same physical unit, µg/m³**. Smaller errors are better; R² is unitless and higher is better. The first four rows use exactly the same outcomes; the last two are the authors’ reported values on other datasets.

| Model / evidence | Test population | MAE | RMSE | R² |
|---|---|---:|---:|---:|
| Persistence (yesterday) | Pakistan · 616 station-days | 19.22 | 26.24 | 0.831 |
| Smog Replay · temperature (frozen default) | Same 616 | 18.34 | 25.84 | 0.837 |
| Smog Replay · temperature + wind (frozen) | Same 616 | 18.20 | **24.63** | **0.851** |
| Smog Replay · Huber residual (research ablation, 360 training rows) | Same 616 | **18.05** | 25.38 | 0.842 |
| [Weighted RF/XGBoost/CatBoost ensemble, *Atmosphere* (2026)](https://www.mdpi.com/2073-4433/17/4/411) | Lahore · single station · independent 2024 validation; satellite + ERA5 reanalysis | 17.29 | 23.37 | 0.77 |
| [Weighted LSTM extension, *Scientific Reports* (2020)](https://doi.org/10.1038/s41598-020-77757-w) | Beijing–Tianjin–Hebei · next-day station PM2.5 · spatial and meteorological inputs | 26.10 | 40.67 | — |

**Reading the comparison:** the frozen temperature model’s MAE is **1.05 higher** than the Lahore ensemble’s and **7.76 lower** than the Chinese study’s. That describes the magnitude of the errors; it does not establish the relative quality of the algorithms. Test pollution levels, averaging, measurement networks, seasons and weather availability differ. The Chinese study’s reported accuracy index *p* is not R². Of our 616 pairs, 513 come from Karachi and Rawalpindi.

## How it works

```mermaid
flowchart LR
    A["Hourly station PM2.5"] --> B["PKT day means: ≥18 valid hours"]
    B --> C["Previous-day level, change and 7-day history"]
    W["Archived 48h-lead GFS temperature / wind"] --> X["Features available at issue"]
    C --> X
    X --> M["Frozen residual gradient booster"]
    C --> P["Persistence"]
    P --> F["Forecast = max(0, yesterday + 0.6 × predicted change)"]
    M --> F
    F --> L["Immutable station-day issue"]
    G["CAMS + historical climatology"] --> L
    B --> T["Later observed target"]
    L --> E["Matched scoring + read-only export"]
    T --> E
    E --> UI["Station map · Ask · charts · CSV"]
```

The default is a small absolute-loss histogram gradient booster, **not a neural network**. It predicts the correction to yesterday, using historical PM2.5 summaries, a seasonal term and target-day forecast temperature. The wind variant adds forecast mean and peak wind speed. We keep offline test predictions separate from records actually saved before midnight PKT. [Frozen model implementation](freeze_wind.py) · [Prospective evidence checks](station_receipts.py).

![Empirical cumulative distribution of absolute errors across all 616 matched station-days](docs/research/error-curves.png)

**Try the project:** the [standalone station explorer](station-holdouts-v1.zip) needs only Python 3 and a browser; its included verifier rebuilds the six city–winter rows. The local [station map](http://127.0.0.1:8796/stations.html) defaults to prospective records; [historical mode](http://127.0.0.1:8796/stations.html?record=holdout) contains scored holdouts. No externally hosted deployment is implied.

## Try the standalone demo first

Open [the four-day Lahore demo](demo/README.md). From a clean checkout, run `python demo/demo.py` to explore it, or `python demo/demo.py --scores` to reproduce its results table. This path needs only Python 3 and the files in `demo/`.

## Run the local atlas

With Python 3 and the populated `public/` bundle, run `python serve.py` from this directory. Open [the tracker](http://127.0.0.1:8796/geography.html) and choose **Lahore → +24h → View matched hours**. Select an hour to replay it. No API key, training run or external map requests are needed to explore the bundled snapshot.

- **Tracker:** geographic forecasts, later daily estimates and actual hourly measurements are separate layers. Open **Ask** to query the selected frame offline.
- **Districts and stations:** compare reporting coverage, inspect individual instruments, and explore their longer history without filling gaps.
- **Benchmark:** compare archived grid forecasts by lead, examine held-out station experiments, or open the prospective ledger. These are three different evaluations, not interchangeable scores.

## Does the daily station model beat persistence?

Target: next calendar day’s mean station PM2.5 in µg/m³ (lower MAE is better). Frozen gradient-boosted models correct the persistence forecast using recent PM2.5, season and archived temperature; the challenger also gets forecast wind. Each row compares all three forecasts on **identical station-days** in December 2025–February 2026. These are retrospective tests, not prospective wins.

<!-- scores:start -->
| City | Matched station-days | Yesterday | Temperature | Temperature + wind | Temperature gain vs yesterday |
|---|---:|---:|---:|---:|---:|
| Karachi | 272 | 17.29 | 16.38 | 15.60 | +5.2% |
| Rawalpindi | 241 | 19.24 | 17.77 | 18.51 | +7.7% |
| Multan | 61 | 19.43 | 17.73 | 18.79 | +8.8% |
| Faisalabad | 4 | 18.67 | 15.34 | 9.39 | +17.9% |
<!-- scores:end -->

Temperature is the default. Wind helped in Karachi but did not improve on temperature in the better-covered Rawalpindi test. Rawalpindi covers 90 dates but three nearby monitors; Multan’s 61 dates come from one site. Faisalabad’s four pairs are **one date**, not four independent trials. Do not pool these rows into a national performance claim. See [winter study](WINTER_STUDY.md), [coverage gate](COVERAGE_GATE.md) and the local benchmark for paired week-block intervals. Regenerate this table with `python build_readme_scores.py`.

**Prospective comparison:** the winter runner now snapshots CAMS Global before issuance and uses a frozen historical city/month climatology. Its five-way table reports MAE, RMSE and gain against persistence on strictly common station-days. No state-of-the-art claim is established.

## Data and reproducibility

See [archive coverage and rebuild procedure](ARCHIVE.md) and [design and verification](DESIGN.md). The station studies and the geographic replay have different coverage. Daily estimates are not independent observations; a smooth map does not increase the forecast grid’s resolution. Provider QC and incomplete monitor coverage limit interpretation.

The viewer is standalone with its data bundle. Research rebuilds are **not yet portable from a clean clone**: some scripts use the sibling `Research/pm25-conformal` project, its Python environment and API configuration. The demo includes a versioned exhibit and provenance manifest. Before publishing the full archive, verify redistribution terms per dataset, and choose a code licence. Never publish credentials, private working directories or the writable prospective ledger as part of the website.

## Working on it

Serve locally, then run `node check_city_trend.cjs`, `node check_pan.cjs` and `node check_chat.cjs` with Playwright installed and `CHROME_PATH` pointing to a local Chrome executable. Forecast changes should include a matched-day evaluation; map changes should preserve missing values and timestamp alignment. To report a discrepancy, include the tracker URL, station, forecast lead and expected reading.
