# Smog Replay

**A research archive of daily smog (PM2.5) in every district of Pakistan, 1 January 2018 to 7 December 2026: a map of any day, a chat that answers questions about it in English and Urdu, every number as a download, and an honest account of how well each prediction it shows did.**

It is a static site (plain HTML and JavaScript, no server, no build step) and a fixed snapshot: it is not updated.

![Smog Replay: the Districts view](docs/images/app.jpg)

![How the data and models flow: sources, pipeline, archive, site, and the research behind the smog-day chance](docs/images/workflow.svg)

## Contents

- [What you can do with it](#what-you-can-do-with-it)
- [Run it](#run-it)
- [The data](#the-data)
- [How well the models do](#how-well-the-models-do)
- [The chat and its optional AI](#the-chat-and-its-optional-ai)
- [Rebuilding the archive](#rebuilding-the-archive)
- [Repository layout](#repository-layout)
- [Limitations](#limitations)
- [Sources and licences](#sources-and-licences)

## What you can do with it

| View | What it shows |
|---|---|
| **Districts** | A map of any day from 2018 to 2026 with each district's level and AQI, a bar for every day of the month, jumps to the same date in other years, and individual monitors (3-hourly readings from 11 November 2026). For Lahore, Karachi, Islamabad and Peshawar, the smog-day chance issued that morning, and what then happened. |
| **Ask** | Plain-language questions, in English or Urdu: a day ("How bad was Lahore on 4 Dec 2021?"), a period ("How many smog days did Peshawar have in 2023?"), rankings ("Which districts were worst in winter 2025?"), comparisons ("Compare Lahore and Karachi in December 2025"), monitors, the smog-day chance, how PAQI's forecast did, and what things mean ("What is a smog day?"). An optional AI model runs in your own browser. |
| **Data** | Every file as CSV or ZIP: daily district values, daily monitor values, hourly and 3-hourly readings, low-cost sensor readings, the monitor list and the smog-day chances. |

The Urdu text is a first draft awaiting review by a native speaker.

## Run it

```powershell
git clone https://github.com/zulfkicar/smog-replay.git
cd smog-replay
python serve.py        # then open http://127.0.0.1:8796
```

The site needs only `serve.py` and `public/`, both in Git, so a fresh clone works as it is. Any static file server pointed at `public/` will do.

## The data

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

## How well the models do

The site shows four kinds of prediction. None of them is a live forecast: every score below is retrospective, on archived data.

| Prediction | Whose | Scored on | Headline | Simple baseline |
|---|---|---|---|---|
| Smog-day chance, 2021–2025 (24 h ahead) | This project's research | 2,096 held-out days, 4 cities | Brier 0.079; 88% of days called right at a 50% cutoff | Always the commoner answer: 64% right. Constant rate: Brier 0.231 |
| Smog-day chance, Oct–Dec 2026 (24 h ahead) | This project, experimental | 253 days, 4 cities, **in-sample** | Brier 0.069; 92% right | Always the commoner answer: 59% right |
| Daily estimate map (district values) | PAQI | 18,703 district-days with a measurement, 2025–2026 | MAE 19.7 µg/m³, r 0.84, same smog-day call 89% | Measured mean 64 µg/m³ |
| Forecast map at monitors, 3-hourly | PAQI | ~37,000 monitor-readings at 24 h, 11 Nov – 4 Dec 2026 | MAE 56 µg/m³ at 24 h; reads 17 µg/m³ low | The reading when it was issued: MAE 45 µg/m³ |

Every number in this section that is not marked as cited is recomputed from the files the site ships:

```powershell
python pipeline/model_scores.py   # writes docs/model-scores.json; reads only public/full
```

**Terms.**

- **Brier**: the mean squared error of a probability (0 is perfect; always saying 50% scores 0.25).
- **Skill**: 1 − Brier ÷ the Brier of always saying the period's own smog-day rate. Above 0 beats that constant; the constant is in-sample, so this baseline is generous.
- **Right at 50%**: the share of days called correctly when a chance of 50% or more counts as "smog".
- **Commoner answer**: always saying whichever of "smog" or "no smog" happened more often in that period. Any useful forecast should beat it.
- **Hit rate**: the share of smog days that were called.
- **False alarms**: the share of "smog" calls that turned out wrong.

### 1. The smog-day chance (probability of a smog day)

The research behind it asks how well an exceedance of Pakistan's 75 µg/m³ target can be forecast as a probability, 24 and 72 hours ahead, issued at 08:00 Pakistan time for Lahore, Karachi, Islamabad and Peshawar. It uses one US reference monitor per city. A past-only replay, with monthly test blocks from January 2021 until the monitors' records end in March 2025 (Islamabad is extended to December 2025), compares thirteen probability models on identical forecasts.

**The paper's comparison** (cited from the research repository's paper, `paper/policy_alerts.tex`, table "models"). Brier loss, equal-city and equal-month, on the months all four cities share (16 at 24 hours, 14 at 72):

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

![Calibration by probability band and alert-cost sensitivity](docs/images/research-calibration-cost.png)

![Brier-loss differences for the ensemble against baselines, and for the updating rules against their base](docs/images/research-baselines-updates.png)

**As shown on the site, 2021–2025.** The chances on the site are the paper's three-component ensemble (residual ECDF, Gaussian residual and LightGBM classifier, without the GRU) with the two-stage rule (`p_two_stage` in the paper's operational predictions), scored against the US monitor's next-day mean. These scores are pooled over all days that have an outcome, so they are not comparable with the equal-month table above.

| City | Horizon | Days | Smog days | Brier | Skill | Right at 50% | Commoner answer | Hit rate | False alarms |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Lahore | 24 h | 511 | 340 | 0.071 | 0.68 | 89% | 67% | 93% | 9% |
| Karachi | 24 h | 394 | 96 | 0.094 | 0.49 | 86% | 76% | 79% | 32% |
| Islamabad | 24 h | 627 | 110 | 0.052 | 0.64 | 92% | 82% | 72% | 18% |
| Peshawar | 24 h | 564 | 209 | 0.106 | 0.55 | 85% | 63% | 87% | 25% |
| **All four** | 24 h | 2,096 | 755 | 0.079 | 0.66 | 88% | 64% | 87% | 18% |
| **All four** | 72 h | 1,847 | 683 | 0.097 | 0.59 | 86% | 63% | 87% | 21% |

Islamabad runs to December 2025 on the extended embassy record; the other cities end when their monitors did (February–March 2025). The per-city 72-hour rows are in `docs/model-scores.json`.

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
| **All four** | 253 | 105 | 0.069 | 0.72 | 92% | 59% | 93% | 13% |

These are the 24-hour scores. At 72 hours, Karachi (skill −0.03) and Peshawar (−0.02) do no better than the constant rate. In Karachi, smog days are rare: always saying "no" was right more often than the model.

The correction itself, scored only on months after its fit, is cited from the research repository's `live/validation_report.json`:

- daily correlation with the embassy monitor 0.95, MAE 10.6 µg/m³ (23.0 uncorrected);
- same smog-day call on 90% of days (81% uncorrected).

All of these fall short of the gates the paper set for its own monitor feed, such as a daily MAE of 5 or less.

The strictest check, cited from `live/test_report.json`, scored the model against Islamabad's embassy monitor over its last winter (October 2025 to February 2026). It **failed** the preregistered calibration rule at both horizons: chances of 20–50% (24 hours) and 50–80% (72 hours) were each more than 25 points off. Its Brier was 0.126 at 24 hours, against 0.150 for persistence. The daily runs were stopped on 6 December 2026, when the site became a fixed archive.

### 2. PAQI's daily estimate map

From 2025 the map fills districts without a monitor, so it matters how close it is where a district does have one. The comparison takes the map's value for the district on each day that also has a measured value:

| Period | District-days | MAE | Bias | r | Same AQI level | Same smog-day call | Measured mean |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2025, all | 6,250 | 20.9 | −0.2 | 0.84 | 55% | 90% | 71 |
| 2025, smog season (Nov–Feb) | 2,117 | 33.0 | +1.1 | 0.72 | 61% | 85% | 124 |
| 2026, all | 12,453 | 19.1 | −3.7 | 0.84 | 54% | 89% | 61 |
| 2026, smog season (Nov–Feb) | 2,818 | 34.9 | **−18.2** | 0.78 | 54% | 84% | 118 |

The units are µg/m³; bias is map minus measured. The map is PAQI's model, and it probably draws on the same PAQI monitors, so this is a consistency check, not an independent test. PAQI's own figure for 2026 (MAE 19.4, r 0.86) is quoted under [The data](#the-data). As PAQI says, the map reads low in the 2026 smog season. Its AQI level matches the measured one on only about half of days.

### 3. PAQI's forecast map

- **Per district, 4 December 2026**: the site uses the forecast map as a district value only on 4–7 December, and only 4 December has measurements to check it against. That day's value is the mean of the shortest-lead forecast for each 3-hourly time, mostly issued 3 hours ahead. In the 48 districts with a measurement, it read **91 µg/m³ low on average** (MAE 92, measured mean 204), and still called the smog day correctly in 88%.
- **At the monitors, 11 November – 4 December 2026**: PAQI's archived forecast grids (from `hawanama.org/api/v1/open/forecast/grid/{run}/{lead}`, each a map for one valid hour), read at each monitor (`research/build_skill.py`), against the monitor's reading at that hour. These are the pairs behind the chat's "did the forecast get it right?" answers. The baseline is the monitor's own reading when the forecast was issued, which at 24, 48 and 72 hours is the same hour of the day.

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

### 4. This project's station forecasts (earlier studies, cited)

These come from the earlier next-day station studies, kept in [research/](research/README.md). They are not shown as live values on the site.

- **616 held-out station-days, 22 monitors, 4 cities**: a frozen temperature model reduced MAE from 19.22 to 18.34 µg/m³ against persistence. An "evening" challenger reached 17.00 but missed 76 of 81 sharp rises.
- **Against PAQI's published next-day station forecasts** (3,729 identical station-days, 15 November – 4 December 2026): PAQI 31.29, persistence 31.12, this project's ridge model 31.86, its station-adaptive version 30.44. The adaptive model won on only 7 of 20 dates, and the interval of its advantage includes zero.
- **A model of changes from carry-forward, corrected with archived forecast weather**: 30.91 against 33.63 for carry-forward, on 5,790 matched station-days. This is exploratory and not used on the site.

### 5. The chat's AI

- **Type of question**: on 36 test questions (English and Urdu, including questions about what things mean), the in-browser model picked the right type for 34. This was measured across two runs, because the GPU dropped the model once partway and the remaining 14 were rerun. The two misses were "Where does the data come from?" in both languages, called off-topic, which the app overrides. This measures `classify()` only; the questions and the script are in [tests/chat-classify-eval.js](tests/chat-classify-eval.js).
- **Numbers**: the model never supplies them. Its English summaries are discarded if they contain a number that is in neither the computed facts nor the question.

### Not used

The Copernicus CAMS global model was tried as a filler for districts with no sensor. It put Lahore's winter days at about half the measured level and matched the AQI level on only 35% of days.

## The chat and its optional AI

**How answers are made.** Every answer in **Ask** is computed in the browser from the archive files:

- Code finds the places (districts, provinces, Karachi neighbourhoods, Urdu city names) and the day or period (a date, a range, a month, a year, a winter, "last week"), and works out the figures.
- Without AI, simple rules decide what kind of question it is: one day, a period, a ranking, a comparison, monitors, the smog-day chance, the forecast check, or a question about what something means.

**Context in the answers.**

- Each answer starts with how the question was read ("Understood as: Multan · 1 Dec 2025 to 31 Dec 2025 · a summary of the period"), so a wrong reading is easy to spot.
- A period answer adds a bar for every day (or month, for periods over about 13 months), coloured by level with the 75 µg/m³ smog-day line. It also shows where the district stood among all districts with data over the same days.
- Year-on-year comparisons are left out on purpose: the monitor networks change between years.
- Follow-ups keep what they do not name. After "Compare Lahore and Karachi in December 2025", "and in 2024?" compares the same places in 2024 and "and Multan?" summarises Multan for the same month. After a ranking, "and the cleanest?" reverses it. **New chat** clears this.

**Notes on what things mean.**

- Questions such as "What does PM2.5 mean?", "How accurate are the estimate maps?" or "Where does the data come from?" are answered with one of 17 short notes in `public/knowledge.json`, in English and Urdu.
- The notes are written from this README, the build code (its quality checks) and the site's level definitions, plus the standard definition of PM2.5.
- A small lexical search (`public/easy-knowledge.js`, BM25 over titles, text and keywords) finds the likely notes. The note is shown exactly as written, with related notes as buttons.
- A note answers only when the question asks what something means or how it works ("What is a smog day?", not "What is the chance of a smog day?"), names no place or date, and matches a note closely. Anything else gets a reading or a refusal.
- The archive records levels, not causes, so "why" questions get the note that says so, after the day's reading if a day is named.

**The optional AI.** Visitors can turn on AI answers:

- It downloads a small language model, Qwen3-1.7B (Apache-2.0, about 1 GB, MLC build from Hugging Face), once.
- The model runs on the visitor's own GPU through WebLLM (`@mlc-ai/web-llm` 0.2.89, loaded from the esm.run CDN) in a Web Worker.
- No question leaves the device, and the site has no server or inference cost.

The model has three narrow jobs (`public/easy-ai.js`), and it never supplies a number or a fact:

1. **It reads the question and picks the kind of query.** Its output is restricted to a fixed list of types, so it cannot invent places or dates; those come from the code. Short follow-ups are read by the rules, which carry over the last question.
2. **It picks a note** when the search finds no clear winner among the notes, from a fixed list of their ids, or says none fits.
3. **In English, it writes one or two sentences** from the figures the code computed. The computed answer appears first, and the sentence is added above it when ready. A sentence is thrown away if it has:
   - a number in neither those figures nor the question;
   - Chinese characters (a known slip of this model);
   - a claim about every day of a period.

**In practice.**

- In Urdu the model only reads the question and picks notes; the answer uses the site's Urdu sentences.
- Questions are answered one at a time.
- AI needs a browser with WebGPU, such as a recent Chrome or Edge. Without it, or if the model cannot start or the graphics card is reset, the page says so and the rules answer.
- On the laptop used for testing, the first answer after loading took about 20 seconds, and later ones usually about 5 seconds plus a few for the summary. Under GPU load, one took over 40 seconds.

## Rebuilding the archive

Rebuilding needs Python 3.10 or later, the `requests` package (for the OpenAQ download) and `curl` on the path (for PAQI's API). Scoring the models (`model_scores.py`) needs only Python.

```powershell
python pipeline/fetch_paqi_api.py estimation   # PAQI's daily estimate maps, from 1 Jan 2025 (about 700 requests)
python pipeline/fetch_paqi_api.py history      # every PAQI monitor's hourly readings, 2018 on (about 2,800 requests, ~1 hour)
python pipeline/fetch_openaq_archive.py        # the OpenAQ archive (about 110,000 small files, no key needed)
python pipeline/build_archive.py               # rebuilds public/full/archive*.json and public/downloads/
python pipeline/model_scores.py                # recomputes docs/model-scores.json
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

## Repository layout

```
README.md            this file
serve.py             serves the site in public/ on http://127.0.0.1:8796
public/              the site: index.html, easy-*.js, easy.css, knowledge.json (the chat's notes)
  full/              the archive the site reads (archive*.json, series/, alert-library/, …)
  downloads/         the CSV and ZIP files offered on the Data page
  places.json        district boundaries
pipeline/            downloads, the build, and model_scores.py
docs/                model-scores.json, images, screenshots and wireframes
tests/               the chat AI's classification test
research/            the earlier station studies, protocols and pages, kept as a record (see research/README.md)
winter-cache/        local downloads, about 500 MB (not in Git)
```

The earlier studies in `research/` are kept unchanged. Their scripts and pages still assume the old layout, which is in the first commit (`613d8ad`).

## Limitations

- **A snapshot.** Nothing here is live; the archive ends on 7 December 2026.
- **Uneven coverage.** Before 2025 most districts have no value, and the monitor networks change from year to year, so a difference between years is not by itself a trend.
- **Model values.** From 2025, many district values are PAQI's model, not measurements. The map reads low in the smog season (above).
- **Retrospective scores.** All scores are on archived data. The 2026 smog-day chance is in-sample, is scored against corrected low-cost sensors, and failed its one check against a reference monitor.
- **Levels, not causes.** The archive has no data on emissions or weather, so it cannot say why a day was smoggy.
- **Not medical advice.** The advice shown with each level is general guidance tied to the AQI level.

## Sources and licences

- **PAQI / Hawanama** (Pakistan Air Quality Initiative, hawanama.org): monitor readings, daily estimate maps from 1 January 2025, and gridded forecasts, from its API. Licensed CC BY 4.0.
- **US Department of State AirNow and StateAir** (via OpenAQ): the embassy and consulate monitors. US public domain.
- **OpenAQ archive** (openaq-data-archive on AWS): PAQI readings from November 2025 (CC BY 4.0, credit PAQI), and low-cost sensors from AirGradient (CC BY 4.0) and Clarity (CC0). AirGradient sensors are also the inputs and outcomes for the 2026 smog-day chance.
- **NASA POWER**: meteorology, for the earlier studies.
- **Qwen3-1.7B** (Alibaba, Apache-2.0) via **WebLLM** (Apache-2.0): the optional in-browser model, downloaded by the visitor's browser from Hugging Face.

The research paper behind the smog-day chance, with its full reproduction steps, is in the separate research repository `pm25-conformal` (`paper/policy_alerts.tex`, `run_all.py`). It is not included here.
