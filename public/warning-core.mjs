// Pure scoring for the frozen 24-hour reference replay. No district means enter the rule.
export const cities = ['Lahore', 'Karachi', 'Islamabad', 'Peshawar'];

export function decode(series) {
  const rows = [], seen = new Set();
  for (const [{ city, n }, records] of series) {
    const name = cities.find(c => c.toLowerCase() === city);
    if (!name || !Array.isArray(records) || records.length !== n) throw Error('Invalid series');
    for (const r of records) {
      const key = name + '-' + r.date;
      if (seen.has(key) || !/^202[1-5]-\d\d-\d\d$/.test(r.date) ||
          new Date(r.date).toISOString().slice(0, 10) !== r.date ||
          typeof r.estimated !== 'boolean') throw Error('Invalid or duplicate issue');
      seen.add(key);
      if (r.estimated || r.mean === null) continue;
      if (![r.p, r.past, r.mean].every(Number.isFinite) || r.p < 0 || r.p > 1 ||
          typeof r.input_estimated !== 'boolean') throw Error('Invalid probability, input or target');
      rows.push({ key, city: name, date: r.date, p: r.p, past: r.past, mean: r.mean,
        filled: r.input_estimated, high: r.past > 75, event: r.mean > 75 });
    }
  }
  return rows.sort((a, b) => a.date.localeCompare(b.date) || a.city.localeCompare(b.city));
}

export function outcome(row, cutoff) {
  if (row.p >= cutoff) return row.event ? (row.high ? 'kept' : 'caught') : 'false';
  return row.event ? (row.high ? 'lost' : 'missed') : 'quiet';
}

// Descend through distinct scores, moving all equal probabilities at once.
export function compare(rows) {
  if (!rows.length) throw Error('Empty sample');
  const ranked = [...rows].sort((a, b) => b.p - a.p);
  const curve = [];
  let fresh = 0, ongoing = 0, falseLow = 0, falseHigh = 0;
  for (let i = 0; i < ranked.length; i++) {
    const { p, high, event } = ranked[i];
    if (event) high ? ongoing++ : fresh++;
    else high ? falseHigh++ : falseLow++;
    if (p !== ranked[i + 1]?.p) curve.push({ p, fresh, ongoing, falseLow, falseHigh, alarms: falseLow + falseHigh });
  }
  // Persistence calls every prior-high row. Its false alarms are the high-to-low transitions.
  const matches = curve.filter(pt => pt.alarms === falseHigh);
  return { curve, fresh, ongoing, budget: falseHigh, matches };
}

export function counts(curve, cutoff) {
  return curve.findLast(pt => pt.p >= cutoff) ??
    { fresh: 0, ongoing: 0, alarms: 0, falseLow: 0, falseHigh: 0 };
}
