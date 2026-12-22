// Questions to queries, and the queries themselves. Plain code: the numbers in every answer come from here,
// never from a language model. Used by the chat with or without the optional in-browser AI.
import { archive, year, districts, placeNames, isKarachi, addDays } from './easy-data.js';
import { UR_MONTHS } from './easy-i18n.js';

export const SMOG_DAY = 75; // a daily average above Pakistan's 24-hour limit, µg/m³

// ---------- Places ----------
// Karachi neighbourhoods named instead of a district (only names that are Karachi's alone).
const AREAS = [['clifton', '150'], ['gulistan-e-johar', '146'], ['orangi', '147']];
// Urdu names of the larger districts, mapped to their English names.
const UR_PLACES = {
  'لاہور': 'lahore', 'کراچی': 'karachi', 'اسلام آباد': 'islamabad', 'پشاور': 'peshawar', 'راولپنڈی': 'rawalpindi',
  'فیصل آباد': 'faisalabad', 'ملتان': 'multan', 'کوئٹہ': 'quetta', 'گوجرانوالہ': 'gujranwala', 'سیالکوٹ': 'sialkot',
  'حیدرآباد': 'hyderabad', 'سکھر': 'sukkur', 'بہاولپور': 'bahawalpur', 'سرگودھا': 'sargodha', 'شیخوپورہ': 'sheikhupura',
  'قصور': 'kasur', 'ایبٹ آباد': 'abbottabad', 'مردان': 'mardan', 'گجرات': 'gujrat', 'ساہیوال': 'sahiwal',
  'رحیم یار خان': 'rahim yar khan', 'ڈیرہ غازی خان': 'dera ghazi khan', 'لاڑکانہ': 'larkana', 'گلگت': 'gilgit',
  'مظفرآباد': 'muzaffarabad', 'نارووال': 'narowal', 'جہلم': 'jhelum', 'اٹک': 'attock', 'بنوں': 'bannu', 'سوات': 'swat',
};
export const PROVINCES = {
  punjab: 'Punjab', sindh: 'Sindh', 'khyber pakhtunkhwa': 'Khyber Pakhtunkhwa', kpk: 'Khyber Pakhtunkhwa', kp: 'Khyber Pakhtunkhwa',
  balochistan: 'Balochistan', baluchistan: 'Balochistan', 'gilgit-baltistan': 'Gilgit-Baltistan', 'gilgit baltistan': 'Gilgit-Baltistan',
  'azad kashmir': 'Azad Jammu & Kashmir', ajk: 'Azad Jammu & Kashmir',
  'پنجاب': 'Punjab', 'سندھ': 'Sindh', 'خیبر پختونخوا': 'Khyber Pakhtunkhwa', 'بلوچستان': 'Balochistan', 'گلگت بلتستان': 'Gilgit-Baltistan', 'آزاد کشمیر': 'Azad Jammu & Kashmir',
};
const esc = s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const wordRe = name => new RegExp('(^|[^a-z\\u0600-\\u06ff])' + esc(name) + '([^a-z\\u0600-\\u06ff]|$)');

// Every district, Karachi neighbourhood and province named in `q` (lower-case), in the order they appear.
export async function placesIn(q, current) {
  const names = await placeNames(), byName = new Map(names);
  const all = [...names, ...AREAS, ...Object.entries(UR_PLACES).map(([u, en]) => [u, byName.get(en)]).filter(x => x[1])]
    .sort((a, b) => b[0].length - a[0].length);
  let rest = q;
  const found = [], provinces = [];
  // Provinces first, but not where a district has the same words ("Gilgit" stays a district).
  for (const [name, prov] of Object.entries(PROVINCES).sort((a, b) => b[0].length - a[0].length)) {
    const re = wordRe(name);
    const m = rest.match(re);
    if (m && !(name.startsWith('gilgit') && !rest.includes('baltistan'))) {
      provinces.push({ prov, at: m.index }); rest = rest.replace(re, '$1 $2');
    }
  }
  for (const [name, id] of all) {
    const re = wordRe(name);
    let m;
    while ((m = rest.match(re))) {
      const pick = name === 'karachi' && isKarachi(current) ? current : id; // "Karachi" is seven districts
      if (!found.some(f => f.id === pick)) found.push({ id: pick, at: m.index });
      rest = rest.replace(re, '$1 $2');
    }
  }
  return { ids: found.sort((a, b) => a.at - b.at).map(f => f.id), provinces: provinces.map(p => p.prov), rest };
}

// ---------- Dates and periods ----------
const MONTHS = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'];
const monthOf = w => { const i = MONTHS.indexOf((w || '').slice(0, 3)); return i >= 0 && /^[a-z]+$/.test(w) && (w.length === 3 || 'january february march april may june july august september october november december sept'.split(' ').includes(w)) ? i : UR_MONTHS.indexOf(w); };
const ymd = (y, m, d) => `${y}-${String(m + 1).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
const monthEnd = (y, m) => ymd(y, m, new Date(Date.UTC(y, m + 1, 0)).getUTCDate());
const winter = y => [ymd(y, 10, 1), monthEnd(y + 1, 1)]; // November to February
const W = '([a-z]+|[\\u0600-\\u06ff]+)';

// The day or period a question names: {from, to, named}. Without one, the chosen day (named: false).
export async function periodIn(q0, day) {
  const a = await archive();
  const clamp = (f, t) => ({ from: f < a.first ? a.first : f, to: t > a.last ? a.last : t, named: true });
  const Y = +day.slice(0, 4), M = +day.slice(5, 7) - 1;
  const q = q0.replace(/[,،]/g, ' '); // English and Urdu commas ("20 دسمبر، 2025", as the site writes dates)
  let m;
  if ((m = q.match(/\b(20\d\d-\d\d-\d\d)\b.*?\b(?:to|and|until|till|-)\s+(20\d\d-\d\d-\d\d)\b/))) return clamp(m[1], m[2]);
  if ((m = q.match(/\b(20\d\d-\d\d-\d\d)\b/))) return clamp(m[1], m[1]);
  // "between 1 and 15 january 2026", "from 3 to 9 dec 2025", "1-15 jan 2026"
  if ((m = q.match(new RegExp('(\\d{1,2})(?:st|nd|rd|th)?\\s*(?:and|to|until|till|-|سے)\\s*(\\d{1,2})(?:st|nd|rd|th)?\\s+(?:of\\s+)?' + W + '(?:\\s+(20\\d\\d))?', 'u'))) && monthOf(m[3]) >= 0) {
    const mi = monthOf(m[3]), y = +(m[4] || Y);
    return clamp(ymd(y, mi, +m[1]), ymd(y, mi, Math.min(+m[2], +monthEnd(y, mi).slice(8))));
  }
  // one day: "4 dec 2021", "dec 4 2021", "4 دسمبر 2021"
  for (const [k, re] of [new RegExp('(\\d{1,2})(?:st|nd|rd|th)?\\s+(?:of\\s+)?' + W + '(?:\\s+(20\\d\\d))?', 'u'),
    new RegExp(W + '\\s+(\\d{1,2})(?:st|nd|rd|th)?(?:\\s+(20\\d\\d))?(?![\\d])', 'u')].entries()) {
    const x = q.match(re); if (!x) continue;
    const [dd, ww] = k === 0 ? [x[1], x[2]] : [x[2], x[1]], mi = monthOf(ww);
    if (mi < 0 || +dd < 1 || +dd > 31) continue;
    const d = ymd(+(x[3] || Y), mi, +dd);
    return clamp(d, d);
  }
  // winters: "winter 2025", "winter of 2024-25", "2025 winter", "last winter", "this winter", "سردیوں 2025"
  if ((m = q.match(/\b(?:winter|smog season)\s+(?:of\s+)?(20\d\d)\b|\b(20\d\d)(?:\s*[-–/]\s*\d\d)?\s+(?:winter|smog season)\b|(?:سردی|سردیوں|سردیاں)\D{0,8}(20\d\d)|(20\d\d)\D{0,8}(?:سردی|سردیوں|سردیاں)/))) {
    return clamp(...winter(+(m[1] || m[2] || m[3] || m[4])));
  }
  if (/\b(last|previous|past)\s+winter\b|پچھلی سردی|پچھلی سردیوں/.test(q)) { const s = M >= 10 ? Y - 1 : Y - 1 - (M <= 1 ? 1 : 0); return clamp(...winter(s)); }
  if (/\bthis winter\b|اس سردی|ان سردیوں/.test(q)) { const s = M >= 10 ? Y : M <= 1 ? Y - 1 : Y - 1; return clamp(...winter(s)); }
  // a month: "january 2025", "in jan", "جنوری 2025"
  // (an English month counts with a year after it or "in/during/of/for" before it, so "may" alone is a verb)
  for (const x of q.matchAll(new RegExp('(?:\\b(in|during|of|for|over)\\s+)?' + W + '(?:\\s+(20\\d\\d))?', 'gu'))) {
    const mi = monthOf(x[2]); if (mi < 0) continue;
    if (/^[a-z]/.test(x[2]) && !x[1] && !x[3]) continue;
    const y = +(x[3] || Y);
    return clamp(ymd(y, mi, 1), monthEnd(y, mi));
  }
  // a year: "in 2023", "2023 میں"
  if ((m = q.match(/(?:^|\D)(20[12]\d)(?:\D|$)/))) return clamp(`${m[1]}-01-01`, `${m[1]}-12-31`);
  // relative to the chosen day
  if (/\b(today|that day|this day)\b|آج/.test(q)) return clamp(day, day);
  if (/\byesterday\b|the day before\b/.test(q)) { const d = addDays(day, -1); return clamp(d, d); }
  if ((m = q.match(/\b(?:last|past|previous)\s+(\d{1,3})\s+days\b/))) return clamp(addDays(day, -(+m[1] - 1)), day);
  if (/\b(last|past|previous)\s+week\b|\bweek before\b|پچھلے ہفتے/.test(q)) return clamp(addDays(day, -7), addDays(day, -1));
  if (/\b(last|previous)\s+month\b|پچھلے مہینے/.test(q)) { const y = M === 0 ? Y - 1 : Y, mi = (M + 11) % 12; return clamp(ymd(y, mi, 1), monthEnd(y, mi)); }
  if (/\bthis month\b|اس مہینے/.test(q)) return clamp(ymd(Y, M, 1), monthEnd(Y, M));
  if (/\b(last|previous)\s+year\b|پچھلے سال/.test(q)) return clamp(`${Y - 1}-01-01`, `${Y - 1}-12-31`);
  if (/\bthis year\b|اس سال/.test(q)) return clamp(`${Y}-01-01`, `${Y}-12-31`);
  return { from: day, to: day, named: false };
}

// ---------- Queries over a period ----------
const dayCount = (a, b) => Math.round((Date.parse(b) - Date.parse(a)) / 86400000) + 1;

// [{day, v, b}] for one district, every day of [from, to] that has a value.
export async function districtSeries(id, from, to) {
  const out = [];
  for (let y = +from.slice(0, 4); y <= +to.slice(0, 4); y++) {
    const a = await year(y).catch(() => null), r = a?.districts[id];
    if (!r) continue;
    for (let i = 0; i < r.v.length; i++) {
      if (r.v[i] == null) continue;
      const d = addDays(a.days[0], r.o + i);
      if (d >= from && d <= to) out.push({ day: d, v: r.v[i], b: r.b[i] });
    }
  }
  return out;
}

// Average, worst and cleanest day, smog days, and what the values rest on, for one district and period.
export async function rangeSummary(id, from, to) {
  const s = await districtSeries(id, from, to);
  const total = dayCount(from, to);
  if (!s.length) return { id, from, to, total, n: 0 };
  const basis = { m: 0, e: 0, f: 0, l: 0 };
  for (const x of s) basis[x.b] = (basis[x.b] || 0) + 1;
  const worst = s.reduce((p, x) => (x.v > p.v ? x : p)), best = s.reduce((p, x) => (x.v < p.v ? x : p));
  return { id, from, to, total, n: s.length, mean: s.reduce((t, x) => t + x.v, 0) / s.length,
    worst: { day: worst.day, v: worst.v }, best: { day: best.day, v: best.v }, smog: s.filter(x => x.v > SMOG_DAY).length, basis };
}

// Every district's average over the period, in one pass over each year file: Map id -> {mean, n}.
async function periodMeans(from, to) {
  const acc = new Map();
  for (let y = +from.slice(0, 4); y <= +to.slice(0, 4); y++) {
    const a = await year(y).catch(() => null); if (!a) continue;
    const f = dayCount(a.days[0], from) - 1, l = dayCount(a.days[0], to) - 1;
    for (const [id, r] of Object.entries(a.districts)) {
      const s = acc.get(id) || acc.set(id, { sum: 0, n: 0 }).get(id);
      for (let i = Math.max(0, f - r.o); i <= Math.min(r.v.length - 1, l - r.o); i++) if (r.v[i] != null) { s.sum += r.v[i]; s.n++; }
    }
  }
  return new Map([...acc].filter(([, s]) => s.n).map(([id, s]) => [id, { mean: s.sum / s.n, n: s.n }]));
}

// The districts with values on at least half the period's days, by their average, worst first.
async function periodOrder(from, to, province = null) {
  const [{ list }, means] = await Promise.all([districts(), periodMeans(from, to)]), half = Math.max(1, dayCount(from, to) / 2);
  return list.filter(d => (!province || d.province === province) && means.get(d.id)?.n >= half)
    .map(d => ({ d, mean: means.get(d.id).mean })).sort((x, y) => y.mean - x.mean);
}

// Districts by their average over the period (only those with values on at least half its days).
export async function rankPeriod(from, to, order = 'worst', province = null, n = 5) {
  const all = await periodOrder(from, to, province);
  if (order === 'cleanest') all.reverse();
  const rows = await Promise.all(all.slice(0, n).map(async x => ({ d: x.d, s: await rangeSummary(x.d.id, from, to) })));
  return { rows, considered: all.length };
}

// Where one district stands over the period, counting from the worst: {k, n}, or null if it is not ranked.
export async function rankOf(id, from, to) {
  const all = await periodOrder(from, to), i = all.findIndex(x => x.d.id === id);
  return i < 0 ? null : { k: i + 1, n: all.length };
}

export async function comparePeriod(ids, from, to) {
  const { byId } = await districts();
  return Promise.all(ids.map(async id => ({ d: byId.get(id), s: await rangeSummary(id, from, to) })));
}
