// Data layer for the research archive (Districts view, Data view and the chat).
// The year files supply daily values. The frozen alert library adds prior PM means.
// There is no "now": every number belongs to a chosen day inside the archive.
import { t, LOCALE, levelText, iso } from './easy-i18n.js';

const cache = new Map();
export const load = path => {
  if (!cache.has(path)) cache.set(path, fetch(path).then(r => {
    if (!r.ok) throw Error(r.status + ' ' + path);
    return r.json();
  }).catch(error => {
    // Allow a later visit to recover after a transient archive read failure.
    cache.delete(path);
    throw error;
  }));
  return cache.get(path);
};
const mean = a => a.reduce((x, y) => x + y, 0) / a.length;

// ---------- Levels and AQI (US EPA 24-hour PM2.5, 2024) ----------
export const LEVELS = [
  { key: 'good', word: 'Good', max: 9, aqi: [0, 50], bg: '#3fae5a', fg: '#111',
    line: 'The air was clean.', advice: ['Fine to be outside.'] },
  { key: 'moderate', word: 'Moderate', max: 35.4, aqi: [51, 100], bg: '#f2d23c', fg: '#111',
    line: 'The air was acceptable for most people.',
    advice: ['Fine for most people.', 'Unusually sensitive people should take it easy outdoors.'] },
  { key: 'sensitive', word: 'Unhealthy for some', max: 55.4, aqi: [101, 150], bg: '#f39a33', fg: '#111',
    line: 'Some smog. Sensitive people may have felt it.',
    advice: ['Children, older people and anyone with heart or lung problems should cut down long or heavy outdoor activity.'] },
  { key: 'unhealthy', word: 'Unhealthy', max: 125.4, aqi: [151, 200], bg: '#d93a2b', fg: '#fff',
    line: 'Smoggy. Everyone may have started to feel it.',
    advice: ['Cut down long or heavy outdoor activity.', 'Children, older people and people with heart or lung problems should avoid it.', 'Wear a well-fitted N95/KN95 mask outside.'] },
  { key: 'very', word: 'Very unhealthy', max: 225.4, aqi: [201, 300], bg: '#8e3f97', fg: '#fff',
    line: 'Thick smog. A health risk for everyone.',
    advice: ['Avoid outdoor exercise.', 'Wear a well-fitted N95/KN95 mask outside.', 'Keep windows and doors closed.'] },
  { key: 'hazardous', word: 'Hazardous', max: Infinity, aqi: [301, 500], bg: '#7e0023', fg: '#fff',
    line: 'Severe smog. A serious health risk for everyone.',
    advice: ['Stay indoors with windows closed.', 'Wear a well-fitted N95/KN95 mask if you must go out.', 'Everyone should avoid outdoor activity.'] },
];
for (const l of LEVELS) Object.assign(l, levelText(l.key) || {});
// EPA truncates PM2.5 to 0.1 µg/m³ first; the level word and the AQI both come from that one value.
const trunc = v => Math.floor(v * 10 + 1e-9) / 10;
export const level = v => LEVELS.find(l => trunc(v) <= l.max) ?? LEVELS.at(-1);
const AQI_LO = [0, 9.1, 35.5, 55.5, 125.5, 225.5], AQI_HI = [9, 35.4, 55.4, 125.4, 225.4, 325.4];
export function aqi(v) {
  const c = trunc(v);
  if (c > 325.4) return '500+';
  const i = AQI_HI.findIndex(hi => c <= hi), [ilo, ihi] = LEVELS[i].aqi;
  return String(Math.round((ihi - ilo) / (AQI_HI[i] - AQI_LO[i]) * (Math.max(c, AQI_LO[i]) - AQI_LO[i]) + ilo));
}
export const WHO_DAILY = 15; // WHO 2021 24-hour PM2.5 guideline, µg/m³
export const whoLine = v => v <= WHO_DAILY ? t('who.within')
  : t('who.times', { x: v / WHO_DAILY < 3 ? (v / WHO_DAILY).toFixed(1) : Math.round(v / WHO_DAILY) });
export const levelAqi = v => level(v).word + ' · ' + iso('AQI ' + aqi(v));

// ---------- Dates (Pakistan time) ----------
const TZ = 'Asia/Karachi';
export const pktDay = x =>
  new Intl.DateTimeFormat('en-CA', { timeZone: TZ, year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date(x));
export const addDays = (day, n) => {
  const d = new Date(day + 'T12:00:00+05:00'); d.setUTCDate(d.getUTCDate() + n); return pktDay(d);
};
const noon = day => new Date(day + 'T12:00:00+05:00');
export const dayName = (day, style = 'short') =>
  new Intl.DateTimeFormat(LOCALE, { timeZone: TZ, weekday: style, day: 'numeric', month: 'short', year: 'numeric' }).format(noon(day));
export const shortDay = day =>
  new Intl.DateTimeFormat(LOCALE, { timeZone: TZ, day: 'numeric', month: 'short', year: 'numeric' }).format(noon(day));
export const monthName = day =>
  new Intl.DateTimeFormat(LOCALE, { timeZone: TZ, month: 'long', year: 'numeric' }).format(noon(day));
export const hourLabel = x =>
  iso(new Intl.DateTimeFormat(LOCALE, { timeZone: TZ, hour: 'numeric', hour12: true }).format(new Date(x)));
const dayDiff = (a, b) => Math.round((Date.parse(b + 'T00:00:00Z') - Date.parse(a + 'T00:00:00Z')) / 86400000);

// ---------- The archive: an index plus one file per year ----------
let archP;
export const archive = () => archP ??= load('full/archive.json');
export const year = y => load(`full/archive-${y}.json`);
export const inArchive = async day => { const a = await archive(); return day >= a.first && day <= a.last; };
const pickAt = (rec, a, day) => { if (!rec) return -1; const j = dayDiff(a.days[0], day) - rec.o; return j >= 0 && j < rec.v.length ? j : -1; };

// One value per district and day: measured where the district has monitors with a full day, else the model
// (the model only exists for the detailed period). basis: 'm' measured, 'e' model estimate, 'f' forecast.
export async function districtDay(id, day) {
  if (!(await inArchive(day))) return null;
  const a = await year(day.slice(0, 4)), r = a.districts[id], j = pickAt(r, a, day);
  if (j < 0 || r.v[j] == null) return null;
  return { v: r.v[j], basis: r.b[j] === '-' ? null : r.b[j], m: r.m[j], n: r.n[j], x: r.x[j], modelBasis: a.model_basis[day] ?? null };
}
export async function dayValues(day) { // Map id -> value (the map, rankings)
  const out = new Map(); if (!(await inArchive(day))) return out;
  const a = await year(day.slice(0, 4));
  for (const [id, r] of Object.entries(a.districts)) { const j = pickAt(r, a, day); out.set(id, j < 0 ? null : r.v[j]); }
  return out;
}
const monthDays = day => { const out = []; for (let d = day.slice(0, 8) + '01'; d.slice(0, 7) === day.slice(0, 7); d = addDays(d, 1)) out.push(d); return out; };
export async function districtMonth(id, day) { // [{day, v, basis}] for the calendar month of `day`
  const a = await year(day.slice(0, 4)).catch(() => null), r = a?.districts[id];
  return monthDays(day).map(d => { const j = a ? pickAt(r, a, d) : -1; return { day: d, v: j < 0 ? null : r.v[j], basis: j < 0 ? null : r.b[j] }; });
}

// ---------- Monitors ----------
// [{id, name, city, district, lat, lon, net, v}] for one day; v only for monitors with a full day.
export async function monitorsOn(day, filter = () => true) {
  const idx = await archive(), a = (await inArchive(day)) ? await year(day.slice(0, 4)) : null;
  return Object.entries(idx.stations).map(([id, s]) => {
    const j = a ? pickAt(a.stations[id], a, day) : -1;
    return { id, name: s.n, city: s.c, district: s.d, lat: s.la, lon: s.lo, net: s.net, approx: s.approx, v: j < 0 ? null : a.stations[id].v[j] };
  }).filter(filter);
}
export async function monitorDay(id, day) {
  if (!(await inArchive(day))) return null;
  const a = await year(day.slice(0, 4)), j = pickAt(a.stations[id], a, day);
  return j < 0 ? null : a.stations[id].v[j];
}
export async function monitorMonth(id, day) {
  const a = await year(day.slice(0, 4)).catch(() => null), r = a?.stations[id];
  return monthDays(day).map(d => { const j = a ? pickAt(r, a, d) : -1; return { day: d, v: j < 0 ? null : r.v[j] }; });
}
// The nearest day with data before (dir -1) or after (dir 1) `day`, for a district or a monitor.
export async function nextDataDay(kind, id, day, dir) {
  const idx = await archive();
  const years = (kind === 'monitor' ? idx.stations[id]?.y : idx.district_years[id]) || [];
  for (const y of dir > 0 ? years.filter(y => y >= +day.slice(0, 4)) : years.filter(y => y <= +day.slice(0, 4)).reverse()) {
    const a = await year(y), r = kind === 'monitor' ? a.stations[id] : a.districts[id];
    if (!r) continue;
    const at = i => addDays(a.days[0], r.o + i);
    const ok = i => r.v[i] != null;
    if (dir > 0) { for (let i = 0; i < r.v.length; i++) if (ok(i) && at(i) > day) return at(i); }
    else { for (let i = r.v.length - 1; i >= 0; i--) if (ok(i) && at(i) < day) return at(i); }
  }
  return null;
}
// The day's 3-hourly readings for one monitor (detailed period only; raw/ok QC only).
export async function monitorReadings(id, day) {
  const idx = await archive(); if (day < idx.detailed_from) return [];
  let obs; try { obs = await load(`full/observations/${day}.json`); } catch { return []; }
  return Object.keys(obs).sort().map(time => ({ time, r: obs[time][id] }))
    .filter(x => Array.isArray(x.r) && Number.isFinite(x.r[0]) && ['raw', 'ok'].includes(String(x.r[1]).toLowerCase()))
    .map(x => ({ time: x.time, v: x.r[0] }));
}

// ---------- Past smog-day chances ----------
// For a city and the morning it was issued: {24: [p, smogDay, mean, source], 72: [...]}.
// source 'paper': the paper's model, past-only replay (held out), outcome on the US embassy/consulate monitor.
// source 'live': the experimental low-cost model, tuning period (in-sample), outcome on low-cost sensors.
export async function pastChance(city, day) {
  if (!(await inArchive(day))) return null;
  const c = (await year(day.slice(0, 4))).chance?.[city];
  if (!c) return null;
  const got = Object.fromEntries(Object.entries(c).map(([h, byDay]) => [h, byDay[day]]).filter(([, x]) => x));
  return Object.keys(got).length ? got : null;
}
export const chanceWord = p => t('chanceWords')[[.2, .5, .8, 1.01].findIndex(hi => p < hi)];
export const pct = p => p < .01 ? t('pct.under1') : p > .99 ? t('pct.over99')
  : p < .5 && p >= .495 ? '<50%' : Math.round(p * 100) + '%';

// The year files omit the predictor. Match the same issue, never the previous
// district day or the preceding forecast (which has a different time window).
async function priorWindow(city, day) {
  const dir = 'full/alert-library/';
  const { series } = await load(dir + 'index.json');
  for (const s of series) {
    if (s.horizon !== 24 || s.city !== city.toLowerCase()) continue;
    const row = (await load(dir + s.file)).find(r => r.date === day);
    if (Number.isFinite(row?.past)) return row;
  }
}

// The year files store the issue day, not timestamps. The archive issues at
// 08:00 PKT; the last of the 24 hourly intervals starts at t+h (docs/DATA.md).
const issueTime = day => Date.parse(day + 'T08:00:00+05:00');
const clock = new Intl.DateTimeFormat(LOCALE, { timeZone: TZ, hour: '2-digit', minute: '2-digit', hourCycle: 'h23' });
const forecastTime = instant => {
  const time = clock.format(instant);
  return t('chance.time', { time, hour: parseInt(time, 10) });
};
export const issueHour = day => forecastTime(issueTime(day));
export function chancePeriod(day, horizon = 24) {
  const hour = 3600000, end = issueTime(day) + (Number(horizon) + 1) * hour, start = end - 24 * hour;
  const year = pktDay(end).slice(0, 4) === day.slice(0, 4) ? undefined : 'numeric';
  const date = new Intl.DateTimeFormat(LOCALE, { timeZone: TZ, day: 'numeric', month: 'short', year });
  const label = instant => date.format(instant) + ' ' + forecastTime(instant);
  return t('chance.window', { from: label(start), to: label(end) });
}

export function chanceSource(city, day, source) {
  const paper = source === 'paper';
  const scope = t(!paper ? 'chance.sensors' : city === 'Islamabad' ? 'chance.embassy' : 'chance.consulate', { city: iso(city) });
  // The only forward issues in this fixed archive are Karachi and Peshawar on 6 Dec.
  const status = t(paper ? 'chance.src.paper' : day === '2026-12-06' ? 'chance.src.forward' : 'chance.src.live');
  return { scope, status };
}

export async function chanceSummary(city, day, [, event, mean, source]) {
  const paper = source === 'paper';
  const { scope, status } = chanceSource(city, day, source);
  const period = chancePeriod(day);
  const row = paper ? await priorWindow(city, day).catch(() => null) : null;
  const previous = row ? t('chance.previous', { v: row.past.toFixed(1) }) : paper ? t('chance.unavailable') : null;
  const result = !row ? (event ? 'above' : 'below') : row.past > 75
    ? (event ? 'continued' : 'fell') : (event ? 'crossed' : 'stayed');
  const outcome = event == null ? t(paper ? 'chance.incomplete' : 'chance.open')
    : t('chance.' + result, { v: mean.toFixed(1) });
  const explanation = t('chance.info') + (row?.input_estimated ? t('chance.filled') : '') + (paper ? '' : t('chance.correction'));
  return { scope, status, period, previous, outcome, explanation };
}

// ---------- Past performance (matched day-ahead forecast vs measured, per monitor-network city) ----------
// series row: [valid, lead hours, forecast, measured, persistence]
export async function citySeries(name) {
  const idx = await load('full/series/index.json');
  if (!idx[name]) return {};
  return load('full/series/' + idx[name]);
}
export async function dailyPairs(name, lead = 24) {
  const rec = await citySeries(name);
  const byTime = new Map();
  for (const rows of Object.values(rec)) for (const [x, h, f, m] of rows) {
    if (h !== lead || !Number.isFinite(f) || !Number.isFinite(m)) continue;
    const g = byTime.get(x) || { f: [], m: [] }; g.f.push(f); g.m.push(m); byTime.set(x, g);
  }
  const byDay = new Map();
  for (const [x, g] of byTime) {
    const d = pktDay(Date.parse(x)), y = byDay.get(d) || { f: [], m: [] };
    y.f.push(mean(g.f)); y.m.push(mean(g.m)); byDay.set(d, y);
  }
  return [...byDay].filter(([, y]) => y.f.length >= 4)
    .map(([day, y]) => ({ day, f: mean(y.f), m: mean(y.m) }))
    .sort((a, b) => a.day.localeCompare(b.day));
}
export async function biggestMiss(name, day, lead = 24) {
  const [rec, a] = await Promise.all([citySeries(name), archive()]);
  let best = null;
  for (const [id, rows] of Object.entries(rec)) for (const [x, h, f, m] of rows) {
    if (h !== lead || pktDay(Date.parse(x)) !== day || !Number.isFinite(f) || !Number.isFinite(m)) continue;
    if (!best || Math.abs(f - m) > Math.abs(best.f - best.m)) best = { id, name: a.stations[id]?.n || id, t: x, f, m };
  }
  return best;
}

// ---------- Districts (157 boundaries supplied with the monitor network) ----------
const KARACHI_DISTRICTS = ['146', '147', '148', '149', '150', '154', '166'];
export const CHANCE_CITY = { '044': 'Lahore', '128': 'Islamabad', '025': 'Peshawar',
  ...Object.fromEntries(KARACHI_DISTRICTS.map(id => [id, 'Karachi'])) };
export const CITY_HOME = { Lahore: '044', Islamabad: '128', Peshawar: '025', Karachi: '146' };
export const isKarachi = id => KARACHI_DISTRICTS.includes(id);

let districtsP;
export function districts() {
  return districtsP ??= load('full/districts-lite.json').then(list => {
    const out = [...list].sort((a, b) => a.name.localeCompare(b.name));
    return { list: out, byId: new Map(out.map(d => [d.id, d])) };
  });
}

// The monitor-network city most of a district's monitors belong to (for past-forecast checks).
export async function districtCity(d) {
  const [a, idx] = await Promise.all([archive(), load('full/series/index.json')]), count = new Map();
  for (const id of d.ids) { const c = a.stations[id]?.c; if (c && idx[c]) count.set(c, (count.get(c) || 0) + 1); }
  return [...count].sort((x, y) => y[1] - x[1])[0]?.[0] ?? null;
}
// Cities with monitors in a district, each with its monitor ids.
export async function citiesIn(districtId) {
  const a = await archive(), by = new Map();
  for (const [id, s] of Object.entries(a.stations)) if (s.d === districtId) {
    const c = s.c || '—'; (by.get(c) || by.set(c, []).get(c)).push(id);
  }
  return [...by].sort((x, y) => y[1].length - x[1].length).map(([name, ids]) => ({ name, ids }));
}

// Names the chat recognises: every district, plus monitor cities that are not district names. Longest first.
let namesP;
export function placeNames() {
  return namesP ??= Promise.all([districts(), archive()]).then(([{ list }, a]) => {
    const names = new Map(list.map(d => [d.name.toLowerCase(), d.id]));
    const home = new Map();
    for (const s of Object.values(a.stations)) {
      if (!s.c || !s.d) continue;
      const k = s.c.toLowerCase(), m = home.get(k) || new Map();
      m.set(s.d, (m.get(s.d) || 0) + 1); home.set(k, m);
    }
    for (const [k, m] of home) if (!names.has(k)) names.set(k, [...m].sort((x, y) => y[1] - x[1])[0][0]);
    for (const [c, id] of Object.entries(CITY_HOME)) if (!names.has(c.toLowerCase())) names.set(c.toLowerCase(), id);
    return [...names].sort((x, y) => y[0].length - x[0].length);
  });
}

export async function nearestDistrict(lat, lon) {
  const { list } = await districts();
  const inside = list.find(d => d.rings.some(r => pointIn(r, lon, lat)));
  if (inside) return inside;
  // Near a border or the coast the simplified shapes can miss: accept up to about 50 km, else say it is outside.
  const near = list.some(d => d.rings.some(r => r.some(([x, y]) => Math.hypot(x - lon, y - lat) < 0.5)));
  if (!near) return null;
  return list.reduce((b, d) => ((d.lat - lat) ** 2 + (d.lon - lon) ** 2 < (b.lat - lat) ** 2 + (b.lon - lon) ** 2 ? d : b));
}
function pointIn(r, x, y) {
  let c = false;
  for (let i = 0, j = r.length - 1; i < r.length; j = i++)
    if ((r[i][1] > y) !== (r[j][1] > y) && x < (r[j][0] - r[i][0]) * (y - r[i][1]) / (r[j][1] - r[i][1]) + r[i][0]) c = !c;
  return c;
}
