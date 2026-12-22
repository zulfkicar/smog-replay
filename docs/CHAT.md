# The chat and its optional AI

How **Ask** answers questions, and what the optional in-browser model does and does not do.

[← Back to the README](../README.md)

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
