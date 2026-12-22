// Three views: Districts (map + one district or monitor on one day), Ask (the chat) and Data (downloads).
// One chosen district, day and (optionally) monitor drive the card, the map and the chat. All from the archive.
import { archive, districts, districtDay, dayValues, districtMonth, monitorsOn, monitorDay, monitorMonth, monitorReadings,
  nextDataDay, citiesIn, nearestDistrict, pastChance, level, aqi, LEVELS, dayName, shortDay, monthName, hourLabel,
  chanceSummary, pct, CHANCE_CITY, load } from './easy-data.js';
import { $, el, fmt, listSearch } from './easy-ui.js';
import { districtMap } from './easy-districts-map.js';
import { setupAsk } from './easy-ask.js';
import { t, LANG, RTL, setLang, province, iso } from './easy-i18n.js';
import { UR_PLACES } from './easy-query.js';

// ---------- language ----------
document.documentElement.lang = LANG; document.documentElement.dir = RTL ? 'rtl' : 'ltr';
for (const n of document.querySelectorAll('[data-t]')) n.textContent = t(n.dataset.t);
for (const n of document.querySelectorAll('[data-t-ph]')) n.placeholder = t(n.dataset.tPh);
for (const n of document.querySelectorAll('[data-t-label]')) n.setAttribute('aria-label', t(n.dataset.tLabel));
for (const n of document.querySelectorAll('[data-t-title]')) n.title = t(n.dataset.tTitle);
for (const b of document.querySelectorAll('[data-lang]')) {
  const lt = b.querySelector('.lt'); lt.textContent = t('lang.other'); lt.lang = LANG === 'ur' ? 'en' : 'ur';
  b.setAttribute('aria-label', t('lang.label')); b.onclick = () => setLang(LANG === 'ur' ? 'en' : 'ur');
}

// Shown wherever an archive file did not load.
const failed = retry => el('div', { className: 'failed', role: 'alert' }, el('p', { textContent: t('load.fail') }),
  el('button', { className: 'btn', type: 'button', textContent: t('load.retry'), onclick: retry }));

// ---------- state: district, day, monitor (URL ?d= &day= &m=, then the last choice) ----------
const [A, { list, byId }] = await Promise.all([archive(), districts()]).catch(err => {
  $('#dcard').replaceChildren(failed(() => location.reload())); $('#dmap').replaceChildren();
  throw err;
});
const params = new URLSearchParams(location.search);
const saved = k => { try { return localStorage.getItem('easy.' + k); } catch { return null; } };
const valid = x => /^\d{4}-\d{2}-\d{2}$/.test(x || '') && x >= A.first && x <= A.last
  && new Date(x + 'T00:00:00Z').getTime() > 0 && new Date(x + 'T00:00:00Z').toISOString().slice(0, 10) === x; // not 31 February
let districtId = [params.get('d'), A.stations[params.get('m')]?.d, saved('district'), '044'].find(id => id && byId.has(id));
let day = [params.get('day'), A.default_day].find(valid);
let monitorId = [params.get('m')].find(id => id && A.stations[id]?.d === districtId) || null;
let city = monitorId ? A.stations[monitorId].c : '';
let cityChosen = false; // picked in the filter, so it stays when a monitor is closed
// A new district or monitor is a step Back returns to; a new day replaces the current step.
function remember(step = false) {
  try { localStorage.setItem('easy.district', districtId); } catch {}
  const u = new URL(location.href);
  u.searchParams.set('d', districtId); u.searchParams.set('day', day);
  if (monitorId) u.searchParams.set('m', monitorId); else u.searchParams.delete('m');
  if (u.href !== location.href) history[step ? 'pushState' : 'replaceState'](null, '', u);
  setTitle();
}
$('#snapshot').textContent = t('snapshot', { from: shortDay(A.first), to: shortDay(A.last) });

// ---------- views ----------
const ask = setupAsk({ getDistrict: () => districtId, getDay: () => day,
  pick: id => pick(id, { zoom: true }), pickDay: x => setDay(x), pickMonitor: id => { pickMonitor(id); location.hash = 'districts'; }, mount: $('#v-ask') });
const viewNow = () => (['#ask', '#data'].includes(location.hash) ? location.hash.slice(1) : 'districts');
function setTitle() {
  const view = viewNow(), place = monitorId ? A.stations[monitorId].n : byId.get(districtId).name;
  document.title = (view === 'districts' ? place + ' · ' + shortDay(day) : t('nav.' + view)) + ' · Smog Replay';
}
function showView() {
  const view = viewNow();
  for (const v of ['districts', 'ask', 'data']) $('#v-' + v).hidden = v !== view;
  $('#viewtitle').textContent = t('nav.' + view);
  document.querySelectorAll('[data-view]').forEach(a => (a.dataset.view === view ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current')));
  setTitle();
  if (view === 'ask') ask.open();
  if (view === 'data') buildData();
}
addEventListener('hashchange', showView);
addEventListener('popstate', () => { // Back and Forward: show the district, monitor and day of that step
  const q = new URLSearchParams(location.search), d = q.get('d'), m = q.get('m'), x = q.get('day');
  const nextDistrict = byId.has(d) ? d : districtId, nextMonitor = A.stations[m]?.d === nextDistrict ? m : null, nextDay = valid(x) ? x : day;
  if (nextDistrict === districtId && nextMonitor === monitorId && nextDay === day) return;
  const newDay = nextDay !== day;
  districtId = nextDistrict; monitorId = nextMonitor; day = nextDay; dsel.value = day;
  city = monitorId ? A.stations[monitorId].c || '' : ''; cityChosen = false;
  search.setLabel(byId.get(districtId).name); map?.select(districtId, { zoom: !monitorId });
  buildFilters(); renderCard(); if (map && newDay) paintMap(); paintDots(!!monitorId); ask.changed(); setTitle();
});

// ---------- small pieces ----------
const tag = text => el('span', { className: 'tag', textContent: text });
const info = (q, text) => el('details', { className: 'info' }, el('summary', {}, el('span', { ariaHidden: 'true', textContent: 'ⓘ ' }), q), el('p', { textContent: text }));
const sw = v => el('span', { className: 'sw', style: `background:${v == null ? 'var(--map-nodata)' : level(v).bg}`, ariaHidden: 'true' });
const big = (v, sub) => el('div', { className: 'lvl' }, sw(v),
  el('div', {}, el('p', { className: 'word', textContent: level(v).word }),
    el('p', { className: 'num' }, el('b', { textContent: iso('AQI ' + aqi(v)) }), ' · ' + iso('~' + fmt(v) + ' µg/m³')),
    sub ? el('p', { className: 'small', textContent: sub }) : null));
// A bar per day of the chosen month; tap one to go to that day.
function strip(series) {
  const top = Math.max(150, ...series.map(s => s.v ?? 0));
  return el('div', { className: 'stripwrap' }, el('p', { className: 'small', textContent: monthName(day) }),
    el('div', { className: 'strip', dir: 'ltr' }, series.map(s => el('button', {
      type: 'button', className: 'bar' + (s.day === day ? ' on' : '') + (s.basis && s.basis !== 'm' ? ' model' : ''),
      title: dayName(s.day) + (s.v == null ? '' : ' · ' + level(s.v).word + ' · ~' + fmt(s.v) + ' µg/m³') + (s.basis === 'f' ? ' · ' + t('bar.forecast') : s.basis === 'e' ? ' · ' + t('bar.estimate') : s.basis === 'l' ? ' · ' + t('bar.lowcost') : ''),
      ariaLabel: dayName(s.day) + (s.v == null ? '' : ', ' + level(s.v).word), disabled: s.day < A.first || s.day > A.last,
      onclick: () => setDay(s.day),
    }, el('i', { style: `height:${s.v == null ? 4 : Math.max(6, 100 * s.v / top)}%;background:${s.v == null ? 'var(--map-nodata)' : level(s.v).bg}` })))));
}
// One chip per year with data; a tap goes to that year's last day with data (or this date, if it has data).
function yearChips(kind, id, years) {
  if (!years?.length) return null;
  return el('div', { className: 'stripwrap' }, el('p', { className: 'small', textContent: t('years.title') }),
    el('div', { className: 'years' }, years.map(y => el('button', {
      type: 'button', className: 'chip yr' + (+day.slice(0, 4) === y ? ' on' : ''), textContent: String(y),
      onclick: async () => {
        const same = y + day.slice(4);
        const has = kind === 'monitor' ? await monitorDay(id, same) : (await districtDay(id, same))?.v;
        setDay(has != null && same <= A.last ? same : await nextDataDay(kind, id, `${y + 1}-01-01`, -1));
      },
    }))));
}
async function jumpLink(kind, id) { // when the chosen day has no data: offer the nearest day that has
  const [b, a] = await Promise.all([nextDataDay(kind, id, day, -1), nextDataDay(kind, id, day, 1)]);
  const near = [b, a].filter(Boolean).sort((x, y) => Math.abs(Date.parse(x) - Date.parse(day)) - Math.abs(Date.parse(y) - Date.parse(day)))[0];
  return near ? el('button', { className: 'btn linkish', type: 'button', textContent: t('card.jump', { day: dayName(near) }), onclick: () => setDay(near) }) : null;
}

// ---------- district card ----------
let seq = 0;
async function renderCard() {
  const shown = [districtId, day, monitorId].join();
  try { updateStepButtons().catch(() => {}); await (monitorId ? renderMonitor() : renderDistrict()); } catch (err) {
    console.error(err);
    if (shown === [districtId, day, monitorId].join()) $('#dcard').replaceChildren(failed(() => { renderCard(); if (map) paintMap(); }));
  }
}
async function renderDistrict() {
  const my = ++seq, d = byId.get(districtId), card = $('#dcard');
  const cc = CHANCE_CITY[d.id];
  const [x, series, ch] = await Promise.all([districtDay(d.id, day), districtMonth(d.id, day), cc ? pastChance(cc, day) : null]);
  const jump = x ? null : await jumpLink('district', d.id);
  const c = ch?.[24];
  const forecast = x && c ? await chanceSummary(cc, day, c) : null;
  if (my !== seq) return;
  const head = el('div', { className: 'dhead' }, el('h2', { textContent: d.name }), el('span', { className: 'small', textContent: province(d.province) }));
  const when = el('p', { className: 'small when', textContent: t('card.districtDay', { day: dayName(day, 'long') }) });
  const years = yearChips('district', d.id, A.district_years[d.id]);
  if (!x) { card.replaceChildren(...[head, when, el('p', { textContent: t('card.none') }), jump, strip(series), years].filter(Boolean)); return; }

  const basis = x.basis === 'm' ? t(x.n > 1 ? 'basis.m' : 'basis.m1', { n: x.n })
    : x.basis === 'l' ? t(x.n > 1 ? 'basis.l' : 'basis.l1', { n: x.n }) : t(x.basis === 'e' ? 'basis.e' : 'basis.f');
  const compare = x.basis === 'm' && x.x != null ? el('p', { className: 'small', textContent: t(x.modelBasis === 'forecast' ? 'model.f' : 'model.e', { v: fmt(x.x) }) }) : null;

  // Past smog-day chance: only for the four cities, labelled by which model made it, with what happened.
  let chance = null;
  if (forecast) {
    const { scope, status, period, previous, outcome, explanation } = forecast;
    const line = text => el('span', { className: 'small', textContent: text });
    chance = el('div', { className: 'row' },
      el('span', {}, scope + ' ', tag(status)),
      el('b', { textContent: t('chance.title', { p: iso(pct(c[0])) }) }),
      line(period), previous && line(previous), line(outcome),
      info(t('chance.q'), explanation));
  }
  const askBtn = el('a', { className: 'btn dark', href: '#ask', textContent: t('ask.about', { d: d.name }) + (RTL ? ' ‹' : ' ›') });
  card.replaceChildren(...[head, when, big(x.v, basis), compare, el('p', { className: 'tip', textContent: level(x.v).advice[0] }),
    chance, strip(series), years, info(t('level.q'), t('level.info')), askBtn].filter(Boolean));
}

// ---------- monitor card ----------
async function renderMonitor() {
  const my = ++seq, s = A.stations[monitorId], d = byId.get(districtId), card = $('#dcard');
  const [v, series, readings] = await Promise.all([monitorDay(monitorId, day), monitorMonth(monitorId, day), monitorReadings(monitorId, day)]);
  const jump = v == null ? await jumpLink('monitor', monitorId) : null;
  if (my !== seq) return;
  const back = el('button', { className: 'btn linkish', type: 'button', textContent: (RTL ? '› ' : '‹ ') + t('mon.back', { d: d.name }), onclick: () => pickMonitor(null) });
  const head = el('div', { className: 'dhead' }, el('h2', { textContent: s.n }), el('span', { className: 'small', textContent: t('mon.where', { city: s.c || '–', d: d.name }) }));
  const kind = el('p', { className: 'small', textContent: t('net.' + s.net) + (s.approx ? ' · ' + t('mon.approx') : '') });
  const main = v != null ? big(v, t('mon.day')) : el('p', { textContent: readings.length ? t('mon.part', { n: readings.length }) : t('mon.none') });
  const top = Math.max(150, ...readings.map(r => r.v));
  const chart = readings.length ? el('div', { className: 'stripwrap' }, el('p', { className: 'small', textContent: t('mon.readings') }),
    el('div', { className: 'hours', dir: 'ltr' }, readings.map(r => el('div', { className: 'hour', title: hourLabel(r.time) + ' · ' + fmt(r.v) + ' µg/m³' },
      el('span', { className: 'hv', textContent: fmt(r.v) }), el('i', { style: `height:calc((100% - 34px) * ${Math.max(.04, r.v / top).toFixed(3)});background:${level(r.v).bg}` }),
      el('span', { className: 'hl', textContent: hourLabel(r.time) }))))) : null;
  const histNote = day < A.detailed_from && s.net === 'paqi' && v != null ? el('p', { className: 'small', textContent: t('mon.hist') }) : null;
  card.replaceChildren(...[back, head, kind, el('p', { className: 'small when', textContent: dayName(day, 'long') }), main, jump, chart, histNote,
    strip(series), yearChips('monitor', monitorId, s.y)].filter(Boolean));
}

// ---------- filters: city and monitor, only for districts with monitors ----------
async function buildFilters() {
  const cities = await citiesIn(districtId), box = $('#filters');
  box.hidden = !cities.length; if (!cities.length) return;
  const fc = $('#fcity'), fm = $('#fmon');
  fc.replaceChildren(el('option', { value: '', textContent: t('f.allcities') }), ...cities.map(c => el('option', { value: c.name, textContent: `${c.name} (${c.ids.length})` })));
  fc.value = cities.some(c => c.name === city) ? city : '';
  const ids = (fc.value ? cities.find(c => c.name === fc.value).ids : cities.flatMap(c => c.ids))
    .sort((a, b) => A.stations[a].n.localeCompare(A.stations[b].n));
  fm.replaceChildren(el('option', { value: '', textContent: t('f.allmon') }), ...ids.map(id => el('option', { value: id, textContent: A.stations[id].n })));
  fm.value = ids.includes(monitorId) ? monitorId : '';
  fc.onchange = () => { city = fc.value; cityChosen = !!city; monitorId = null; remember(); buildFilters(); renderCard(); paintDots(true); };
  fm.onchange = () => pickMonitor(fm.value || null);
}

// ---------- map ----------
let map;
async function paintMap() {
  const asked = day, vals = await dayValues(asked).catch(() => new Map());
  if (asked === day) { map.paint(vals); paintDots(false); } // a slower file for an earlier choice must not win
}
let dotSeq = 0;
async function paintDots(focus) {
  if (!map) return;
  const my = ++dotSeq;
  const ms = await monitorsOn(day, m => m.district === districtId && m.lat != null && (!city || m.city === city)).catch(() => []);
  if (my !== dotSeq) return;
  map.dots(ms, monitorId);
  if (focus) {
    const sel = monitorId ? ms.filter(m => m.id === monitorId) : ms;
    if (sel.length) map.focusPoints(sel, monitorId ? 0.02 : 0.05);
  }
}
// The day picker: a date field, and ‹ › that step to the previous / next day with data for what is chosen.
const dsel = $('#dsel');
dsel.min = A.first; dsel.max = A.last; dsel.value = day;
dsel.onchange = () => { if (valid(dsel.value)) setDay(dsel.value); else dsel.value = day; };
let steps = Promise.resolve();
const step = dir => (steps = steps.then(() => stepOne(dir)).catch(() => {})); // one after another, so quick taps all count
async function stepOne(dir) {
  const next = monitorId ? await nextDataDay('monitor', monitorId, day, dir) : await nextDataDay('district', districtId, day, dir);
  if (next) setDay(next);
}
$('#dprev').onclick = () => step(-1); $('#dnext').onclick = () => step(1);
let stepSeq = 0;
async function updateStepButtons() {
  const my = ++stepSeq;
  const [kind, id] = monitorId ? ['monitor', monitorId] : ['district', districtId];
  const [b, a] = await Promise.all([nextDataDay(kind, id, day, -1), nextDataDay(kind, id, day, 1)]);
  if (my !== stepSeq) return;
  $('#dprev').disabled = !b; $('#dnext').disabled = !a;
}
function setDay(x) {
  if (!valid(x) || x === day) return;
  day = x; dsel.value = day;
  remember(); renderCard(); if (map) paintMap(); ask.changed();
}

function pick(id, { zoom = false } = {}) {
  const moved = id !== districtId;
  if (moved) { city = ''; cityChosen = false; monitorId = null; }
  districtId = id; remember(moved);
  search.setLabel(byId.get(id).name);
  map?.select(id, { zoom });
  buildFilters(); renderCard(); paintDots(false);
  ask.changed();
}
function pickMonitor(id) {
  if (id && A.stations[id]?.d && A.stations[id].d !== districtId) { districtId = A.stations[id].d; map?.select(districtId); search.setLabel(byId.get(districtId).name); city = ''; cityChosen = false; }
  monitorId = id; if (id) city = A.stations[id].c || city; else if (!cityChosen) city = '';
  remember(true); buildFilters(); renderCard(); paintDots(!!id && A.stations[id].la != null);
  if (!id) map?.select(districtId, { zoom: true });
}

// Other names the search box accepts: Urdu names, and "Karachi" for its seven districts.
const KARACHI = new Set(Object.keys(CHANCE_CITY).filter(id => CHANCE_CITY[id] === 'Karachi'));
const alt = d => [...Object.entries(UR_PLACES).filter(([, en]) => en === d.name.toLowerCase()).map(([u]) => u), ...(KARACHI.has(d.id) ? ['karachi', 'کراچی'] : [])];
const search = listSearch($('#find'), list.map(d => ({ key: d.id, label: d.name, hint: province(d.province), alt: alt(d) })), id => pick(id, { zoom: true }),
  { near: async (la, lo) => (await nearestDistrict(la, lo))?.id, empty: t('search.none'), nearNone: t('near.outside') });
$('#legend').replaceChildren(...LEVELS.map(l => el('span', { style: `--c:${l.bg}` }, l.word, el('small', { textContent: iso(t('legend.aqi', { r: l.aqi[0] + (l.key === 'hazardous' ? '+' : '–' + l.aqi[1]) })) }))));

// ---------- data view ----------
let dataBuilt = false;
async function buildData() {
  if (dataBuilt) return; dataBuilt = true;
  $('#v-data').replaceChildren(el('p', { className: 'loading', textContent: t('loading') }));
  let idx;
  try { idx = await load('downloads/index.json'); } catch (err) {
    console.error(err); dataBuilt = false; $('#v-data').replaceChildren(failed(buildData)); return;
  }
  const size = b => (b < 1048576 ? t('dl.size', { kb: Math.round(b / 1024) }) : t('dl.mb', { mb: (b / 1048576).toFixed(1) }));
  $('#v-data').replaceChildren(el('div', { className: 'card datapage' },
    el('h2', { textContent: t('data.title') }),
    el('a', { href: 'warnings.html?lang=' + LANG, textContent: t('data.warnings') }),
    el('p', { textContent: t('data.intro', { from: dayName(idx.days[0]), to: dayName(idx.days[1]) }) }),
    el('ul', { className: 'files' }, idx.files.map(f => el('li', {},
      el('a', { className: 'btn', href: 'downloads/' + f.file, download: f.file, textContent: '⤓ ' + f.file }),
      el('span', {}, t('dl.' + f.name)),
      el('span', { className: 'small', textContent: t('dl.rows', { n: f.rows.toLocaleString('en-GB') }) + ' · ' + size(f.bytes) })))),
    el('p', { className: 'small', textContent: t('data.method') }),
    el('p', { className: 'small', textContent: t('data.grids') }),
    el('p', { className: 'credit', textContent: t('data.credit') }),
    el('p', { className: 'small', textContent: t('data.chance') })));
}

showView();
pick(districtId);
try {
  map = await districtMap($('#dmap'), { onPick: id => pick(id), selected: districtId, onPickMonitor: id => pickMonitor(id) });
} catch (err) { $('#dmap').replaceChildren(failed(() => location.reload())); throw err; }
await paintMap();
if (monitorId && A.stations[monitorId].la != null) paintDots(true);
