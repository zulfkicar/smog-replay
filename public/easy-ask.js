// "Ask about the air": a chat that answers from the research archive, for one district on one day.
// It is not a general chatbot. It recognises a handful of question types by keywords (English and Urdu),
// answers in plain words, and offers tappable follow-ups for the chosen district and day.
import {
  archive, districts, districtDay, dayValues, monitorsOn, districtCity, placeNames, dailyPairs, biggestMiss,
  pastChance, chanceWord, pct, CHANCE_CITY, CITY_HOME, isKarachi, level, aqi, whoLine, dayName, hourLabel, addDays,
} from './easy-data.js';
import { el, fmt, rankRow } from './easy-ui.js';
import { t, province, UR_KEYS, UR_MONTHS } from './easy-i18n.js';

const KINDS = ['level', 'spots', 'next', 'worst', 'cleanest', 'yesterday', 'miss', 'count', 'safe', 'chance', 'mask'];
const Q = Object.fromEntries(KINDS.map(k => [k, (d, day) => t('q.' + k, { d: d?.name, day: dayName(day) })]));

// Suggestions that fit the district: chance only where it was worked out, monitor questions only where there are monitors.
export function starterQuestions(d, day) {
  const qs = [Q.level(d, day), CHANCE_CITY[d.id] ? Q.chance(d, day) : Q.safe(d, day), Q.next(d, day)];
  qs.push(d.ids.length > 1 || d.hasMon ? Q.spots(d, day) : Q.worst(d, day));
  return qs;
}

const has = (q, re) => re.test(q);
const ur = (q, k) => UR_KEYS[k].some(w => q.includes(w));
function intent(q) {
  if (has(q, /\b(why|cause|caused|reason|because)\b/) || ur(q, 'why')) return 'why';
  if (q.includes('%') || has(q, /\b(chance|probability|likely|likelihood|odds|percent|percentage|smog day)\b/) || ur(q, 'chance')) return 'chance';
  if (has(q, /\b(miss|missed|wrong(est)?|error)\b/) || ur(q, 'miss')) return 'miss';
  if (has(q, /forecast (was )?(right|correct|accurate|good)|how (accurate|good|reliable)|was (the|your) forecast|forecasts? (right|correct|accurate)/) || ur(q, 'yesterday')) return 'yesterday';
  if (has(q, /\b(cleanest|best|least (polluted|smoggy)|lowest|freshest)\b/) || ur(q, 'cleanest')) return 'cleanest';
  if ((has(q, /\b(spots?|areas?|parts?|neighbou?rhoods?|monitors?|stations?|sensors?|streets?)\b/) && has(q, /\b(worst|highest|most|dirtiest|smoggiest|bad)\b/))
    || has(q, /\b(which|what|list|show)\b.*\b(spots|monitors|stations|sensors)\b/)
    || (ur(q, 'spots') && ur(q, 'worst'))) return 'spots';
  if (has(q, /\b(how many|number of|count)\b/) || has(q, /\b(monitors?|stations?|sensors?) (were )?(working|reporting|online)\b/) || ur(q, 'count')) return 'count';
  if (has(q, /\b(worst|most polluted|dirtiest|highest|smoggiest|rank|ranking|compare)\b/) || ur(q, 'worst')) return 'worst';
  if (has(q, /\b(tomorrow|next|after|later|following|week|weekend|days)\b/) || ur(q, 'next')) return 'next';
  if (has(q, /\b(safe|run|running|jog|jogging|walk|exercise|outside|outdoors?|school|kids|children|masks?|windows?|sport)\b/) || ur(q, 'safe')) return 'safe';
  if (has(q, /\b(how bad|how was|how is|level|air|quality|aqi|pm ?2\.?5|smog|pollution|polluted)\b/) || ur(q, 'level')) return 'level';
  return null;
}

const esc = s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
// The district named in a question (longest name first), and the question with that name removed.
// Karachi neighbourhoods people name instead of a district.
// Only names that are Karachi's alone: DHA, Saddar and Gulshan exist in other cities too.
const AREAS = [['clifton', '150'], ['gulistan-e-johar', '146'], ['orangi', '147']];
async function placeIn(q, current) {
  for (const [name, id] of [...await placeNames(), ...AREAS]) {
    const re = new RegExp('(^|[^a-z])' + esc(name) + '([^a-z]|$)');
    if (re.test(q)) {
      const pick = name === 'karachi' && isKarachi(current) ? current : id; // "Karachi" is seven districts
      return { id: pick, rest: q.replace(re, '$1 $2') };
    }
  }
  return { id: null, rest: q };
}
// A day named in a question ("4 dec", "dec 4 2021", "2021-12-04", "4 دسمبر 2021"), and the question without it.
// Without a year, the chosen day's year.
const MONTHS = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'];
const monthOf = w => { const i = MONTHS.indexOf(w.slice(0, 3)); return i >= 0 ? i : UR_MONTHS.indexOf(w); };
async function dayIn(q, current) {
  const a = await archive();
  const ok = d => d >= a.first && d <= a.last ? d : null;
  const fmtDay = (y, m, d) => `${y}-${String(m + 1).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
  const isoM = q.match(/\b(20\d\d)-(\d\d)-(\d\d)\b/);
  if (isoM) return { day: ok(isoM[0]), rest: q.replace(isoM[0], ' ') };
  const W = '([a-z]+|[\u0600-\u06ff]+)';
  const tries = [new RegExp('(\\d{1,2})(?:st|nd|rd|th)?\\s+(?:of\\s+)?' + W + '(?:,?\\s+(20\\d\\d))?', 'u'),
    new RegExp(W + '\\s+(\\d{1,2})(?:st|nd|rd|th)?(?:,?\\s+(20\\d\\d))?', 'u')];
  for (const [k, re] of tries.entries()) {
    const m = q.replace(/,/g, ' ').match(re); if (!m) continue;
    const [dd, ww] = k === 0 ? [m[1], m[2]] : [m[2], m[1]], mi = monthOf(ww);
    if (mi < 0 || +dd < 1 || +dd > 31) continue;
    const day = ok(fmtDay(m[3] || current.slice(0, 4), mi, +dd));
    return { day, rest: q.replace(/,/g, ' ').replace(m[0], ' ').replace(/\b(mon|tue|wed|thu|fri|sat|sun)[a-z]*\b/g, ' ') };
  }
  return { day: null, rest: q };
}

const p = text => el('p', { textContent: text });
const note = text => el('p', { className: 'next', textContent: text });
const listOf = rows => el('ul', { className: 'rank' }, rows.map(rankRow));
const andList = names => names.length < 2 ? names.join('') : names.slice(0, -1).join(t('comma')) + t('and') + names.at(-1);

async function levelAnswer(d, day) {
  const x = await districtDay(d.id, day), dn = dayName(day);
  if (!x || x.v == null) return { parts: [p(t('a.none', { d: d.name, day: dn }))] };
  const vars = { d: d.name, day: dn, word: level(x.v).word, aqi: aqi(x.v), v: fmt(x.v), n: x.n };
  const how = x.basis === 'm' ? t(x.n > 1 ? 'a.m' : 'a.m1', vars)
    : x.basis === 'l' ? t(x.n > 1 ? 'a.l' : 'a.l1', vars) : t(x.basis === 'e' ? 'a.e' : 'a.f', vars);
  const parts = [p(how), p(level(x.v).line + ' ' + whoLine(x.v))];
  if (x.basis === 'm' && x.x != null) parts.push(note(t(x.modelBasis === 'forecast' ? 'a.fc' : 'a.model', { v: fmt(x.x) })));
  return { parts, v: x.v };
}

const ANSWER = {
  level: (d, day) => levelAnswer(d, day),

  async safe(d, day) {
    const a = await levelAnswer(d, day); if (a.v == null) return a;
    return { parts: [a.parts[0], el('p', {}, el('b', { textContent: t('a.todo') }), level(a.v).advice.join(' ')), note(t('a.notmed'))] };
  },
  mask: (d, day) => ANSWER.safe(d, day),

  // Ranked on the one daily value per district, the same numbers the map shows.
  async worst(d, day, ctx, cleanest = false) {
    const [{ byId }, vals] = await Promise.all([districts(), dayValues(day)]);
    const items = [...vals].filter(([, v]) => v != null).map(([id, v]) => ({ d: byId.get(id), v })).filter(i => i.d).sort((a, b) => b.v - a.v);
    if (!items.length) return { parts: [p(t('a.rank.none'))] };
    const top = (cleanest ? items.reverse() : items).slice(0, 5);
    return { parts: [
      p(t(cleanest ? 'a.cleanest' : 'a.worst', { day: dayName(day), a: top[0].d.name, b: andList(top.slice(1, 3).map(i => i.d.name)) })),
      listOf(top.map(i => ({ name: i.d.name, key: i.d.id, v: i.v, note: province(i.d.province), onPick: ctx.pick }))),
      note(t('a.rank.note')),
    ] };
  },
  cleanest: (d, day, ctx) => ANSWER.worst(d, day, ctx, true),

  async spots(d, day, ctx) {
    const ms = (await monitorsOn(day, m => m.district === d.id && m.v != null)).sort((a, b) => b.v - a.v);
    if (!ms.length && !(await monitorsOn(day, m => m.district === d.id)).length) return { parts: [p(t('a.nomon', { d: d.name }))] };
    if (!ms.length) return { parts: [p(t('a.noread', { d: d.name, day: dayName(day) }))] };
    return { parts: [p(t(ms.length === 1 ? 'a.spots1' : 'a.spots', { d: d.name })),
      listOf(ms.slice(0, 5).map(m => ({ name: m.name, key: m.id, v: m.v, note: m.net === 'lowcost' ? m.city + ' · ' + t('lc.short') : m.city, onPick: ctx.pickMonitor }))),
      note(t('a.spots.note', { day: dayName(day) }))] };
  },

  async count(d, day) {
    const placed = await monitorsOn(day, m => m.district === d.id);
    if (!placed.length) return { parts: [p(t('a.nomon', { d: d.name }))] };
    const all = await monitorsOn(day, m => m.v != null);
    return { parts: [p(t('a.count', { n: placed.filter(m => m.v != null).length, total: placed.length, d: d.name, day: dayName(day), all: all.length })),
      note(t('a.count.note'))] };
  },

  async next(d, day) {
    const a = await archive(), after = [1, 2, 3].map(i => addDays(day, i)).filter(x => x <= a.last);
    if (!after.length) return { parts: [p(t('a.next.none', { day: dayName(a.last) }))] };
    const vals = await Promise.all(after.map(x => districtDay(d.id, x)));
    const rows = after.map((x, i) => ({ v: vals[i]?.v, name: dayName(x), note: 'AQI ' + aqi(vals[i]?.v ?? 0) })).filter(r => r.v != null);
    if (!rows.length) return { parts: [p(t('a.next.gap'))] };
    return { parts: [p(t('a.next', { d: d.name, day: dayName(day) })), listOf(rows), note(t('a.next.note'))] };
  },

  async yesterday(d, day) {
    if (!d.ids.length) return { parts: [p(t('a.past.nomon', { d: d.name }))] };
    const city = await districtCity(d);
    const pair = city && (await dailyPairs(city, 24)).find(x => x.day === day);
    if (!pair) return { parts: [p(t('a.past.none', { d: d.name, day: dayName(day) }))] };
    const f = level(pair.f), m = level(pair.m);
    return { parts: [
      p(t('a.yest', { day: dayName(day), city, fw: f.word, f: fmt(pair.f), mw: m.word, m: fmt(pair.m) })),
      el('p', {}, el('b', { textContent: f === m ? t('a.right') : t(pair.f < pair.m ? 'a.worse' : 'a.better') })),
    ] };
  },

  async miss(d, day) {
    if (!d.ids.length) return { parts: [p(t('a.past.nomon', { d: d.name }))] };
    const city = await districtCity(d), b = city && await biggestMiss(city, day, 24);
    if (!b) return { parts: [p(t('a.past.none', { d: d.name, day: dayName(day) }))] };
    return { parts: [p(t('a.miss', { city, day: dayName(day), st: b.name, hour: hourLabel(b.t), f: fmt(b.f), m: fmt(b.m) })), note(t('a.miss.note'))] };
  },

  async chance(d, day, ctx) {
    const city = CHANCE_CITY[d.id];
    const see = () => el('div', { className: 'chips' }, Object.keys(CITY_HOME).filter(c => c !== city).map(c =>
      el('button', { className: 'chip', type: 'button', textContent: t('a.see', { d: c }), onclick: () => ctx.pick(CITY_HOME[c], 'chance') })));
    if (!city) return { parts: [p(t('a.chance.where')), see()] };
    const c = await pastChance(city, day);
    if (!c?.[24]) return { parts: [p(t('a.chance.none', { city, day: dayName(day) })), see()] };
    const [p24, y, y24, src] = c[24];
    return { parts: [
      p(t('a.chance', { city, day: dayName(day), p: pct(p24), w: chanceWord(p24).toLowerCase() })
        + (city !== d.name ? t('a.chance.city', { city }) : '') + (c[72] ? t('a.chance.d3', { p: pct(c[72][0]) }) : '')),
      el('p', {}, el('b', { textContent: y == null ? t('chance.open') : t(y ? 'chance.yes' : 'chance.no', { v: fmt(y24) }) })),
      note(t(src === 'paper' ? 'a.chance.exp.paper' : 'a.chance.exp')),
    ] };
  },

  why: () => ({ parts: [p(t('a.why'))] }),
};

function nextQuestions(kind, d, day) {
  const order = { level: ['next', 'spots', 'safe'], safe: ['next', 'level', 'worst'], mask: ['next', 'level', 'worst'],
    worst: ['cleanest', 'level', 'yesterday'], cleanest: ['worst', 'level', 'next'], spots: ['count', 'level', 'miss'],
    count: ['spots', 'level', 'worst'], next: ['yesterday', 'safe', 'worst'], yesterday: ['miss', 'next', 'level'],
    miss: ['yesterday', 'spots', 'next'], why: ['level', 'worst', 'next'], chance: ['next', 'level', 'yesterday'] }[kind] || ['level', 'worst', 'next'];
  const fits = k => d.ids.length || d.hasMon || !['spots', 'count', 'yesterday', 'miss'].includes(k);
  const ks = order.filter(fits);
  if (CHANCE_CITY[d.id] && kind !== 'chance' && !ks.includes('chance')) ks.splice(1, 0, 'chance');
  for (const k of ['worst', 'next', 'safe']) if (ks.length < 3 && k !== kind && !ks.includes(k)) ks.push(k);
  return ks.slice(0, 3).map(k => Q[k](d, day));
}

// getDistrict()/getDay(): the shared choice. pick(id) / pickDay(day) / pickMonitor(id): change it everywhere.
export function setupAsk({ getDistrict, getDay, pick, pickDay, pickMonitor, mount }) {
  let panel, thread, sel, daySel, input, welcome, welcomeChips, shown = '';
  const current = async () => (await districts()).byId.get(getDistrict());

  async function build() {
    const [{ list }, a] = await Promise.all([districts(), archive()]);
    for (const d of list) d.hasMon = Object.values(a.stations).some(s => s.d === d.id);
    const groups = new Map();
    for (const d of list) (groups.get(d.province) || groups.set(d.province, []).get(d.province)).push(d);
    sel = el('select', { id: 'askd' }, [...groups].sort((a, b) => a[0].localeCompare(b[0])).map(([prov, ds]) =>
      el('optgroup', { label: province(prov) }, ds.map(d => el('option', { value: d.id, textContent: d.name })))));
    sel.onchange = () => pick(sel.value);
    daySel = el('input', { id: 'askday', type: 'date', min: a.first, max: a.last });
    daySel.onchange = () => { if (daySel.value >= a.first && daySel.value <= a.last) pickDay(daySel.value); else daySel.value = getDay(); };
    thread = el('div', { className: 'thread', role: 'log', ariaLive: 'polite' });
    input = el('input', { placeholder: t('ask.ph'), maxLength: 200, autocomplete: 'off' });
    input.setAttribute('aria-label', t('ask.input'));
    const form = el('form', {}, input, el('button', { type: 'submit', textContent: '↑', ariaLabel: t('ask.send') }));
    form.onsubmit = e => { e.preventDefault(); const q = input.value.trim(); if (q) { input.value = ''; ask(q); } };
    const ctx = el('div', { className: 'ctx' }, el('label', { htmlFor: 'askd', textContent: t('ask.label') }), sel,
      el('label', { htmlFor: 'askday', textContent: t('ask.daylabel') }), daySel);
    welcomeChips = el('div', { className: 'chips' });
    welcome = el('div', { className: 'welcome' }, el('h2', { textContent: t('ask.title') }), el('p', { className: 'sub', textContent: t('ask.sub') }), welcomeChips);
    thread.append(welcome);
    panel = el('section', { className: 'ask inline', ariaLabel: t('ask.title') }, ctx, thread, form, el('p', { className: 'note', textContent: t('ask.note') }));
    mount.replaceChildren(panel);
  }

  const chips = qs => el('div', { className: 'chips' },
    qs.map(q => el('button', { className: 'chip', type: 'button', textContent: q, onclick: () => ask(q) })));

  // Suggestions for the chosen district and day: in the welcome, or as a divider in an ongoing conversation.
  async function refresh() {
    if (!panel) return;
    const d = await current(), day = getDay(); if (!d) return;
    sel.value = d.id; daySel.value = day;
    if (d.id + day === shown) return;
    shown = d.id + day;
    if (welcome) { welcomeChips.replaceWith(welcomeChips = chips(starterQuestions(d, day))); return; }
    thread.append(el('div', { className: 'divider' }, note(t('ask.now', { d: d.name, day: dayName(day) })), chips(starterQuestions(d, day))));
    thread.lastChild.scrollIntoView({ block: 'end' });
  }

  async function ask(question) {
    const q0 = question.toLowerCase().replace(/[?!.؟۔]+$/, '').trim();
    const { day: namedDay, rest: r1 } = await dayIn(q0, getDay());
    const { id: named, rest } = await placeIn(r1, getDistrict());
    // The question already names them, so no "Now asking about" divider.
    if (named && named !== getDistrict()) { shown = named + (namedDay || getDay()); pick(named); }
    if (namedDay && namedDay !== getDay()) { shown = (named || getDistrict()) + namedDay; pickDay(namedDay); }
    const d = await current(), day = getDay();
    const kind = intent(rest) || (named || namedDay ? 'level' : null);
    if (welcome) { welcome.remove(); welcome = null; }
    thread.append(el('div', { className: 'q', textContent: question }));
    const box = el('div', { className: 'a' }, el('p', { className: 'loading', textContent: t('ask.looking') }));
    thread.append(box); box.scrollIntoView({ block: 'end' });
    let parts;
    try {
      const ctx = {
        pick: async (id, k) => { const nd = (await districts()).byId.get(id); shown = id + day; pick(id); ask(Q[k || 'level'](nd, day)); },
        pickMonitor: id => pickMonitor(id),
      };
      parts = kind ? (await ANSWER[kind](d, day, ctx)).parts : [p(t('ask.sorry'))];
    } catch (err) {
      console.error(err); parts = [p(t('ask.err'))];
    }
    box.replaceChildren(...parts, note(kind ? t('ask.next') : t('ask.try')), chips(kind ? nextQuestions(kind, d, day) : starterQuestions(d, day)));
    box.scrollIntoView({ block: 'start', behavior: 'smooth' });
  }

  return {
    async open() { if (!panel) await build(); await refresh(); input.focus({ preventScroll: true }); },
    changed() { refresh(); },
  };
}
