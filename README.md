# Smog Replay: Air Quality and Forecasts in Pakistan

A smog forecast can look accurate just by predicting that a polluted day will be followed by another one. I wanted to know how often the model gave a warning **before pollution rose**.

Smog Replay lets you compare an archived forecast with the reading that followed. The [district map](https://zulfkicar.github.io/smog-replay/) shows how air quality changed across Pakistan from 2018 to 2026. The [warning explorer](https://zulfkicar.github.io/smog-replay/warnings.html) focuses on four cities where I could check forecasts against monitors.

## A missed warning in Lahore

On [8 April 2021](https://zulfkicar.github.io/smog-replay/warnings.html?city=Lahore&p=0.5&show=missed&case=Lahore-2021-04-08), the model gave Lahore a 36% chance of crossing the study’s PM2.5 threshold. The previous average was 45.9 µg/m³, with some earlier readings estimated. The measured average for the next period was 76.4 µg/m³. At a 50% cutoff, the model missed it.

Move the cutoff to 35%. That catches this case and five other missed events in Lahore, but adds eight false alarms. You can select any count to see the dates behind it.

![Warning explorer showing the cutoff, missed warnings and a case in Islamabad](docs/images/warning-explorer.png)

## How many events the model caught

I checked 2,096 forecasts from 2021 to 2025. At the 50% cutoff, the model caught:

| Starting conditions | Events caught | Share |
|---|---:|---:|
| The average rose from 75 µg/m³ or less to above 75 | 47 of 112 | 42% |
| The average was already above 75 and stayed there | 606 of 643 | 94% |

The second case was much easier. In a separate test, I used earlier dates to set the warning rules and compared them on later dates. The model caught 14 of 39 new events, versus 20 for a rule using the previous reading. It also raised fewer false alarms, 27 instead of 32. [Full comparison](docs/ONSET.md)

## Where the probability comes from

At 8 am Pakistan time, the model uses past monitor readings, weather data and the time of year. It estimates the chance that the **24-hour average from 9 am to 9 am the following day** will exceed 75 µg/m³. That period is different from a calendar day on the district map.

![Two estimates use the regressor’s recent errors and one comes from a classifier. Their average gave Lahore a 36% chance on 8 April. The measured 24-hour mean was 76.4 µg/m³.](docs/images/warning-model.svg)

A [LightGBM](https://github.com/microsoft/LightGBM) model predicts the concentration. I use its errors from the previous 90 days in two ways. First, I count how often adding a past error would push the forecast above 75 µg/m³. Then I fit a bell curve to the same errors and estimate the chance from that curve. A separate classifier predicts the chance directly.

I check each estimate against earlier outcomes before averaging the three. The [full study](docs/BACKGROUND.md) also tests a fourth estimate from a recurrent network. The [archived warnings](public/full/alert-library/index.json) use the three shown here.

## Run locally

From the repository root, run `python serve.py` with Python 3.10 or later. Open [the local map](http://127.0.0.1:8796/) or [the warning explorer](http://127.0.0.1:8796/warnings.html). No API key or training is needed.

[Try your own forecasts](docs/PAIRED.md) · [Warning results](docs/WARNINGS.md) · [City results](docs/RESULTS.md#new-crossings-and-continuations) · [Reproduce the analysis](docs/REPLAY.md) · [Optional chat](docs/CHAT.md)

## Archive and attribution

The [district archive](docs/DATA.md) has fewer locations in earlier years. Grey areas have no data. A district value may come from several monitors or a model estimate. The warning test uses readings from the same reference station before and after each forecast.

* **PAQI / Hawanama** (hawanama.org): monitors, daily estimate maps and forecasts. CC BY 4.0.
* **US Department of State AirNow / StateAir** via OpenAQ: embassy and consulate monitors. Public domain.
* **OpenAQ archive**: AirGradient (CC BY 4.0) and Clarity (CC0) low-cost sensors.
* **NASA POWER**: weather for the forecast.
* **Qwen3-1.7B** (Apache-2.0) via **WebLLM**: the optional in-browser model.
