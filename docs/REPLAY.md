# From an archive row to a replay

[Quick start](../README.md) · [Statistical results](WARNINGS.md) · [District coverage](DATA.md)

For a local file, use [the paired CSV evaluator](PAIRED.md). It needs neither the website nor the archive data. The [onset study](ONSET.md) uses the same evaluator on the four-city records.

## Follow one error

Open [Lahore on 8 April 2021](https://zulfkicar.github.io/smog-replay/warnings.html?city=Lahore&p=0.5&show=missed&case=Lahore-2021-04-08). To run it locally instead, use `python serve.py` from the repository root and replace the site address with `http://127.0.0.1:8796/`. If 8796 is occupied, pass another port to the script.

1. The US Consulate forecast was 35.633% (rounded here). The mean rose from 45.9 to 76.4 µg/m³. The default 50% rule and persistence both missed the crossing.
2. Set the slider to 35% with the arrow keys. The selected example stays visible when it switches to **Crossing caught**. Across Lahore the number of new hits rises from 7 to 13 and false alarms rise from 31 to 39. This example has a filled predictor somewhere in the preceding 72 hours. The complete-input filter excludes it.
3. **Open district replay** to see the same issue on the map. The district uses the calendar day, and the forecast row uses the named monitor. The archive keeps its original probabilities. Browser Back returns to the experiment. Copy the explorer URL to retain the language, sample, cutoff, outcome filter and selected case.
4. Return to all four cities and uncheck the input filter. Try both buttons under **Match 114 false alarms**. The exact scores behind them give 634 and 635 correct alerts. Persistence has 643. Switching between matched points does not change the false alarm count. These points depend on the observed labels.

## Data path and boundaries

| Stage | Implementation and contract |
|---|---|
| Input | [Manifest](../public/full/alert-library/index.json) and five 24 h JSON files. The two Islamabad feeds are disjoint. The record key is city plus issue date. The export took the two-stage probability at zero feedback lag and checked the hourly alignment. |
| Scoring | [Browser module](../public/warning-core.mjs) rejects incomplete series and repeated keys, drops filled or missing target means, and uses `past > 75`, `mean > 75` and `p >= cutoff`. The reference sample has 2,096 rows from 2,785 issues. The optional `input_estimated` exclusion leaves 1,269. No 72 h or 2026 records enter. |
| Interaction | [Explorer](../public/warnings.js) derives the recall curves, exact matches and case list in memory. Each drop in cutoff admits all scores equal to it. The slider moves in percentage points. The buttons use full precision and their labels are rounded. Point the cursor at a button or inspect the URL parameter `p` for the exact probability. No interpolation between operating points. |
| Return to the map | The [archive index](../public/full/archive.json) supplies the reference station’s district, including Karachi’s district 166. The case link uses `?d=…&day=…&lang=…#districts`. [Districts and Ask](../public/easy-data.js) read the year file and join prior PM by city and issue date. District pollution and AQI never enter the warning rule. |

The [tests](../tests/test_warning_study.py) pin the five shipped inputs individually. The static site and the analysis below use those public inputs alone. Recreating the original training or verifying every raw hourly measurement would require data outside this repository. [Archive reconstruction](DATA.md#rebuilding-the-archive) is a separate workflow.

## Checks and dependencies

Run from the repository root. Python 3.10+ and a browser with native ES modules are enough for the site. Python tables, CSV and tests use only the standard library.

```bash
python -m unittest discover -s tests -v
python pipeline/crossings.py
python -X utf8 -m pipeline.warning_study
python -X utf8 -m pipeline.warning_study --curve
```

The first suite independently counts all alert sets by comparing scores directly at each cutoff. It also verifies calibration bands, ties, the two example errors, printed tables, archive joins and hashes. CSV output includes the no-alert sentinel `inf` for each sample.

| Optional command | Tested environment | What it checks |
|---|---|---|
| `node --test tests/test_warnings.mjs` | Node 24.22.1 and Python 3.13.7 | Compares the JavaScript curve to the Python CSV at every distinct score, verifies every case link and checks malformed data and tied scores. Set `PYTHON` if the interpreter is named differently. |
| `python -X utf8 -m pipeline.warning_study --figure` | Python 3.13.7, Matplotlib 3.10.7, NumPy 2.3.3 | Redraws [the study figure](images/warning-study.png). |
| `node tests/explorer.cjs` | Node 24.22.1, Playwright 1.62.1 and installed Chrome 158 | Starts and stops an ephemeral loopback server. Exercises the UI with external requests blocked. Saves screenshots in `logs/github-checks/`. |

If needed, install the optional chart package in an isolated Python environment with `python -m pip install matplotlib==3.10.7 numpy==2.3.3`. The browser test can use a local `npm install --no-save --package-lock=false playwright@1.62.1` with Chrome already installed. Neither package is required to explore the data.

The explorer makes only local requests. The existing Ask view may try to load WebLLM 0.2.89 to check the model cache on WebGPU browsers. Rule-based answers work with that request blocked. The optional model and [its download](CHAT.md) are outside the warning study.
