// Questions to queries, and the queries themselves. Plain code: the numbers in every answer come from here,
// never from a language model. Used by the chat with or without the optional in-browser AI.
import { archive, year, districts, placeNames, isKarachi, addDays } from './easy-data.js';
import { UR_MONTHS } from './easy-i18n.js';

export const SMOG_DAY = 75; // a daily average above Pakistan's 24-hour limit, µg/m³

// ---------- Places ----------
// Karachi neighbourhoods named instead of a district (only names that are Karachi's alone).
const AREAS = [['clifton', '150'], ['lyari', '150'], ['gulistan-e-johar', '146'], ['gulshan-e-iqbal', '146'],
  ['nazimabad', '149'], ['orangi', '147'], ['landhi', '154']];
// Short and older names people use, mapped to the district names.
const ALIASES = {
  'di khan': 'dera ismail khan', 'd.i. khan': 'dera ismail khan', 'd i khan': 'dera ismail khan',
  'dg khan': 'dera ghazi khan', 'd.g. khan': 'dera ghazi khan', 'd g khan': 'dera ghazi khan',
  'ry khan': 'rahim yar khan', 'pindi': 'rawalpindi', 'isb': 'islamabad', 'khi': 'karachi', 'lhr': 'lahore', 'pew': 'peshawar',
  'islam abad': 'islamabad', 'اسلام اباد': 'islamabad', 'اسلامآباد': 'islamabad', 'اسلاماباد': 'islamabad',
  'nawabshah': 'shaheed benazirabad', 'umerkot': 'umer kot', 'mirpurkhas': 'mirpur khas',
};
// Urdu names of the larger districts, mapped to their English names (the chat and the search box).
export const UR_PLACES = {
  'لاہور': 'lahore', 'کراچی': 'karachi', 'اسلام آباد': 'islamabad', 'پشاور': 'peshawar', 'راولپنڈی': 'rawalpindi',
  'فیصل آباد': 'faisalabad', 'ملتان': 'multan', 'کوئٹہ': 'quetta', 'گوجرانوالہ': 'gujranwala', 'سیالکوٹ': 'sialkot',
  'حیدرآباد': 'hyderabad', 'سکھر': 'sukkur', 'بہاولپور': 'bahawalpur', 'سرگودھا': 'sargodha', 'شیخوپورہ': 'sheikhupura',
  'قصور': 'kasur', 'ایبٹ آباد': 'abbottabad', 'مردان': 'mardan', 'گجرات': 'gujrat', 'ساہیوال': 'sahiwal',
  'رحیم یار خان': 'rahim yar khan', 'ڈیرہ غازی خان': 'dera ghazi khan', 'لاڑکانہ': 'larkana', 'گلگت': 'gilgit',
  'مظفرآباد': 'muzaffarabad', 'نارووال': 'narowal', 'جہلم': 'jhelum', 'اٹک': 'attock', 'بنوں': 'bannu', 'سوات': 'swat',
  'اوکاڑہ': 'okara', 'چکوال': 'chakwal', 'خانیوال': 'khanewal', 'وہاڑی': 'vehari', 'پاکپتن': 'pakpattan', 'بھکر': 'bhakkar',
  'میانوالی': 'mianwali', 'خوشاب': 'khushab', 'جھنگ': 'jhang', 'چنیوٹ': 'chiniot', 'حافظ آباد': 'hafizabad',
  'ننکانہ صاحب': 'nankana sahib', 'مظفر گڑھ': 'muzaffargarh', 'لیہ': 'layyah', 'راجن پور': 'rajanpur', 'لودھراں': 'lodhran',
  'بہاولنگر': 'bahawalnagar', 'منڈی بہاؤالدین': 'mandi bahauddin', 'ٹوبہ ٹیک سنگھ': 'toba tek singh',
  'نوشہرہ': 'nowshera', 'صوابی': 'swabi', 'چارسدہ': 'charsadda', 'کوہاٹ': 'kohat', 'مانسہرہ': 'mansehra', 'ہری پور': 'haripur',
  'ڈیرہ اسماعیل خان': 'dera ismail khan', 'دادو': 'dadu', 'بدین': 'badin', 'ٹھٹہ': 'thatta', 'خیرپور': 'khairpur',
  'گھوٹکی': 'ghotki', 'جیکب آباد': 'jacobabad', 'شکارپور': 'shikarpur', 'سانگھڑ': 'sanghar', 'میرپور خاص': 'mirpur khas',
  'گوادر': 'gwadar', 'خضدار': 'khuzdar', 'سبی': 'sibi', 'ژوب': 'zhob', 'چمن': 'chaman', 'سکردو': 'skardu', 'ہنزہ': 'hunza',
  'میرپور': 'mirpur', 'کوٹلی': 'kotli', 'کورنگی': 'korangi', 'ملیر': 'malir', 'کیماڑی': 'keamari',
};
export const PROVINCES = {
  punjab: 'Punjab', sindh: 'Sindh', 'khyber pakhtunkhwa': 'Khyber Pakhtunkhwa', kpk: 'Khyber Pakhtunkhwa', kp: 'Khyber Pakhtunkhwa',
  balochistan: 'Balochistan', baluchistan: 'Balochistan', 'gilgit-baltistan': 'Gilgit-Baltistan', 'gilgit baltistan': 'Gilgit-Baltistan',
  'azad kashmir': 'Azad Jammu & Kashmir', ajk: 'Azad Jammu & Kashmir',
  'پنجاب': 'Punjab', 'سندھ': 'Sindh', 'خیبر پختونخوا': 'Khyber Pakhtunkhwa', 'بلوچستان': 'Balochistan', 'گلگت بلتستان': 'Gilgit-Baltistan', 'آزاد کشمیر': 'Azad Jammu & Kashmir',
};
const esc = s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const wordRe = name => new RegExp('(^|[^\\p{L}])' + esc(name) + '([^\\p{L}]|$)', 'u');

// Urdu keyboards differ in letter forms, vowel marks and digits. Keep the original question for display.
function normalize(q) {
  return q.normalize('NFKC').toLowerCase().replace(/ك/g, 'ک').replace(/ي/g, 'ی').replace(/ه/g, 'ہ')
    .replace(/[\u0640\u064b-\u0652\u200c-\u200f]/g, '').replace(/[۰-۹٠-٩]/g, d => d.charCodeAt(0) & 15)
    .replace(/\b(?:tomm?orr?ow?s?|tomrrow|tmrw?|tmro|tmw)\b/g, 'tomorrow').replace(/\s+/g, ' ').trim();
}

// Every district, Karachi neighbourhood and province named in `q` (lower-case), in the order they appear.
export async function placesIn(q, current) {
  const names = await placeNames(), byName = new Map(names);
  const all = [...names, ...AREAS, ...Object.entries({ ...UR_PLACES, ...ALIASES }).map(([u, en]) => [u, byName.get(en)]).filter(x => x[1])]
    .sort((a, b) => b[0].length - a[0].length);
  let rest = normalize(q);
  const found = [], provinces = [];
  let karachi = false; // the city was named, not one of its districts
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
      const city = ['karachi', 'khi', 'کراچی'].includes(name);
      if (city) karachi = true;
      const pick = city && isKarachi(current) ? current : id; // "Karachi" is seven districts
      if (!found.some(f => f.id === pick)) found.push({ id: pick, at: m.index });
      rest = rest.replace(re, '$1 $2');
    }
  }
  return { ids: found.sort((a, b) => a.at - b.at).map(f => f.id), provinces: provinces.map(p => p.prov), rest, karachi };
}

// ---------- Places the archive does not have ----------
// "How was Paris on 4 Dec?" must not be answered with the district that happens to be selected. `rest` is the
// question with every known place removed; a word left where a place belongs is returned, with the nearest
// district name when it looks like a misspelling.
const NOT_PLACES = new Set(('a an the it its this that these those there here my our your his her their me you we us i he she they all any each every some most more ' +
  'today yesterday tomorrow kal now then ever last next past previous first second week weeks month months year years day days date time times ' +
  'chance chances odds probability likelihood risk smoggy ' +
  'winter winters summer spring autumn fall season seasons smog air pollution aqi pm pm2 pollutants level levels quality weather data archive site map maps forecast forecasts ' +
  'morning afternoon evening night noon midnight hour hours bad good safe clean dirty worse worst best high low average general total terms urdu english ' +
  'pakistan country district districts city cities town area areas place places region province provinces monitor monitors sensor sensors ' +
  'and or on in at of for from to with than during between over under before after since until about compared compare versus vs was were is are be do did does ' +
  'how what when where why who which many much often long far accurate reliable right wrong outside outdoors indoors going not no yes please same different usual normal expected before ' +
  'january february march april may june july august september october november december jan feb mar apr jun jul aug sep sept oct nov dec').split(' '));
const nearWord = (a, b) => { // edit distance, for spelling suggestions
  let row = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i++) {
    const next = [i];
    for (let j = 1; j <= b.length; j++) next[j] = Math.min(next[j - 1] + 1, row[j] + 1, row[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    row = next;
  }
  return row[b.length];
};
export async function unknownPlace(rest, comparing = false) {
  const spots = [/\b(?:in|at|near|around)\s+([a-z][a-z' -]*)/g, /^(?:how|what)\s+(?:was|is|were|are|about)\s+([a-z][a-z' -]*)/g, /^and\s+([a-z][a-z' -]*)/g];
  if (comparing) spots.push(/\b(?:and|with|vs|versus|than|to|compare)\s+(?=([a-z][a-z' -]*))/g);
  for (const re of spots) for (const m of rest.matchAll(re)) {
    const words = [];
    for (const w of m[1].split(/\s+/)) { if (!w || NOT_PLACES.has(w.replace(/'s$/, '')) || words.length === 3) break; words.push(w); }
    const name = words.join(' ').replace(/'s$/, '');
    if (name.length < 3) continue;
    const best = (await placeNames()).map(([n]) => [n, nearWord(name, n)]).sort((a, b) => a[1] - b[1])[0];
    return { name, like: best && best[1] <= (name.length < 6 ? 1 : 2) ? best[0] : null };
  }
  return null;
}

// ---------- Dates and periods ----------
const MONTHS = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'];
const monthOf = w => { const i = MONTHS.indexOf((w || '').slice(0, 3)); return i >= 0 && /^[a-z]+$/.test(w) && (w.length === 3 || 'january february march april may june july august september october november december sept'.split(' ').includes(w)) ? i : UR_MONTHS.indexOf(w); };
const ymd = (y, m, d) => `${y}-${String(m + 1).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
const realDay = (y, m, d) => m >= 0 && m < 12 && d >= 1 && d <= new Date(Date.UTC(y, m + 1, 0)).getUTCDate();
const monthEnd = (y, m) => ymd(y, m, new Date(Date.UTC(y, m + 1, 0)).getUTCDate());
const winter = y => [ymd(y, 10, 1), monthEnd(y + 1, 1)]; // November to February
const W = '([a-z]+|[\\u0600-\\u06ff]+)';

// کل can mean yesterday or tomorrow. Past tense wins even in a question about a probability.
function relativeDay(q) {
  const past = /\byesterday\b|the day before\b|گزشتہ روز|پچھلے دن/.test(q);
  const future = /\btomorrow\b|\bnext day\b|اگلے (?:دن|روز)|آئندہ روز/.test(q);
  if ((past && future) || /\bday after tomorrow\b/.test(q)) return 'unclear';
  if (past) return 'past';
  if (future) return 'future';
  if (!wordRe('کل').test(q) && !/\bkal\b/.test(q)) return null;
  if (/آج کل/.test(q)) return null;
  if (/تھ[اےی]|گزرا|گزرے|گزشتہ|\b(was|were|did|tha|thi|thay|thee)\b/.test(q)) return 'past';
  // رہے گی is future, but رہی on its own describes yesterday.
  if (/ہو *گ[ایے]|[ےی] *گ[ایے]|(?:آنے|ہونے) وال|\b(will|ho *g[aiy])\b/.test(q)) return 'future';
  if (/ہوئی|رہ[ایے]|گئی|گیا|کیا ہوا[؟?]?$|\bhui\b/.test(q)) return 'past';
  if (/ہو *سکت|امکان|چانس|فیصد|خدشہ|خطرہ|متوقع|پیش(?:ی?ن)? *گوئی|[%٪]|\b(chances?|probability|odds|likely|forecast|imkaa?n)\b/.test(q)) return 'future';
  return 'unclear';
}

// For tomorrow, from/to name the requested calendar day, even at the end of the
// archive. Only the issue date can be used to look up a probability.
export function tomorrowFrom(issue) {
  const target = addDays(issue, 1);
  return { from: target, to: target, named: true, issue };
}

export async function periodIn(q0, day) {
  const q = normalize(q0).replace(/[,،]/g, ' ');
  const a = await archive(), parsed = parsePeriod(q, day, a);
  const relative = relativeDay(q);
  if (parsed.problem === 'invalid') return parsed;
  if (relative === 'future') {
    const tomorrow = tomorrowFrom(day);
    if (parsed.named && (parsed.from !== parsed.to || ![day, tomorrow.from].includes(parsed.from)))
      return { ...parsed, problem: 'unclear' };
    return tomorrow;
  }
  if (parsed.named) return parsed;
  if (relative === 'unclear') return { ...parsed, named: true, problem: 'unclear' };
  if (relative === 'past') {
    const date = addDays(day, -1);
    return { from: date, to: date, named: true, ...(date < a.first ? { problem: 'outside' } : {}) };
  }
  return parsed;
}

function parsePeriod(q, day, a) {
  // problem: 'outside' (nothing of it is in the archive) or 'invalid' (31 February): the chat says so.
  const clamp = (f0, t0) => {
    const [f, t] = f0 <= t0 ? [f0, t0] : [t0, f0];
    if (t < a.first || f > a.last) return { from: f, to: t, named: true, problem: 'outside' };
    return { from: f < a.first ? a.first : f, to: t > a.last ? a.last : t, named: true };
  };
  const invalid = { from: day, to: day, named: true, problem: 'invalid' };
  const isoDay = s => realDay(+s.slice(0, 4), +s.slice(5, 7) - 1, +s.slice(8));
  const Y = +day.slice(0, 4), M = +day.slice(5, 7) - 1;
  let m;
  if ((m = q.match(/\b(20\d\d-\d\d-\d\d)\b.*?\b(?:to|and|until|till|-)\s+(20\d\d-\d\d-\d\d)\b/))) return isoDay(m[1]) && isoDay(m[2]) ? clamp(m[1], m[2]) : invalid;
  if ((m = q.match(/\b(20\d\d-\d\d-\d\d)\b/))) return isoDay(m[1]) ? clamp(m[1], m[1]) : invalid;
  // "4/12/2025": day first, as dates are written in Pakistan; month first only when the other way is impossible.
  if ((m = q.match(/(?:^|\D)(\d{1,2})[/.-](\d{1,2})[/.-](20\d\d)(?!\d)/))) {
    let [dd, mm] = [+m[1], +m[2]]; const y = +m[3];
    if (mm > 12 && dd <= 12) [dd, mm] = [mm, dd];
    if (!realDay(y, mm - 1, dd)) return invalid;
    return clamp(ymd(y, mm - 1, dd), ymd(y, mm - 1, dd));
  }
  // "25 nov to 5 dec 2025", "between 25 nov and 5 dec 2025", "nov 25 to dec 5 2025"
  const D = '(\\d{1,2})(?:st|nd|rd|th)?', YR = '(?:\\s+(20\\d\\d))?', TO = '\\s*(to|until|till|through|and|-|–|سے)\\s*';
  for (const [k, re] of [new RegExp(D + '\\s+(?:of\\s+)?' + W + YR + TO + D + '\\s+(?:of\\s+)?' + W + YR, 'u'),
    new RegExp(W + '\\s+' + D + YR + TO + W + '\\s+' + D + YR, 'u')].entries()) {
    const x = q.match(re); if (!x) continue;
    const [d1, w1, d2, w2] = k === 0 ? [x[1], x[2], x[5], x[6]] : [x[2], x[1], x[6], x[5]], m1 = monthOf(w1), m2 = monthOf(w2);
    if (m1 < 0 || m2 < 0 || (x[4] === 'and' && !/\bbetween\b/.test(q))) continue;
    const y2 = +(x[7] || (x[3] ? +x[3] + (m1 > m2 ? 1 : 0) : Y)), y1 = +(x[3] || (m1 > m2 ? y2 - 1 : y2));
    if (!realDay(y1, m1, +d1) || !realDay(y2, m2, +d2)) return invalid;
    return clamp(ymd(y1, m1, +d1), ymd(y2, m2, +d2));
  }
  // "between 1 and 15 january 2026", "from 3 to 9 dec 2025", "1-15 jan 2026"
  if ((m = q.match(new RegExp('(\\d{1,2})(?:st|nd|rd|th)?\\s*(?:and|to|until|till|-|سے)\\s*(\\d{1,2})(?:st|nd|rd|th)?\\s+(?:of\\s+)?' + W + '(?:\\s+(20\\d\\d))?', 'u'))) && monthOf(m[3]) >= 0) {
    const mi = monthOf(m[3]), y = +(m[4] || Y);
    if (!realDay(y, mi, +m[1])) return invalid;
    return clamp(ymd(y, mi, +m[1]), ymd(y, mi, Math.min(+m[2], +monthEnd(y, mi).slice(8))));
  }
  // One day: skip non-dates like "72 hours" before "4 dec 2021" or "4 دسمبر 2021".
  for (const [k, re] of [new RegExp(D + '\\s+(?:of\\s+)?' + W + YR, 'gu'),
    new RegExp(W + '\\s+' + D + YR + '(?!\\d)', 'gu')].entries()) for (const x of q.matchAll(re)) {
    const [dd, ww] = k === 0 ? [x[1], x[2]] : [x[2], x[1]], mi = monthOf(ww);
    if (mi < 0) continue;
    if (!realDay(+(x[3] || Y), mi, +dd)) return invalid;
    const d = ymd(+(x[3] || Y), mi, +dd);
    return clamp(d, d);
  }
  // winters: "winter 2025", "winter of 2024-25", "2025 winter", "last winter", "this winter", "سردیوں 2025"
  if ((m = q.match(/\b(?:winter|smog season)\s+(?:of\s+)?(20\d\d)\b|\b(20\d\d)(?:\s*[-–/]\s*\d\d)?\s+(?:winter|smog season)\b|(?:سردی|سردیوں|سردیاں)\D{0,8}(20\d\d)|(20\d\d)\D{0,8}(?:سردی|سردیوں|سردیاں)/))) {
    return clamp(...winter(+(m[1] || m[2] || m[3] || m[4])));
  }
  if (/\b(last|previous|past)\s+winter\b|پچھلی سردی|پچھلی سردیوں/.test(q)) { const s = M >= 10 ? Y - 1 : Y - 1 - (M <= 1 ? 1 : 0); return clamp(...winter(s)); }
  if (/\bthis winter\b|اس سردی|ان سردیوں/.test(q)) { const s = M >= 10 ? Y : M <= 1 ? Y - 1 : Y - 1; return clamp(...winter(s)); }
  // several months: "january to march 2025", "between november 2024 and february 2025"
  for (const x of q.matchAll(new RegExp(W + YR + TO + W + YR, 'gu'))) {
    const m1 = monthOf(x[1]), m2 = monthOf(x[4]);
    if (m1 < 0 || m2 < 0 || (x[3] === 'and' && !/\bbetween\b/.test(q))) continue;
    const y2 = +(x[5] || (x[2] ? +x[2] + (m1 > m2 ? 1 : 0) : Y)), y1 = +(x[2] || (m1 > m2 ? y2 - 1 : y2));
    return clamp(ymd(y1, m1, 1), monthEnd(y2, m2));
  }
  // several years: "2023 to 2025"
  if ((m = q.match(/(?:^|\D)(20[12]\d)\s*(to|until|till|through|and|-|–|سے)\s*(20[12]\d)(?:\D|$)/)) && (m[2] !== 'and' || /\bbetween\b/.test(q)))
    return clamp(`${m[1]}-01-01`, `${m[3]}-12-31`);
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
  // the whole archive
  if (/\b(ever|all[- ]time|on record|since 2018|all years|every year)\b/.test(q)) return clamp(a.first, a.last);
  // relative to the chosen day
  if (/\b(today|that day|this day)\b|آج/.test(q)) return clamp(day, day);
  if ((m = q.match(/\b(?:last|past|previous)\s+(\d{1,3})\s+(day|week|month)s?\b/)))
    return clamp(addDays(day, -(+m[1] * { day: 1, week: 7, month: 30 }[m[2]] - 1)), day);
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

// The month with the highest average (months with at least 15 days of data), for longer periods.
function worstMonth(s) {
  const by = new Map();
  for (const x of s) { const k = x.day.slice(0, 7), a = by.get(k) || by.set(k, { sum: 0, n: 0 }).get(k); a.sum += x.v; a.n++; }
  const ms = [...by].filter(([, a]) => a.n >= 15).map(([k, a]) => ({ day: k + '-01', v: a.sum / a.n }));
  return ms.length < 3 ? null : ms.reduce((p, x) => (x.v > p.v ? x : p));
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
    worstMonth: worstMonth(s), worst: { day: worst.day, v: worst.v }, best: { day: best.day, v: best.v }, smog: s.filter(x => x.v > SMOG_DAY).length, basis };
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
