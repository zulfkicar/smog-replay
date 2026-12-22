# How much warning did the replay give?

The [separate onset study](ONSET.md) compares probability with a threshold on the previous concentration, freezes cutoffs before 2024 and checks the sensitivity to time blocks. The original comparison with binary persistence follows below.

[Smog Replay](../README.md) · [City results](RESULTS.md#new-crossings-and-continuations) · [Source and window definitions](DATA.md)

Explore this tradeoff in the [warning explorer](https://zulfkicar.github.io/smog-replay/warnings.html). The [reproduction guide](REPLAY.md) explains the archive, case links and independent checks.

At the original 50% cutoff, the model caught **47 of 112 new crossings** and **606 of 643 continuations**. It missed 65 new crossings. Lowering the cutoff to 40% caught 16 more crossings and 16 more continuations, at the cost of 37 additional false alarms.

![At 50%, recall was 42% for new crossings and 94% for continuations. Forecasts near 50% overstated the frequency of new crossings.](images/warning-study.png)

## What counts as a warning?

One forecast represents one city at 08:00 Pakistan time. Both the preceding and target means come from the same reference series. The preceding 24 hours end at issue. The target starts an hour later and runs from 09:00 to 09:00 the following morning. A target mean above 75 µg/m³ is a new crossing if the prior mean was at or below 75, and a continuation otherwise. The two windows cannot establish the first polluted hour or whether a warning reached anyone.

This is a **descriptive sweep of previously inspected 2021–2025 predictions**. We pool one vote per forecast, including the Islamabad extension, and exclude 689 filled or absent outcomes. The second sample also excludes 827 issues with filled PM inputs anywhere in the preceding 72 hours. The 2026 tuning data stay separate. Nothing was fitted or selected for future use.

## Equal false alarms

**Persistence** repeats the prior state. At the original cutoff the model gained 47 new hits, lost 37 continuations and raised 29 more false alarms than persistence. It made 19 more errors when a miss and a false alarm cost the same.

With **114 pooled false alarms** for each method, persistence caught 643 continuations and no new crossings. The model moved 38 false alarms from the prior-high group to the prior-low group. It caught 35 or 36 crossings but missed 44 continuations, for **8 or 9 fewer total hits**. The two attainable alert sets differ by one correctly anticipated Karachi crossing on 21 December 2023. The exact cutoff intervals are:

| Alert if probability is at least the cutoff | New hits | Continued hits | False alarms |
|---|---:|---:|---:|
| (0.5588186421089529, 0.5618362941555773] | 35 | 599 | 114 |
| (0.5550091222598329, 0.5588186421089529] | 36 | 599 | 114 |

The lower endpoint is excluded. Each row in the tables below marked **Exact** uses the upper endpoint of a distinct attainable alert set. Different cutoffs can have the same false alarm count because adding a true event costs no false alarms. The archived scores are distinct at full precision. The sweep moves identical scores together and reports adjacent points if a tie skips a budget. It never breaks ties by outcome or interpolates an unattainable alert set. These cutoffs require seeing the outcomes, so the comparison cannot prescribe a future threshold.

**Matching within each group is different.** Below or at 75, persistence never alerts and its false alarm budget is zero. In this replay the model could catch 0, 1 or 2 crossings before the first false alarm (highest non-event probability 0.8299383469179596). The last zero-false point for that group still has 27 false alarms in the other group. Above 75, persistence always alerts and already catches all 643 events. Matching its 114 false alarms there means allowing every non-event, which yields no improvement over alerting on every issue. A single global cutoff cannot simultaneously achieve both group budgets here.

**Complete PM inputs.** At the matched budget of 63, the model caught 21 new crossings and 333–336 continuations, versus 0 and 364 for persistence. Four distinct alert sets give 354–357 total hits. The narrower sample changes which dates and cities contribute.

## Calibration

Each point in panel B compares the mean predicted probability with the observed event share **among all forecasts in the band**, including non-events. Bands include their lower edge and exclude the upper edge except for 100%. Below the diagonal, predicted probabilities are too high on average. The labels are sample sizes.

- **Prior mean ≤75.** The average forecast was 12.0% and the observed rate was 8.4%. In the 40–60% band, 31 of 90 crossed (34.4%) against 50.4% predicted. Only four forecasts reached 80% or higher.
- **Prior mean >75.** The average forecast was 82.8% and the observed rate was 84.9%. In the same middle band, 38 of 65 continued (58.5%) against 51.3% predicted. The highest band has 518 forecasts.

Brier loss is the mean squared error of the probabilities. It was 0.0610 and 0.1106 in the two groups. Encoding persistence as 0 or 1 gives 112/1,339 = 0.0836 and 114/757 = 0.1506. A lower Brier loss can coexist with more binary errors. Brier loss measures more than calibration alone. Sparse bands, repeated days in the same episode and uneven city coverage limit generalisation. These rates describe the archive without assuming independent days.

## Reproduce

From the repository root, run `python -X utf8 -m pipeline.warning_study` for both sets of tables. Add `--figure` to redraw the PNG with Matplotlib, or `--curve` for all distinct cutoffs as CSV. The first point in each sample uses `inf` to represent no alerts. The [input manifest](../public/full/alert-library/index.json) identifies the two-stage probabilities. All calculations use the full precision of those files.

### Unfilled targets (2,096)

| Cutoff | New hits | Continued hits | All hits | False if prior low | False if prior high | All false |
|---|---:|---:|---:|---:|---:|---:|
| 10% | 101 | 643 | 744 | 323 | 111 | 434 |
| 20% | 96 | 639 | 735 | 209 | 107 | 316 |
| 30% | 78 | 635 | 713 | 128 | 103 | 231 |
| 40% | 63 | 622 | 685 | 83 | 97 | 180 |
| 50% | 47 | 606 | 653 | 59 | 84 | 143 |
| 60% | 32 | 584 | 616 | 24 | 70 | 94 |
| 70% | 20 | 532 | 552 | 10 | 49 | 59 |
| 80% | 2 | 486 | 488 | 2 | 32 | 34 |
| 90% | 1 | 380 | 381 | 0 | 14 | 14 |
| Persistence | 0 | 643 | 643 | 0 | 114 | 114 |
| Exact · 0.5618362941555773 | 35 | 599 | 634 | 38 | 76 | 114 |
| Exact · 0.5588186421089529 | 36 | 599 | 635 | 38 | 76 | 114 |
| Zero false when prior ≤75 · 0.8307995001635623 | 2 | 463 | 465 | 0 | 27 | 27 |

| Prior mean | Forecast band | Events / forecasts | Mean forecast | Observed | Brier |
|---|---|---:|---:|---:|---:|
| ≤75 | 0–20% | 16 / 1034 | 3.0% | 1.5% | 0.0163 |
| ≤75 | 20–40% | 33 / 159 | 28.4% | 20.8% | 0.1701 |
| ≤75 | 40–60% | 31 / 90 | 50.4% | 34.4% | 0.2629 |
| ≤75 | 60–80% | 30 / 52 | 69.8% | 57.7% | 0.2468 |
| ≤75 | 80–100% | 2 / 4 | 87.8% | 50.0% | 0.3467 |
| ≤75 | All | 112 / 1339 | 12.0% | 8.4% | 0.0610 |
| >75 | 0–20% | 4 / 11 | 13.8% | 36.4% | 0.2626 |
| >75 | 20–40% | 17 / 27 | 32.4% | 63.0% | 0.3204 |
| >75 | 40–60% | 38 / 65 | 51.3% | 58.5% | 0.2440 |
| >75 | 60–80% | 98 / 136 | 70.3% | 72.1% | 0.2054 |
| >75 | 80–100% | 486 / 518 | 94.1% | 93.8% | 0.0547 |
| >75 | All | 643 / 757 | 82.8% | 84.9% | 0.1106 |

### Complete PM inputs (1,269)

| Cutoff | New hits | Continued hits | All hits | False if prior low | False if prior high | All false |
|---|---:|---:|---:|---:|---:|---:|
| 10% | 61 | 364 | 425 | 180 | 61 | 241 |
| 20% | 59 | 361 | 420 | 121 | 58 | 179 |
| 30% | 46 | 357 | 403 | 69 | 55 | 124 |
| 40% | 40 | 349 | 389 | 46 | 53 | 99 |
| 50% | 32 | 342 | 374 | 29 | 47 | 76 |
| 60% | 21 | 325 | 346 | 11 | 42 | 53 |
| 70% | 14 | 293 | 307 | 5 | 28 | 33 |
| 80% | 2 | 260 | 262 | 0 | 17 | 17 |
| 90% | 1 | 197 | 198 | 0 | 7 | 7 |
| Persistence | 0 | 364 | 364 | 0 | 63 | 63 |
| Exact · 0.564976529032171 | 21 | 333 | 354 | 19 | 44 | 63 |
| Exact · 0.5640105629531882 | 21 | 334 | 355 | 19 | 44 | 63 |
| Exact · 0.5628987084128655 | 21 | 335 | 356 | 19 | 44 | 63 |
| Exact · 0.5628851261477419 | 21 | 336 | 357 | 19 | 44 | 63 |
| Zero false when prior ≤75 · 0.7952166607346332 | 4 | 261 | 265 | 0 | 17 | 17 |

| Prior mean | Forecast band | Events / forecasts | Mean forecast | Observed | Brier |
|---|---|---:|---:|---:|---:|
| ≤75 | 0–20% | 8 / 662 | 2.7% | 1.2% | 0.0127 |
| ≤75 | 20–40% | 19 / 94 | 27.8% | 20.2% | 0.1680 |
| ≤75 | 40–60% | 19 / 54 | 50.2% | 35.2% | 0.2603 |
| ≤75 | 60–80% | 19 / 30 | 70.4% | 63.3% | 0.2284 |
| ≤75 | 80–100% | 2 / 2 | 92.9% | 100.0% | 0.0088 |
| ≤75 | All | 67 / 842 | 11.2% | 8.0% | 0.0536 |
| >75 | 0–20% | 3 / 8 | 14.2% | 37.5% | 0.2739 |
| >75 | 20–40% | 12 / 17 | 31.4% | 70.6% | 0.3543 |
| >75 | 40–60% | 24 / 35 | 51.9% | 68.6% | 0.2305 |
| >75 | 60–80% | 65 / 90 | 70.4% | 72.2% | 0.2021 |
| >75 | 80–100% | 260 / 277 | 93.5% | 93.9% | 0.0545 |
| >75 | All | 364 / 427 | 81.3% | 85.2% | 0.1160 |
