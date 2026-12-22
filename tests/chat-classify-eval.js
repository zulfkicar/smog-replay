// How often the optional AI picks the right question type: classify() only (easy-ai.js), not the final answer.
// Run: serve the site (python serve.py), open http://127.0.0.1:8796/#ask, turn AI on, wait until it says it is on,
// then paste this file into the browser console. Results go to window.__eval (score, and the misses in out).
// Places and dates are found by easy-query.js exactly as the chat does; the chosen district is Lahore, day 4 Dec 2026.
(async () => {
  const ai = await import('/easy-ai.js'), q = await import('/easy-query.js'), dd = await import('/easy-data.js');
  const { byId } = await dd.districts();
  const CASES = [
    ['How bad was the air in Lahore on 4 Dec 2021?', 'day'],
    ['What was the average smog in Karachi in January 2025?', 'range'],
    ['How many smog days did Peshawar have in 2023?', 'range'],
    ['Which districts were worst on 10 January 2025?', 'rank', 'worst'],
    ['Which district had the cleanest air in June 2026?', 'rank', 'cleanest'],
    ['Compare Lahore and Karachi in December 2025', 'compare'],
    ['Was Islamabad cleaner than Rawalpindi last winter?', 'compare'],
    ['Which monitors were working in Multan on 15 Nov 2026?', 'monitors'],
    ['What was the chance of a smog day in Lahore on 5 Jan 2022?', 'chance'],
    ['Did the forecast get Lahore right on 20 November 2026?', 'forecast_check'],
    ['What is the capital of France?', 'none'],
    ['Write me a poem about rain', 'none'],
    ['How was the air today?', 'day'],
    ['Worst districts in Punjab in November 2025', 'rank', 'worst'],
    ['Was Faisalabad worse than Lahore on 1 Dec 2025?', 'compare'],
    ['How smoggy was Quetta in 2025?', 'range'],
    ['Which sensors are in Clifton?', 'monitors'],
    ['How polluted was Gujranwala on 3 February 2025?', 'day'],
    ['Which were the 5 most polluted districts in winter 2025?', 'rank', 'worst'],
    ['Is it safe to go jogging in Lahore on 4 Dec 2026?', 'day'],
    ['Tell me about Sialkot between 1 and 15 January 2026', 'range'],
    ['Who won the cricket match?', 'none'],
    ['4 دسمبر 2021 کو لاہور کی ہوا کیسی تھی؟', 'day'],
    ['جنوری 2025 میں کراچی میں اوسط سموگ کتنی تھی؟', 'range'],
    ['10 جنوری 2025 کو سب سے زیادہ آلودہ اضلاع کون سے تھے؟', 'rank', 'worst'],
    ['دسمبر 2025 میں لاہور اور کراچی کا موازنہ کریں', 'compare'],
    ['5 جنوری 2022 کو لاہور میں سموگ والے دن کا امکان کیا تھا؟', 'chance'],
    ['پاکستان کا دارالحکومت کیا ہے؟', 'none'],
    // knowledge questions (expected 'learn' once that type exists)
    ['What does PM2.5 mean?', 'learn'],
    ['What is a smog day?', 'learn'],
    ['Where does this data come from?', 'learn'],
    ['How accurate are the estimate maps?', 'learn'],
    ['What is the difference between measured and estimated values?', 'learn'],
    ['What does AQI 150 mean?', 'learn'],
    ['PM2.5 کیا ہے؟', 'learn'],
    ['یہ ڈیٹا کہاں سے آتا ہے؟', 'learn'],
  ];
  const day = '2026-12-04', cur = '044', out = [];
  window.__eval = { done: false, out };
  for (const [question, type, order] of CASES) {
    const lq = question.toLowerCase(), p = await q.placesIn(lq, cur), r = await q.periodIn(lq, day);
    const names = [...p.ids.map(id => byId.get(id)?.name), ...p.provinces.map(x => x + ' (province)')].filter(Boolean);
    const when = !r.named ? `none named (the chosen day is ${day})` : r.from === r.to ? `one day, ${r.from}` : `a period, ${r.from} to ${r.to}`;
    const plan = await ai.classify(question, `Places found: ${names.length ? names.join(', ') : 'none'}. Date found: ${when}.`, null);
    const ok = plan && plan.type === type && (!order || plan.order === order);
    out.push([ok ? 'OK' : 'BAD', question, plan ? plan.type + '/' + plan.order : 'null', type + (order ? '/' + order : '')]);
  }
  window.__eval.done = true;
  window.__eval.score = out.filter(r => r[0] === 'OK').length + '/' + out.length;
})();
