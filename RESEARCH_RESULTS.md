# Research results and path to a paper

**Question.** At a previously unscored Pakistani monitor, how much does archived forecast weather add beyond yesterday’s PM2.5? The daily station model, externally sourced hourly grid, and prospective station-day ledger are three distinct products.

## Experiment
The candidate specified in [the protocol](CHALLENGER_PROTOCOL.md) is a standardized Huber regression of tomorrow-minus-yesterday, with 0.6 shrinkage. The temperature model does not need a mixing-height or wind input; requiring their historical availability might unnecessarily reduce its training support. We therefore compared the original 360 train rows with an expanded 634-row winter set, using identical features and labels on their intersection. The expansion starts Dec 2021; both sets end Feb 2025. No dates or station outcomes from the evaluation were used for fitting. The evaluation itself has been inspected previously; these findings are exploratory.

| Learner | Train rows | Pooled MAE | RMSE | R² |
|---|---:|---:|---:|---:|
| Frozen temperature booster | 360 | 18.34 | 25.84 | .837 |
| Frozen wind booster | 360 | 18.20 | 24.63 | .851 |
| Ridge residual | 360 | 18.41 | 25.93 | .835 |
| Random forest residual | 360 | 18.51 | 26.40 | .829 |
| Huber residual, matched support | 360 | 18.05 | 25.38 | .842 |
| Huber residual, expanded support (planned primary candidate) | 634 | 18.41 | 25.73 | .838 |

The larger-history candidate **did not improve pooled MAE** over the default. The smaller Huber fit improved MAE by 0.29, with an approximate 95% paired interval of −0.02 to +0.63 µg/m³ (positive favours challenger). The expanded fit’s interval was −0.52 to +0.34. These resample seven-day blocks within each winter, keeping same-date stations together; the second winter has only four dates, and the intervals do not capture geography or model-selection uncertainty. No change to the operational model or schedule.

## What would make this publishable?
Treat this as a candidate *forecast evaluation* paper, not a claim to have invented a better regressor. The testable contribution is a traceable comparison of weather-informed models with persistence and chemical forecasts under changing station coverage.
1. Lock a future untouched evaluation period and a primary endpoint (paired station-day MAE) before examining results. Keep all cities with stated coverage; include city-equal sensitivity alongside station-day pooling. Retain failures and missing-input counts.
2. Compare against a regularized linear residual, persistence, climatology and issued CAMS. For PAQI match issue cutoff, lead, target window and station identity. Investigate the proposed Huber model in a separate preregistered shadow study before considering promotion.
3. Specify event thresholds and minimum support before testing peak performance. Report uncertainty, bias, station mix and performance by winter; do not infer national generalization from 22 monitors. Check instrument provenance and delivery lag; assess independent reference monitors where available.
4. Release only cleared data, or reproducible acquisition and scoring code where redistribution is restricted. Provide hashes, environment, exclusions and a clean-checkout verification. A positive result or publication is not guaranteed.

## Reproduction
- [Per-city and pooled metrics](docs/research/model-scores.csv), [paired predictions](docs/research/challenger-pairs.csv), [training windows, source hashes and intervals](docs/research/experiment.json).
- From the project directory, `python research_challenger.py` reconstructs fits using the existing research environment and local weather/feature caches; `python plot_research.py` regenerates the two README figures from the included CSV with pandas, NumPy and matplotlib. No GPU required.
- The portable historical exhibit reproduces the frozen city scores independently of these research fits. The prospective ledger remains the source of truth for genuinely issued forecasts.
