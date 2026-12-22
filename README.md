# Smog Replay

PM2.5 in Pakistan's districts, 2018–2026, and smog forecasts built with conformal prediction.

**Could a forecast warn people before a new smog episode?** Across 2,096 archived forecasts in four Pakistani cities, the 50% alert rule caught **47 of 112 new crossings** and **606 of 643 continuations**. Explore the errors in English or Urdu, then open the actual district and date on the map.

**[Open the live site](https://zulfkicar.github.io/smog-replay/)** or go straight to the [warning explorer](https://zulfkicar.github.io/smog-replay/warnings.html).

## Run locally

From the repository root with Python 3.10 or later, run one command. No API key, training or package installation is required.

```bash
python serve.py
```

Then open <http://127.0.0.1:8796/>. The warning explorer is also linked from **Data**.

![Warning explorer showing 65 missed crossings, the cutoff curves and a real missed warning in Islamabad](docs/images/warning-explorer.png)

## Investigate a missed warning

Open [Lahore on 8 April 2021](https://zulfkicar.github.io/smog-replay/warnings.html?city=Lahore&p=0.5&show=missed&case=Lahore-2021-04-08). The US Consulate forecast was about 36%. The monitor mean rose from 45.9 to 76.4 µg/m³. Move the cutoff from 50% to 35% to catch that crossing. Across Lahore, this catches six more crossings and adds eight false alarms. For an example of a false alarm, [22 March 2021](https://zulfkicar.github.io/smog-replay/warnings.html?city=Lahore&p=0.5&show=false&case=Lahore-2021-03-22) had a 72% forecast and a mean of 55.1.

**Compare at equal cost in false alarms.** Persistence repeats the previous state. Across all four cities it raised 114 false alarms. At that same count the model caught 35 or 36 new crossings but missed 44 continuations. Both matched settings use outcomes already seen in this replay. [Thresholds and calibration](docs/WARNINGS.md) explain the tradeoff and [the complete-input check](docs/RESULTS.md#new-crossings-and-continuations).

## Conformal prediction

This project was also a way to learn conformal prediction, which uses a model's past errors to say how uncertain its next forecast is. It is used in two places.

**In the smog-day chance.** One of the three averaged components counts how often recent held-out errors would have pushed the forecast past 75 µg/m³.

**In a separate study of 90% intervals.** For hourly PM2.5 in Lahore, Karachi and Islamabad, 24 hours ahead, standard split conformal covered only 74% of outcomes in smog season. Calibrating smog season separately (Mondrian conformal) brought coverage to 90%, with intervals about 1.5 times as wide. [Methods and full results](docs/BACKGROUND.md#-conformal-prediction)

## How it works

**Check your own forecasts locally.** Use the [paired CSV guide](docs/PAIRED.md) to compare your probabilities with the previous concentration. The CLI audits timestamps, missing data and filled readings. Try the synthetic example without uploading anything.

```bash
python -m pipeline.onset --csv examples/paired.csv --limit 35 --split 2024-02-01T08:00Z --cases
```

**Does the model beat a concentration threshold?** Among issues starting at or below 75, it caught 47 crossings versus 36 at 59 false alarms across the full replay. With cutoffs fixed from earlier records at a 5% false-positive allowance, it caught 14 of 39 later crossings versus 20, with 27 versus 32 false alarms. [The onset study](docs/ONSET.md) shows the reversal, city differences and paired calendar-block checks. These later dates had already been inspected.

The [JavaScript scorer](public/warning-core.mjs) and [Python analysis](pipeline/warning_study.py) independently read the [frozen 24-hour forecasts](public/full/alert-library/index.json). Each issue at 08:00 PKT compares the preceding mean with the mean from 09:00 to 09:00 the next morning. A new crossing goes from ≤75 to >75 µg/m³. The study covers 2021–2025 reference monitors, excludes filled outcomes and leaves out the 2026 tuning series. These averages cannot establish the hour pollution began.

```bash
python -m unittest discover -s tests -v
python -X utf8 -m pipeline.warning_study
python -m pipeline.onset
```

[Architecture, dependencies and browser checks](docs/REPLAY.md) · [Forecast research](docs/BACKGROUND.md) · [Optional chat model](docs/CHAT.md)

## Archive and attribution

The [district archive](docs/DATA.md) contains 125,317 district-day values from 1 January 2018 to 7 December 2026. Only 4–13 mapped areas have data in each year through 2024. From 2025, measurements and model maps cover 156 of 157 areas daily. Grey means missing. District values use local calendar days and can differ from the monitor outcome.

Data and model credits as recorded in this archive follow. Provider terms apply separately.

* **PAQI / Hawanama** (hawanama.org): monitors, daily estimate maps and forecasts. CC BY 4.0.
* **US Department of State AirNow / StateAir** via OpenAQ: embassy and consulate monitors. Public domain.
* **OpenAQ archive**: AirGradient (CC BY 4.0) and Clarity (CC0) low-cost sensors.
* **NASA POWER**: weather for the forecast.
* **Qwen3-1.7B** (Apache-2.0) via **WebLLM**: the optional in-browser model.
