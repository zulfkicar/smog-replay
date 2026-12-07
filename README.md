# Smog Replay: Daily PM2.5 for Every District of Pakistan, 2018–2026

**A research archive with a map, a bilingual chat, and conformal prediction for smog forecasts, scored on held-out data**

This repository holds the archive, the pipeline that builds it, the smog-day forecast and the site that shows them. Every district of Pakistan gets one PM2.5 value per day, from 1 January 2018 to 7 December 2026. An interactive atlas lets you see any day on a map, ask questions about it in English or Urdu, and download every number. The forecasts are scored on held-out data.

The forecasting side began as a hands-on study of **conformal prediction**: can a model's error bars keep their promise when Pakistan's smog season changes how pollution behaves? That study, and the smog-day chance built on it, are summarised below.

* [Results in full](docs/RESULTS.md)
* [The data and how it is built](docs/DATA.md)
* [The chat and its optional AI](docs/CHAT.md)

![Smog Replay: the Districts view](docs/images/app.jpg)

![Figure 1: the method at a glance](docs/images/fig1-overview.png)

**Figure 1.** **a** 515 monitors and daily estimate maps. **b** One value per district per day, 2018–2026; shown here for Lahore, one row per year. **c** The smog-day chance (Figure 2), here for Islamabad over a winter, with the days that turned out to be smog days. **d** The interactive atlas. **e** Calibration of the chance on held-out days.

---

## 🚀 Project Summary

* Built a **daily archive for 157 districts over 3,263 days** from 515 monitors (PAQI, US embassy and consulate monitors, low-cost sensors) and PAQI's daily estimate maps.
* Tested **conformal prediction** for PM2.5: a 90% interval held its promise outside the smog season but covered only 74% of outcomes in it. Calibrating separately on past smog seasons (Mondrian conformal) restored 90%, with intervals about 1.5 times as wide.
* Forecast the **chance of a smog day** (daily mean above Pakistan's 75 µg/m³ target) 24 and 72 hours ahead for Lahore, Karachi, Islamabad and Peshawar.
* On **2,096 held-out days (2021–2025)** the 24-hour chance called **88% of days right**, against 64% for always giving the commoner answer (Brier 0.079). At 72 hours: 86%.
* A **chat in English and Urdu** answers from the archive. An optional AI model runs **entirely in the browser**: it only reads the question and never supplies a number.

---

## 📊 Results

**Smog-day chance, 24 hours ahead, 2021–2025 (held out)**

| City | Days | Right | Wrong | Smog days missed | False alarms |
|---|---:|---:|---:|---:|---:|
| Lahore | 511 | 457 (89%) | 54 | 23 | 31 |
| Karachi | 394 | 338 (86%) | 56 | 20 | 36 |
| Islamabad | 627 | 579 (92%) | 48 | 31 | 17 |
| Peshawar | 564 | 477 (85%) | 87 | 28 | 59 |
| **All four** | **2,096** | **1,851 (88%)** | **245** | **102** | **143** |

At 72 hours ahead the chance called 1,595 of 1,847 held-out days right (86%), from 82% in Peshawar to 90% in Lahore.

![Figure 3: results](docs/images/fig3-results.png)

**Figure 3.** **a** Brier loss of the 13 probability models compared in the research (lower is better), 24 h (filled) and 72 h (open); the hybrid ensemble is best at 24 h. **b** Calibration: the chance given against how often smog followed. **c, d** Held-out days by city: smog days called, clean days called, smog days missed and false alarms, with the share called right.

**Against published work.** Published forecasting studies of these cities (Iftikhar et al. 2024, Qureshi et al. 2025, Waseem et al. 2022) predict PM2.5 concentrations. None gives a calibrated probability for Pakistan's 75 µg/m³ daily target, which is what the smog-day chance provides. → [Full tables, per-city counts and the comparison](docs/RESULTS.md)

---

## 🎯 Conformal Prediction

**What it is.** Conformal prediction turns any point forecast into an interval with a promised coverage: "the true value will be inside 90% of these intervals". It needs no assumption about the shape of the errors. It sets the interval's width from the model's errors on recent held-out data. The promise holds only if future errors behave like those recent ones (exchangeability).

**The question.** Pakistan's smog season (November to January) is exactly where that assumption should break: pollution jumps several-fold within weeks. So does the promise survive the season, and which variants repair it?

**The study.** 90% intervals for hourly PM2.5 at 1, 24 and 72 hours ahead, at the US monitors in Lahore, Karachi and Islamabad, 2021–2025. A LightGBM forecast is refit every month, past outcomes only, and outcomes enter only once they would have been known.

![Figure 4: coverage and width of 90% intervals, smog season against the rest of the year](docs/images/fig4-conformal.png)

**Figure 4.** **a** The share of outcomes that fell inside each method's 90% interval, 24 hours ahead. Open: February–October; filled: the smog season. **b** How wide the intervals were.

| 24 h ahead | Coverage, Feb–Oct | Coverage, Nov–Jan | Width in smog season, µg/m³ |
|---|---:|---:|---:|
| Split conformal | 89% | **74%** | 206 |
| Conformalized quantile regression | 91% | 85% | 224 |
| Adaptive conformal (ACI) | 90% | 87% | 278 |
| Mondrian (calibrated per season) | 92% | **90%** | 303 |

**What it showed.**
* Plain split conformal kept its promise outside the smog season, then **covered only 74%** in it: the errors of recent months no longer described the season's errors.
* Adapting online (ACI) recovered most of the gap, but only after the misses had started, since it learns from outcomes as they arrive.
* Knowing that the season is coming and calibrating on past smog seasons (Mondrian) restored 90%, but the intervals were about 1.5 times as wide: honest uncertainty in the smog season is large.
* This is why the smog-day chance (below) is a probability that is refit and recalibrated month by month. Its first component, pE, is itself a conformal quantity: the split-conformal predictive distribution of the forecast, read off at 75 µg/m³.

All horizons are in [docs/RESULTS.md](docs/RESULTS.md#7-conformal-prediction-intervals).

---

## 🧠 Model Details

![Figure 2: the smog-day chance model](docs/images/fig2-model.png)

**Figure 2.** **a** 33 inputs at 08:00: PM2.5 lags and means from the city's US monitor, weather (NASA POWER, lagged so it was already published), calendar terms. **b** Three probabilities of exceeding 75 µg/m³: from the past 90 days' errors of a LightGBM regressor, by counting (pE) and from a normal fit (pG), and from a LightGBM classifier (pC). **c** A two-stage update: other cities nominate a recalibration and the city's own past can veto it. **d** The average is the chance. The hybrid ensemble adds a GRU over the raw 72-hour sequence (pR). **e** Monthly refits from January 2021, each calibrated on the previous 90 days and tested on the next 30. **f** The conformal step: pE counts how often recent held-out errors would have pushed the forecast past 75 µg/m³.

| | |
|---|---|
| Event | Next day's (or day 3's) mean above 75 µg/m³ at the city's US monitor |
| Issued | 08:00 Pakistan time, 24 h and 72 h ahead |
| Components | Split-conformal predictive distribution of the forecast (pE), Gaussian residual (pG), LightGBM classifier (pC); the hybrid ensemble adds a GRU (pR) |
| Validation | Rolling origin: expanding train, 90-day calibration, 30-day test, past outcomes only |
| Paper | `paper/policy_alerts.tex` in the research repository `pm25-conformal` |

---

## 🔧 Pipeline

1. **Download**: `pipeline/fetch_paqi_api.py` (PAQI monitors and maps) and `pipeline/fetch_openaq_archive.py` (US monitors and low-cost sensors)
2. **Build the archive**: `pipeline/build_archive.py` → `public/full/archive*.json` and the downloads
3. **Score every prediction**: `pipeline/model_scores.py` → `docs/model-scores.json`
4. **Train and score the next-day monitor forecast**: `pipeline/own_forecast.py` → `docs/own-forecast.json`
5. **Draw the figures**: `pipeline/figures.py` → `docs/images/` (Figure 4 reads `docs/conformal-intervals.csv`, the interval scores from the research repository)

Steps 3–5 read only files in the repository, so they run on a fresh clone.

---

## ▶️ Running

```bash
git clone https://github.com/zulfkicar/smog-replay.git
cd smog-replay
python serve.py            # open http://127.0.0.1:8796
```

To recompute the scores and figures (needs `numpy`, `lightgbm`, `matplotlib`):

```bash
python pipeline/model_scores.py
python pipeline/own_forecast.py
python pipeline/figures.py
```

Rebuilding the archive from scratch downloads about 500 MB; see [docs/DATA.md](docs/DATA.md).

---

## 📁 Repository Structure

```
├── public/               # the site (index.html, easy-*.js, easy.css)
│   ├── full/             # the archive the site reads
│   └── downloads/        # CSV and ZIP files offered on the Data page
├── pipeline/             # download, build, scoring, own forecast, figures
├── docs/                 # RESULTS.md, DATA.md, CHAT.md, scores (JSON), images
├── tests/                # the chat AI's classification test
├── research/             # earlier station studies, kept as a record
└── serve.py              # local server for public/
```

---

## 🌐 Data Sources

* **PAQI / Hawanama** (hawanama.org): monitors, daily estimate maps and forecasts. CC BY 4.0.
* **US Department of State AirNow / StateAir** via OpenAQ: embassy and consulate monitors. Public domain.
* **OpenAQ archive**: AirGradient (CC BY 4.0) and Clarity (CC0) low-cost sensors.
* **NASA POWER**: weather for the forecast.
* **Qwen3-1.7B** (Apache-2.0) via **WebLLM**: the optional in-browser model.
