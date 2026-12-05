# Lahore episode · standalone demo
Requires Python 3 and a browser. Copy or extract this folder anywhere; no other project files, account, pip packages or internet access are needed.

1. Run `python demo.py` in this folder and open **http://127.0.0.1:8797/**.
2. Switch the window ending date and forecast lead. Expand the exact readings to inspect the 24 hourly values.
3. Run `python demo.py --scores` to verify the data hash and reproduce this table from the bundled observations and forecasts:

| Lead | Matched days | MAE | RMSE |
|---|---:|---:|---:|
| +24h | 4 | 31.11 | 42.88 |
| +72h | 4 | 75.64 | 80.05 |

Units: µg/m³. These are four selected winter mornings, not the national benchmark or prospective model results. StateAir Lahore measurements via OpenAQ; see manifest.json for the original source, sensor, selection and checksums. Forecasts are frozen project outputs. This demo reproduces scoring, not model training. No new data licence is implied.
