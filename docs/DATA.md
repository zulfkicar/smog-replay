# The data and how it is built

Where each value comes from, how a district gets one value per day, the quality checks, and how to rebuild the archive.

[← Back to the README](../README.md)

**Coverage is uneven, and the site says so.**

- **Lahore, Karachi, Islamabad and Peshawar** have the US embassy and consulate monitors, which run more or less continuously from 2019 to early 2025 (Islamabad to February 2026).
- **PAQI's older monitors**: a sweep of all 631 PAQI monitors through PAQI's API, month by month from 2018, finds few before 2025. With the US monitors, 4 to 13 districts have measurements in any year from 2018 to 2024.
- **The full PAQI network**: 36 districts have a PAQI monitor at some point in 2025 and 62 in 2026, mostly from November 2025. Readings come from PAQI's API, with OpenAQ's public archive (which republishes them, identical hour by hour) filling any hours the API lacks.
- **91 low-cost sensors** (AirGradient and Clarity, via OpenAQ) add 15 to 30 more districts, from late 2024. They give a district a value only when no PAQI or US monitor reported.
- **PAQI's daily estimate maps** exist from 1 January 2025, so from then every district has a value: measured where there are monitors, the model elsewhere. PAQI reports the map's accuracy against its own monitors in 2026 as MAE 19.4 µg/m³, correlation 0.86, and says it reads low in the smog season (2025 uses an earlier model). Before 2025, a district with no monitor is grey.

The networks change over the years, so a difference between years is not by itself a trend.

**One value per district per day**, used everywhere on the site:

1. **Measured**: the average of the district's monitors that have a full day (18 of 24 hourly readings, or 6 of 8 three-hourly readings from 11 November 2026). The 12 panel monitors have no published coordinates, so each is placed in the district of its city or neighbourhood (for example Karachi South).
2. **Estimate**: from 1 January 2025, a district with no such monitor uses PAQI's daily estimate map (for 4–7 December 2026, its forecast map).
3. **Low-cost**: where there is neither, the average of the low-cost sensors in it, shown uncorrected and labelled as such. About half of AirGradient's sensors in Pakistan are the very devices PAQI publishes (same name and spot); those are skipped, so no device counts twice. On those shared devices, 1,778 sensor-days from 32 sensors, the raw readings track PAQI's closely (correlation 0.98; PAQI's value is about 0.98 times the raw one; same AQI level on 83% of days), so no correction is applied. There were too few separate sensors next to PAQI monitors to test sensors PAQI does not publish.
4. Otherwise the district has no value that day.

Levels and AQI follow the US EPA scale for 24-hour PM2.5 (2024 version). A **smog day** is a daily mean above 75 µg/m³, the 24-hour target in Pakistan's National Clean Air Policy. The WHO's 2021 daily guideline is 15 µg/m³.

**Quality control.**

- PAQI readings are used only in its `raw` and `ok` QC states.
- The US monitors report 985 µg/m³, their upper limit, when stuck. Hours at that value are dropped and the day is recomputed from its other hours, kept only with at least 18. This removed a run of stuck days at the Peshawar consulate from 30 September to 2 October 2023.
- The recomputation needs the hourly US records, which live in the separate research repository (not public). Without them, only a day whose mean is at the limit is dropped, and a partly stuck day such as 3 October 2023 stays in. The archive in this repository was built with them.


## Rebuilding the archive

Rebuilding needs Python 3.10 or later, the `requests` package (for the OpenAQ download) and `curl` on the path (for PAQI's API). Scoring the models (`model_scores.py`) needs only Python; drawing the figures (`figures.py`) needs `matplotlib` and `numpy`; this project's forecast (`own_forecast.py`) needs `lightgbm` and `numpy`.

```powershell
python pipeline/fetch_paqi_api.py estimation   # PAQI's daily estimate maps, from 1 Jan 2025 (about 700 requests)
python pipeline/fetch_paqi_api.py history      # every PAQI monitor's hourly readings, 2018 on (about 2,800 requests, ~1 hour)
python pipeline/fetch_openaq_archive.py        # the OpenAQ archive (about 110,000 small files, no key needed)
python pipeline/build_archive.py               # rebuilds public/full/archive*.json and public/downloads/
python pipeline/model_scores.py                # recomputes docs/model-scores.json
python pipeline/own_forecast.py                # retrains and rescores this project's next-day forecast (needs lightgbm)
python pipeline/figures.py                     # redraws Figures 1-3
```

**Fetching.**

- `fetch_paqi_api.py` calls PAQI's API one or two requests at a time, well under its stated limit of about 120 a minute. It caches every answer in `winter-cache/`, so a re-run fetches only what is missing.
- `fetch_openaq_archive.py` downloads the OpenAQ archive files for Pakistan's PAQI, AirGradient and Clarity locations into `winter-cache/openaq-s3/`. It can be stopped and resumed.

**Building.** `build_archive.py` reads only local files:

- the downloads in `winter-cache/` (about 500 MB, not in Git);
- the 3-hourly readings, model maps and monitor list in `public/full/` (the model maps stay out of Git because of their size);
- the district boundaries in `public/places.json`;
- the US monitor record in `public/full/long-record.json`;
- the paper's chances in `public/full/alert-library/`.

Two inputs come from the separate research repository `pm25-conformal`, which is not public; the build works without them:

- the 2026 chances;
- the hourly US records used for the stuck-sensor check.

The build writes an index (`archive.json`) and one file per year (`archive-YYYY.json`), so the browser loads only the years it shows.
