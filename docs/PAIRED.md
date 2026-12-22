# Check your own paired forecasts locally

Use this when you already have a probability and two 24-hour means per issue at the same site. The program compares your probability with the prior mean as a warning score. It does not train a model, construct hourly averages or upload anything. Run it in a terminal, without starting the website. Keep private files **outside the repository and its served `public/` folder**. Use anonymous site codes. Output contains aggregate results by site, and optionally record numbers. Keep it local too.

## Try a complete example

From the repository root with Python 3.10 or later, run this on [40 synthetic rows](../examples/paired.csv). The example uses 35 µg/m³ solely to demonstrate another threshold.

```bash
python -m pipeline.onset --csv examples/paired.csv --limit 35 --split 2024-02-01T08:00Z --cases
```

- The audit retains **35 of 40** records. Rows 26–30 show, in order, an estimated outcome, missing outcome, filled input, missing probability and missing prior. Record numbers start at 1 after the header.
- Of the 31 prior-low issues, 23 are available for development and seven for later scoring. Row 31 was issued before the split but its outcome arrives one hour after the split. It appears in the descriptive comparison only.
- Both frozen 5% rules use one earlier false alarm. The thresholds are probability **>0.58** and previous concentration **>32**. Each catches one of three later crossings, with one versus two false alarms. The rules warn on different crossings. Compare records 32 and 33 in the audit. The synthetic example is too small for inference.

For your own file replace the path, threshold and split. Decide the split before inspecting later results. For example, if your probabilities refer to exceeding 50 and the first later issue is midnight UTC on 1 July 2025, the command would be

```bash
python -m pipeline.onset --csv "../my-pairs.csv" --limit 50 --split 2025-07-01T00:00Z --json
```

Omit `--split` for descriptive results alone. The default concentration limit is 75 µg/m³. Use the limit that your probabilities actually predict. Changing the limit cannot convert a forecast for another event. Use `--json --cases` for a machine-readable row audit on standard output.

## File contract

Use a UTF-8, comma-separated file with this exact header. A UTF-8 BOM is accepted. Use one row per site and issue instant and decimal points for numbers. Use ISO timestamps with an offset such as `2025-06-07T07:30+02:00` or `2025-06-07T05:30Z`. Timestamps with seconds are accepted too.

```csv
site,issued_at,prior_end,inputs_available_at,target_start,target_available_at,prior_mean,probability,target_mean,input_estimated,target_estimated
A,2025-06-07T07:30+02:00,2025-06-07T05:00Z,2025-06-07T05:10Z,2025-06-07T05:30Z,2025-06-08T05:30Z,18,0.50,21,0,0
```

| Column | Meaning |
|---|---|
| site | Nonempty, printable, case-sensitive code of up to 80 characters. |
| issued_at | Time the probability was issued and available. |
| prior_end | Exclusive end of the preceding 24-hour mean. The window starts exactly 24 elapsed hours earlier. |
| inputs_available_at | Latest availability of any input used by either rule, including the completed prior mean. |
| target_start | Inclusive start of the future 24-hour mean. The end is exactly 24 elapsed hours later. |
| target_available_at | When the observed target could first be used, including reporting delay. May be blank only if the target is blank. |
| prior_mean, target_mean | Nonnegative finite PM2.5 means in µg/m³ from the same site and measurement system. Leave a missing mean blank. |
| probability | Finite number from 0 to 1 for the target mean **strictly above** the limit. Use 0.36 for 36%. Leave missing forecasts blank. |
| input_estimated | 1 if a PM input or the prior mean contains filled readings, otherwise 0. |
| target_estimated | 1 for a filled or estimated target, otherwise 0. |

Supply comparable leads and measurement methods together. Separate different horizons into different files. The tool accepts gaps and arbitrary issue times. It cannot verify how the averages, flags or probabilities were produced. Use archived forecasts made with information available at issue. An in-sample reconstruction with an earlier timestamp can still leak future information.

## Validate and interpret

1. The importer checks `prior_end ≤ inputs_available_at ≤ issued_at ≤ target_start` and `target_available_at ≥ target_start + 24 hours`. Duplicate site-instants are rejected after time zone conversion. A late input, invalid flag, impossible time, malformed row or non-finite value fails the file. Fix the reported row and rerun. The source is never rewritten.
2. Estimated targets are always excluded. Missing targets, priors and probabilities are then excluded in that order. A row counts once under its first exclusion reason. Filled PM inputs are excluded by default for CSV. Use `--allow-filled` only as an explicit sensitivity check. The native archive instead follows its earlier protocol and uses `--complete` for that exclusion.
3. **Original rule** reports both starting states at probability ≥0.5. **Descriptive** comparisons use all eligible prior-low records and their outcomes. The matched count is the largest common attainable budget, so ties can leave budget unused. Original-rule hits are reported separately from the ranking comparisons. A threshold of −1 is the all-alert sentinel for nonnegative scores.
4. **Frozen** comparisons use only earlier rows with labels available by the split. Later records begin at the split. `--cases` identifies development, immature and later prior-low rows. The two frozen alert flags on later rows use the common 5% development allowance. The site-specific sensitivity is separate. Errors reported as false / non-events use all non-events as denominator. See [study methods](ONSET.md) for the paired resampling.
5. A zero denominator means the corresponding rate is unavailable. A group without development negatives cannot set an operating point. Empty eligible input or a requested split without earlier negatives or later prior-low cases returns exit code 2 after reporting the audit. Block summaries are omitted when fewer than two blocks are occupied or more than 5,000 would be needed. Draws with no events or no non-events are omitted for the affected rate. Small numbers of blocks or events make these diagnostics unstable.

Use `python -m unittest discover -s tests -v` for the offline regression tests. No API, Python package installation or browser is needed for this workflow.
