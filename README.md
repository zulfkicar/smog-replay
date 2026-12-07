# Smog Replay

A research archive of smog (PM2.5) in Pakistan's districts from January 2018 to 7 December 2026, with the data to download and a chat that answers questions about it. It is a fixed snapshot and is not updated.

Coverage is uneven, and the site says so:

- **Lahore, Karachi, Islamabad and Peshawar** have the US embassy and consulate monitors, which run more or less continuously from 2019 to early 2025 (Islamabad to February 2026).
- **PAQI's older monitors**: a sweep of all 631 PAQI monitors through PAQI's API, month by month from 2018, finds few before 2025. With the US monitors, 4 to 13 districts have measurements in any year from 2018 to 2024.
- **The full PAQI network**: 36 districts have a PAQI monitor at some point in 2025 and 62 in 2026, mostly from November 2025. Readings come from PAQI's API, with OpenAQ's public archive (which republishes them, identical hour by hour) filling any hours the API lacks.
- **91 low-cost sensors** (AirGradient and Clarity, via OpenAQ) add 15 to 30 more districts, from late 2024. They give a district a value only when no PAQI or US monitor reported.
- **PAQI's daily estimate maps** exist from 1 January 2025, so from then every district has a value: measured where there are monitors, the model elsewhere. PAQI reports the map's accuracy against its own monitors in 2026 as MAE 19.4 µg/m³, correlation 0.86, and says it reads low in the smog season (2025 uses an earlier model). Before 2025, a district with no monitor is grey.

The networks change over the years, so a difference between years is not by itself a trend.

![Smog Replay: the Districts view](docs/images/app.jpg)

The site has three views. **Districts** shows a map for a chosen day, each district's level and AQI, a bar for every day of the chosen month, buttons to jump to the same date in other years, and, for Lahore, Karachi, Islamabad and Peshawar, the smog-day chance issued that morning with what happened. A city and monitor filter zooms the map to individual monitors, with their daily averages and, from 11 November 2026, their 3-hourly readings. **Ask** answers plain-language questions about any district, day or period, in English or Urdu, with optional AI that runs in the browser (below). **Data** offers everything as CSV. All three are available in English and Urdu (the Urdu text is a first draft awaiting native-speaker review).

Each district has one daily value, used everywhere: the average of its monitors that have a full day (18 of 24 hourly readings, or 6 of 8 three-hourly readings from 11 November 2026). From 1 January 2025, a district with no such monitor uses PAQI's daily estimate map (for 4–7 December 2026, its forecast); before that, it has no value. The 12 panel monitors have no published coordinates, so each is placed in the district of its city or neighbourhood (for example Karachi South). Where there is neither a monitor nor a model value, a district uses the average of the low-cost sensors in it, shown uncorrected and labelled as such. About half of AirGradient's sensors in Pakistan are the very devices PAQI publishes (same name and spot); those are skipped, so no device counts twice. On those shared devices, 1,778 sensor-days from 32 sensors, the raw readings track PAQI's closely (correlation 0.98; PAQI's value is about 0.98 times the raw one; same AQI level on 83% of days), so no correction is applied. There were too few separate sensors next to PAQI monitors to test sensors PAQI does not publish.

## The chat and its optional AI

Every answer in **Ask** is computed in the browser from the archive files: code finds the places (districts, provinces, Karachi neighbourhoods, Urdu city names) and the day or period (a date, a range, a month, a year, a winter, "last week") and works out the figures. Without AI, simple rules decide what kind of question it is: one day, a period, a ranking, a comparison, monitors, the smog-day chance, the forecast check, or a question about what something means.

**Context in the answers.** Each answer starts with how the question was read ("Understood as: Multan · 1 Dec 2025 to 31 Dec 2025 · a summary of the period"), so a wrong reading is easy to spot. A period answer adds a bar for every day (or month, for periods over about 13 months), coloured by level with the 75 µg/m³ smog-day line, and where the district stood among all districts with data over the same days. Year-on-year comparisons are left out on purpose: the monitor networks change between years. Follow-ups keep what they do not name: after "Compare Lahore and Karachi in December 2025", "and in 2024?" compares the same places in 2024 and "and Multan?" summarises Multan for the same month; after a ranking, "and the cleanest?" reverses it. **New chat** clears this.

**Notes on what things mean.** Questions such as "What does PM2.5 mean?", "How accurate are the estimate maps?" or "Where does the data come from?" are answered with one of 17 short notes in `public/knowledge.json` (in English and Urdu), written from this README, the build code (its quality checks) and the site's level definitions, plus the standard definition of PM2.5. A small lexical search (`public/easy-knowledge.js`, BM25 over titles, text and keywords) finds the likely notes; the note is shown exactly as written, with related notes as buttons. A note answers only when the question asks what something means or how it works ("What is a smog day?", not "What is the chance of a smog day?"), names no place or date, and matches a note closely; anything else gets a reading or a refusal. The archive records levels, not causes, so "why" questions get the note that says so, after the reading for the day if one is named. Health and causal claims beyond the level advice the site already gives are deliberately not included.

Visitors can turn on AI answers. This downloads a small language model, Qwen3-1.7B (Apache-2.0, about 1 GB, MLC build from Hugging Face), once, and runs it on the visitor's own GPU through WebLLM (`@mlc-ai/web-llm` 0.2.89, loaded from the esm.run CDN) in a Web Worker. No question leaves the device, and the site has no server or inference cost. The model has three narrow jobs (`public/easy-ai.js`), and it never supplies a number or a fact:

1. It reads the question and picks the kind of query. Its output is restricted to a fixed list of types, so it cannot invent places or dates; those come from the code. This handles phrasings the rules miss. When it calls a question off-topic but the question asks what something means and a note matches closely, the note is used. Short follow-ups ("and in 2024?") are read by the rules, which carry over the last question; in testing the model tended to start them afresh.
2. When the search finds no clear winner among the notes, it picks which note answers the question (or none), from a fixed list of their ids.
3. In English, it writes one or two sentences from the figures the code computed. The computed answer appears first; the sentence is added above it when ready. A sentence is thrown away if it has a number that is in neither those figures nor the question, Chinese characters (a known slip of this model) or a claim about every day of a period; the computed answer then stands alone.

In Urdu the model only reads the question and picks notes; the answer uses the site's Urdu sentences. Questions are answered one at a time (the send button is disabled meanwhile). AI needs a browser with WebGPU, such as recent Chrome or Edge; without it the page says so and the rules answer. Some phones have WebGPU and will be offered the 1 GB download, which may be slow or fail there; if loading fails, the page says so and the rules answer. If the model cannot start, or the graphics card is reset or runs out of memory while it is loaded, the page says so and offers a reload (a retry in the same page did not recover); the model is released when the page is closed or reloaded. The model is downloaded only after the visitor turns it on, and it loads automatically on a later visit only if it is already saved on the device. On the laptop used for testing, the first answer after loading took about 20 seconds and later ones about 5 seconds, plus a few seconds for the English summary.

## Research abstract

Pakistan's National Clean Air Policy sets a 24-hour PM2.5 target of 75 µg/m³. The research behind the smog-day chance asks how well an exceedance of that target can be forecast as a probability, 24 and 72 hours ahead, issued at 08:00 Pakistan time for Lahore, Karachi, Islamabad and Peshawar. It uses one reference monitor per city. A past-only replay, with monthly test blocks from January 2021 until the monitors' records end in March 2025 (Islamabad is extended to December 2025), compares thirteen probability models on identical forecasts: climatological, SARIMAX, gradient-boosting and recurrent-network approaches. A hybrid ensemble, which averages three probability estimates with a gated recurrent network, had the lowest 24-hour Brier loss (0.0889, against 0.1008 for SARIMAX and 0.1010 for an LSTM). At 72 hours a seasonal model led (0.1040). The ensembles beat a 90-day event rate at both horizons. A two-stage rule, in which other cities propose a recalibration and earlier local outcomes can veto it, did not show a measurable gain: its intervals included zero. This is a retrospective evaluation, not a guarantee for live use.

The paper and its full reproduction steps live in a separate research repository, `pm25-conformal` (`paper/policy_alerts.tex`, `run_all.py`). It is not included here.

## Diagrams

![Calibration by probability band and alert-cost sensitivity](docs/images/research-calibration-cost.png)

*Left: a calibration check for the ensemble's probabilities. If a stated chance were exactly right, its point would sit on the dashed diagonal. Low and very high chances are close to it, and mid-range chances ran somewhat high: days given about 80% turned out to be smog days only about 50-65% of the time. The labels give smog days out of forecasts in each band. Right: below zero means the ensemble's warnings cost less than a baseline's, across different weightings of false alarms against missed smog days. This panel is descriptive only.*

![Brier-loss differences for the ensemble against baselines, and for the updating rules against their base](docs/images/research-baselines-updates.png)

*Left is better. (a) The three-component ensemble clearly beats the 90-day event rate at both horizons. At 24 hours it is close to the calendar and seasonal baselines, and at 72 hours those seasonal baselines are slightly ahead. The bottom rows compare the hybrid (GRU-augmented) ensemble with the seasonal model. (b) Every interval for the past-only updates includes zero, so the extra recalibration did not show a gain.*

![Winter 2025-26 next-day PM2.5 forecasts against measurements in Karachi and Rawalpindi](docs/images/site-forecast-curves.png)

*From this project's station study: a next-day concentration forecast (green dashed) against measured values (black) on held-out winter days. Watch the timing: like the "same as yesterday" baseline (dotted), it tends to catch sharp peaks and drops a day late.*

## Experimental smog-day chance

The paper's reference monitors no longer report: the US diplomatic-post records for Lahore, Karachi, Islamabad and Peshawar (StateAir/AirNow via OpenAQ) end in March 2025, and the Islamabad AirNow record ends on 16 February 2026. On the site, the chances for 2021 to 2025 are the paper's own held-out replay (the ensemble described above), checked against the US monitor. The chances for October to December 2026 come from a separate model that uses the paper's code but is retrained on corrected low-cost AirGradient sensors (via OpenAQ). It was tuned on issues from October to December 2026, so the chances shown for the archive days are in-sample and labelled experimental. For Islamabad, a check against the embassy monitor's last winter (October 2025 to February 2026) failed its preregistered calibration rule. Details are in the research repository's `live/README.md` and `live/TUNING_LOG.md`. The daily runs were stopped on 6 December 2026, when the site became a fixed archive.

## Repository layout

```
README.md            this file
serve.py             serves the site in public/ on http://127.0.0.1:8796
public/              the Smog Replay site: index.html, easy-*.js, easy.css, knowledge.json (the chat's notes)
  full/              the archive the site reads (archive*.json, districts-lite.json, series/, observations/)
  downloads/         the CSV and ZIP files offered on the Data page
  places.json        district boundaries (an input to the build)
pipeline/            downloads and the build that turns them into public/full and public/downloads
docs/                images and screenshots used here, and the wireframes
research/            the earlier station studies, protocols and pages, kept as a record (see research/README.md)
winter-cache/        local downloads, about 500 MB (not in Git)
```

## Run locally

```powershell
python serve.py                                # the site, at http://127.0.0.1:8796
python pipeline/fetch_paqi_api.py estimation   # PAQI's daily estimate maps, from 1 Jan 2025 (about 700 requests)
python pipeline/fetch_paqi_api.py history      # every PAQI monitor's hourly readings, 2018 on (about 2,800 requests, ~1 hour)
python pipeline/fetch_openaq_archive.py        # the OpenAQ archive (about 110,000 small files)
python pipeline/build_archive.py               # rebuilds public/full/archive*.json and public/downloads/
```

The site needs only `serve.py` and `public/`, both in Git, so a fresh checkout works as it is. Rebuilding needs the downloads in `winter-cache/` and the model maps in `public/full/` (estimates, grids, catalog), which stay out of Git because of their size.

`fetch_paqi_api.py` calls PAQI's API one or two requests at a time, well under its stated limit of about 120 a minute, and caches every answer in `winter-cache/`, so a re-run fetches only what is missing. `fetch_openaq_archive.py` downloads the OpenAQ archive files (AWS open data, no key needed) for Pakistan's PAQI, AirGradient and Clarity locations into `winter-cache/openaq-s3/`; it can be stopped and resumed. `build_archive.py` reads only local files: the hourly PAQI history and the OpenAQ files in `winter-cache/`, the 3-hourly readings, model surfaces and monitor list in `public/full/`, the district boundaries in `public/places.json`, the US monitor record in `public/full/long-record.json`, the paper's past chances in `public/full/alert-library/`, and the 2026 chances in the research repository at `..\..\..\Research\pm25-conformal\live` (optional; the build works without them). It writes an index (`archive.json`) and one file per year (`archive-YYYY.json`), so the browser loads only the years it shows.

## Data sources

- **PAQI / Hawanama** (Pakistan Air Quality Initiative, hawanama.org): monitor readings, daily estimate maps from 1 January 2025, and gridded forecasts, from its API; licensed CC BY 4.0.
- **US Department of State AirNow and StateAir** (via OpenAQ): the embassy and consulate monitors, US public domain.
- **OpenAQ archive** (openaq-data-archive on AWS): PAQI readings from November 2025 (CC BY 4.0, credit PAQI), and low-cost sensors from AirGradient (CC BY 4.0) and Clarity (CC0). AirGradient sensors are also the inputs and outcomes for the 2026 smog-day chance.
- **NASA POWER**: meteorology (earlier studies).

Quality control: the US monitors report 985 µg/m³, their upper limit, when stuck. Hours at that value are dropped and the day recomputed from its other hours, kept only with at least 18. This uses the hourly records in the research repository at `..\..\..\Research\pm25-conformal\data\raw`; without them, only a day whose mean is at the limit is dropped, and a partly stuck day such as 3 October 2023 stays in. It removed a run of stuck days at the Peshawar consulate from 30 September to 2 October 2023.

Not included: the Copernicus CAMS global model, tried as a filler for districts with no sensor, put Lahore's winter days at about half the measured level and matched the AQI level on only 35% of days.

## More

The earlier station studies, benchmarks, protocols and design notes are kept, unchanged, in [research/](research/README.md). They are a record: their scripts and pages still assume the old layout, which is in the first commit (`613d8ad`).
