# Does the probability add warning beyond the last concentration?

**The answer depends on when the cutoffs are chosen.** Across the whole archive at 59 false alarms, the 50% probability rule caught 47 crossings and the matched prior concentration rule caught 36. When both rules were fixed using only earlier outcomes at the main 5% allowance, the concentration rule caught six more later crossings and raised five more false alarms. With complete PM inputs the difference in hits reversed. The evidence does not support choosing a replacement alert rule.

Run `python -m pipeline.onset` and `python -m pipeline.onset --complete` from the repository root. Add `--json` for the exact cutoffs, paired disagreements and resampling results. To check another monitor, see [the local CSV guide](PAIRED.md).

## Comparison design

This is a new analysis of a previously inspected replay. The calendar split, operating rule and sensitivity choices below were set before computing the new comparison. The later records have already been viewed in earlier analyses. No model is trained or recalibrated.

- Keep the [four-city reference cases](WARNINGS.md) with an observed target. One issue is one site and forecast time. Keep only prior means ≤75 µg/m³ for the onset analysis. Above 75 is a separate continuation question. Persistence predicts no crossing on every eligible onset case.
- Compare the full archived probability with the **preceding 24-hour PM2.5 mean** as a continuous warning score. Either can alert before a mean exceeds 75. Use the same rows for both. An outcome is positive only if the target mean exceeds 75.
- Descriptive comparison only. Compare the original 50% rule with the prior-mean score at the same number of false alarms. Also compare both rankings at 1%, 5% and 10% of all eligible non-events, rounded down. Use the largest attainable common count within each budget. Keep ties intact.
- Chronological check. Freeze thresholds at **1 January 2024, 08:00 PKT**. Use earlier issues only if their entire target was available by the split. In the archive this means issue plus 25 hours, assuming immediate reporting at the end of the target. Do not use earlier labels that mature later. Score all later issues with the frozen rules. Report actual later false alarms even if they diverge. The prespecified main allowance is 5% of earlier non-events, with 1% and 10% sensitivities.
- For each score, alert **strictly above** the first excluded negative score. This uses only earlier negatives to set the frozen ranking cutoffs. The original rule remains **probability ≥0.5**. Show the main pooled pair by city and year, a check with separate development cutoffs for each city, and a repeat excluding any filled PM input in the preceding 72 hours.
- Reuse the same later calendar blocks for both rules and all cities together. Use fixed 7-, 28- and 56-day blocks anchored to the split, including empty blocks, and 2,000 paired resamples with replacement per length. Keep the thresholds fixed. Report the middle 95% of changes in recall and false-positive rate as a sensitivity check. Differences are probability minus prior concentration.

## What was compared

The [export manifest](../public/full/alert-library/index.json) links the five 24 h series to the archived two-stage probability. Of 2,785 issues, 689 had a filled or missing outcome. The two Islamabad feeds are joined by city and issue instant. District measurements, 72 h forecasts and the separate 2026 tuning series play no role. See [the precise windows](DATA.md) and [previous analysis](WARNINGS.md).

At the original 50% cutoff, 47/112 new crossings were caught with 59 false alarms on 1,227 non-events. Separately, 606/643 continuations were caught with 84 false alarms on 114 non-events. The old 114-false-alarm comparison pooled these two starting states. A prior-concentration rule can warn while the prior mean is still below 75, unlike repeating the previous binary state.

### Equal counts on previously inspected records

| Allowance | Actual false alarms for each rule | Probability hits / 112 | Prior mean hits / 112 |
|---|---:|---:|---:|
| Original probability rule’s false alarm count | 59 | 47 | 36 |
| 1% | 12 | 23 | 6 |
| 5% | 61 | 47 | 37 |
| 10% | 121 | 76 | 61 |

The matched score boundary uses the largest common attainable count. At the original budget, the probability ranking gives the same calls as the 50% rule here. On other data the strict ranking boundary can include different hits at the same false alarm count. Always read the original rule separately. Only the paired operating points in this section use the entire record to set cutoffs.

**Numerical check.** The source stores floating-point means. A first pass treated two numerically distinct representations of the same concentration as different ranks. At the 10% allowance it admitted 122 false alarms and produced 77 versus 61 hits. Rounding only the prior ranking score to nine decimal places keeps that tie intact, reducing the common count to 121. Event labels, eligibility and probabilities retain full precision. The primary frozen comparison was unchanged. Never use the rounded display values to select cases.

## Earlier cutoffs applied to later issues

There were 808 development rows (73 crossings and 735 non-events) and 531 later rows (39 crossings and 492 non-events). No otherwise eligible prior-low target straddled this particular split. The main thresholds are **p > 0.49551862782553574** and **prior PM2.5 > 66.75 µg/m³**. At the same 36 development false alarms, the two rules caught 34 versus 21 of 73 crossings.

| Earlier allowance | Earlier false alarms each | Later probability hits / 39 | Later PM hits / 39 | Later probability false / 492 | Later PM false / 492 |
|---|---:|---:|---:|---:|---:|
| 1% | 7 | 8 | 3 | 11 | 5 |
| **5%** | **36** | **14** | **20** | **27** | **32** |
| 10% | 73 | 28 | 28 | 48 | 70 |

The later counts are free to diverge. Forcing them to match would use later labels. The unchanged 50% probability rule itself caught **13/39** with **25** false alarms. At the frozen 5% settings both methods caught nine crossings, only the probability caught five, only the prior mean caught eleven, and both missed fourteen.

Two complete-input disagreements are visible in the existing explorer by issue date. [Karachi, 10 February 2024](https://zulfkicar.github.io/smog-replay/warnings.html?city=Karachi&show=caught&case=Karachi-2024-02-10) rose from 55.58 to 92.79 at roughly 77% probability. The probability alone warned. [Lahore, 5 September 2024](https://zulfkicar.github.io/smog-replay/warnings.html?city=Lahore&show=missed&case=Lahore-2024-09-05) rose from 67.96 to 76.50 at roughly 8%. The concentration rule alone warned. The explorer keeps the original 50% default and binary persistence comparison. Both examples have the same probability decision at 50% and at the frozen cutoff.

### City and calendar variation

All rows use the same two pooled 5% development cutoffs. P means forecast probability. PM means previous concentration.

| Later subset | Crossings | Non-events | P hits | PM hits | P false | PM false |
|---|---:|---:|---:|---:|---:|---:|
| Lahore | 7 | 25 | 1 | 1 | 2 | 7 |
| Karachi | 7 | 85 | 2 | 2 | 6 | 5 |
| Islamabad | 14 | 307 | 8 | 11 | 7 | 10 |
| Peshawar | 11 | 75 | 3 | 6 | 12 | 10 |
| 2024 | 26 | 280 | 7 | 11 | 18 | 24 |
| 2025 | 13 | 212 | 7 | 9 | 9 | 8 |

Islamabad supplies 321/531 later rows, partly because its series extends to December 2025. The other monitors end in February or March 2025. The six-hit difference comes from Islamabad and Peshawar. Freezing a **separate** 5% pair in each city instead gives P and PM 18 and 17 hits with 38 and 64 false alarms. For Islamabad alone those local rules give 12 and 13 hits with 22 and 45 false alarms. Local development quantiles can transfer poorly. The per-city experiment is a sensitivity check and changes the operating point.

### Paired temporal sensitivity

The main later recall difference is −15.38 percentage points. The false-positive rate difference is −1.02 points. A false-positive rate divides false alarms by all non-events. It differs from the fraction of alerts that were false.

| Block length | Occupied / total blocks | Recall difference, pp | False-positive rate difference, pp |
|---|---:|---:|---:|
| 7 days | 87/104 | −33.33 to +3.57 | −4.28 to +2.31 |
| 28 days | 26/26 | −34.29 to +6.07 | −5.27 to +4.71 |
| 56 days | 13/13 | −37.14 to +7.50 | −5.21 to +5.56 |

Each draw samples as many whole blocks as in the later period up to its last eligible issue. Adjacent issues inside each block stay together. The final block may be partial. The seed is 20261212 plus the block length in days. The reported endpoints are the 2.5th and 97.5th empirical percentiles with inclusive linear interpolation. All 2,000 draws per length had both denominators. These ranges span zero at every length. They are conditional on the chosen earlier cutoffs and available dates. They do not quantify cutoff uncertainty or remove seasonality, coverage shifts or prior inspection.

**Complete-input check.** Dropping 827 issues with a filled input leaves 1,269 total and 842 prior-low rows. In the full descriptive comparison at 29 false alarms P caught 32/67 and PM caught 17/67. The earlier 5% cuts happen to be unchanged at 23 false alarms each. Among 326 later rows, P caught 9/19 with nine false alarms and PM caught 8/19 with seventeen. Of the 20 later crossings excluded in this check, P caught five and PM caught twelve. This explains the reversal arithmetically. It cannot isolate the effect of filling readings.

## Reproduction and references

[Scoring code](../pipeline/onset.py) · [Input checks](../pipeline/paired.py) · [Regression tests](../tests/test_onset.py). The tests reconstruct cutoffs directly from the five JSON files and perturb later data to check that earlier thresholds stay fixed.

Method references include the [scikit-learn ROC definitions](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.roc_curve.html), [decision threshold guidance](https://scikit-learn.org/stable/modules/classification_threshold.html) and [fixed-length time series resampling](https://stat.ethz.ch/R-manual/R-devel/library/boot/html/tsboot.html). The implementation uses Python's standard library. The shared calendar blocks and common attainable budgets are specific to this study.
