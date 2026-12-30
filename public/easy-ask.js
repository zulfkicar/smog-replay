// "Ask about the air": a chat that answers from the research archive.
// Built-in rules recognise the question types by keywords (English and Urdu); easy-query.js finds places and
// dates (a day or a period). Questions about what things mean are answered with a note from knowledge.json,
// found by easy-knowledge.js. With AI turned on (easy-ai.js), a small model running in the browser reads the
// question instead of the keyword rules, picks the note, and writes a one- or two-sentence English summary.
// Every number shown is computed here from the archive, and every note is shown as written, never by the model.
import {
  archive, districts, districtDay, dayValues, monitorsOn, districtCity, dailyPairs, biggestMiss,
  pastChance, chanceSummary, chanceSource, chancePeriod, issueHour, chanceWord, pct, CHANCE_CITY, CITY_HOME, level, aqi, whoLine, dayName, shortDay, monthName, hourLabel, addDays, isKarachi,
} from './easy-data.js';
import { el, fmt, rankRow } from './easy-ui.js';
import { t, LANG, province, UR_KEYS } from './easy-i18n.js';
import { placesIn, periodIn, tomorrowFrom, unknownPlace, districtSeries, rangeSummary, rankPeriod, rankOf, comparePeriod } from './easy-query.js';
import { search, passage, LEARN_CUE } from './easy-knowledge.js';
import * as ai from './easy-ai.js';

const KINDS = ['level', 'spots', 'next', 'worst', 'cleanest', 'yesterday', 'miss', 'count', 'safe', 'chance', 'tomorrow', 'mask'];
const Q = Object.fromEntries(KINDS.map(k => [k, (d, day) => t('q.' + k, { d: d?.name, day: dayName(day) })]));

// Suggestions that fit the district: chance only where it was worked out, monitor questions only where there are monitors.
export function starterQuestions(d, day) {
  const qs = [Q.level(d, day), CHANCE_CITY[d.id] ? Q.chance(d, day) : Q.safe(d, day),
    CHANCE_CITY[d.id] ? Q.tomorrow(d, day) : Q.next(d, day)];
  qs.push(d.ids.length > 1 || d.hasMon ? Q.spots(d, day) : Q.worst(d, day));
  return qs;
}

const has = (q, re) => re.test(q);
const ur = (q, k) => UR_KEYS[k].some(w => q.includes(w));
function intent(q) {
  if (has(q, /\b(weather|temperature|rain|raining|humidity|windy|wind)\b|بارش|موسم/) && !has(q, /\b(smog|pollution|polluted|air|aqi|pm ?2\.?5|why)\b|سموگ|آلودگی/)) return 'none';
  if (has(q, /\b(why|cause|caused|reason|because)\b/) || ur(q, 'why')) return 'why';
  if (has(q, /[%٪]|\b(chances?|probability|likely|likelihood|odds|percent|percentage|smog day|imkaa?n)\b/) || ur(q, 'chance')) return 'chance';
  if (has(q, /\b(miss|missed|wrong(est)?|error)\b/) || ur(q, 'miss')) return 'miss';
  if (has(q, /forecast\b.{0,30}\b(right|correct|accurate|good|wrong)\b|how (accurate|good|reliable)|^was (the|your) forecast/) || ur(q, 'yesterday')) return 'yesterday';
  if (has(q, /\bforecast\b|پیش *گوئی/)) return 'chance';
  if (has(q, /\b(cleanest|best|least (polluted|smoggy)|lowest|freshest)\b/) || ur(q, 'cleanest')) return 'cleanest';
  if ((has(q, /\b(spots?|areas?|parts?|neighbou?rhoods?|monitors?|stations?|sensors?|streets?)\b/) && has(q, /\b(worst|highest|most|dirtiest|smoggiest|bad)\b/))
    || has(q, /\b(which|what|list|show)\b.*\b(spots|monitors|stations|sensors)\b/)
    || (ur(q, 'spots') && ur(q, 'worst'))) return 'spots';
  if (has(q, /\b(how many|number of|count)\b/) || has(q, /\b(monitors?|stations?|sensors?) (were )?(working|reporting|online)\b/) || ur(q, 'count')) return 'count';
  if (has(q, /\b(worst|most polluted|dirtiest|highest|smoggiest|rank|ranking|compare)\b/) || ur(q, 'worst')) return 'worst';
  if (has(q, /\b(next|after|later|following)\b/) || ur(q, 'next')) return 'next';
  if (has(q, /\b(safe|run|running|jog|jogging|walk|exercise|outside|outdoors?|school|kids|children|masks?|windows?|sport)\b/) || ur(q, 'safe')) return 'safe';
  if (has(q, /\b(how bad|how was|how is|level|air|quality|aqi|pm ?2\.?5|smog|pollution|polluted)\b/) || ur(q, 'level')) return 'level';
  return null;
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
    const question = ctx.period.issue ? Q.tomorrow : Q.chance;
    const see = () => el('div', { className: 'chips' }, Object.keys(CITY_HOME).filter(c => c !== city).map(c =>
      el('button', { className: 'chip', type: 'button', textContent: t('a.see', { d: c }),
        onclick: () => ctx.suggest(question({ name: c }, day)) })));
    const limit = ctx.period.issue ? t('a.chance.fullDay', { day: shortDay(ctx.period.from) }) + ' ' : '';
    if (!city) return { parts: [p(limit + t('a.chance.where')), see()] };
    const c = await pastChance(city, day);
    // Tomorrow is a calendar day, not an issue. Only use the probability and
    // source known at issue time, never the replay's later mean or outcome.
    if (ctx.period.issue || ctx.horizon === 72) {
      const h = ctx.horizon || (!c?.[24] && c?.[72] ? 72 : 24);
      const row = c?.[h];
      if (!row) return { parts: [p(limit + t('a.chance.none', { city, day: shortDay(day), h })), see()] };
      const details = { p: pct(row[0]), period: chancePeriod(day, h) };
      const window = h === 24 ? 'a.chance.window' : c[24] ? 'a.chance.d3' : 'a.chance.only72';
      return { parts: [p(limit + t(window, details)),
        note(t('a.chance.issue', { time: issueHour(day), ...chanceSource(city, day, row[3]) }))] };
    }
    const later = !ctx.horizon && c?.[72] ? note(t('a.chance.d3', { p: pct(c[72][0]), period: chancePeriod(day, 72) })) : null;
    if (!c?.[24]) {
      const missing = p(t('a.chance.none', { city, day: dayName(day), h: 24 }));
      if (!later) return { parts: [missing, see()] };
      const { scope, status } = chanceSource(city, day, c[72][3]);
      return { parts: [missing, p(scope + ' · ' + status), later, see()] };
    }
    const [p24] = c[24];
    const { scope, status, period, previous, outcome, explanation } = await chanceSummary(city, day, c[24]);
    return { parts: [
      p(t('a.chance', { scope, day: dayName(day), time: issueHour(day), p: pct(p24), w: chanceWord(p24).toLowerCase() })),
      p(period), ...(previous ? [p(previous)] : []), p(outcome),
      note(status + ' · ' + explanation),
      ...(later ? [later] : []),
    ] };
  },

  // The archive records levels, not causes: "why" questions get the note that says so.
  why: (d, day, ctx) => ANSWER.learn(d, day, { ...ctx, passageId: 'causes' }),

  // ---------- Notes on what things mean (knowledge.json, easy-knowledge.js) ----------
  async learn(d, day, ctx) {
    const hit = ctx.passageId ? await passage(ctx.passageId) : null;
    if (!hit) return { parts: [p(t('a.learn.none'))], related: ctx.related || [] };
    // "Why was Lahore so bad on 4 Dec 2021?": the reading for that day, then the note on causes.
    const per = ctx.period, isRange = per?.named && per.from !== per.to;
    const day0 = hit.id === 'causes' && ctx.dataNamed ? (await (isRange ? ANSWER.range(d, day, ctx) : levelAnswer(d, day))).parts : [];
    return { parts: [...day0, el('div', { className: 'kb' }, el('b', { className: 'kbt', textContent: hit.title }), p(hit.text)),
      note(t('a.learn.src'))], related: (ctx.related || []).filter(r => r.id !== hit.id), passage: hit };
  },

  // ---------- Periods (easy-query.js) ----------
  async range(d, day, ctx) {
    const { from, to } = ctx.period, [s, series] = await Promise.all([rangeSummary(d.id, from, to), districtSeries(d.id, from, to)]);
    const per = periodLabel(from, to);
    if (!s.n) return { parts: [p(t('a.range.none', { d: d.name, per }))] };
    const L = level(s.mean);
    const summary = p(t('a.range', { d: d.name, per, v: fmt(s.mean), word: L.word }));
    const days = listOf([{ name: t('a.range.worstday', { day: shortDay(s.worst.day) }), v: s.worst.v },
        { name: t('a.range.bestday', { day: shortDay(s.best.day) }), v: s.best.v },
        ...(s.worstMonth ? [{ name: t('a.range.worstmonth', { month: monthName(s.worstMonth.day) }), v: s.worstMonth.v }] : [])]);
    return { parts: [
      ...(ctx.extreme ? [days, summary] : [summary]), // "worst day in Lahore": that day first
      strip(series, from, to, s.worst.day),
      ctx.extreme ? null : days,
      p(t('a.range.smog', { smog: s.smog, n: s.n })),
      await rankContext(d, from, to, s),
      note(basisLine(s)), trendNote(from, to),
    ].filter(Boolean), facts: { place: d.name, period: per, days_with_data: s.n, days_in_period: s.total, average: Math.round(s.mean),
      level_of_average: L.word, worst_day: shortDay(s.worst.day), worst_value: Math.round(s.worst.v), worst_level: level(s.worst.v).word,
      cleanest_day: shortDay(s.best.day), cleanest_value: Math.round(s.best.v), cleanest_level: level(s.best.v).word, smog_days: s.smog } };
  },

  async rankp(d, day, ctx) {
    const { from, to } = ctx.period, per = periodLabel(from, to), clean = ctx.order === 'cleanest';
    const { rows, considered } = await rankPeriod(from, to, ctx.order, ctx.province, 5);
    if (!rows.length) return { parts: [p(t('a.rank.none'))] };
    const where = ctx.province ? t('a.rankp.in', { prov: province(ctx.province) }) : '';
    return { parts: [
      p(t(clean ? 'a.rankp.clean' : 'a.rankp', { per, where, a: rows[0].d.name, b: andList(rows.slice(1, 3).map(r => r.d.name)) })),
      listOf(rows.map(r => ({ name: r.d.name, key: r.d.id, v: r.s.mean, note: province(r.d.province), onPick: ctx.pick }))),
      note(t(from === to ? 'a.rank.note' : 'a.rankp.note', { n: considered })), trendNote(from, to),
    ].filter(Boolean), facts: { ranking: 'districts ranked by their average PM2.5 over the period (not days)', period: per, province: ctx.province || 'all of Pakistan', order: clean ? 'cleanest' : 'worst', districts_listed: rows.length,
      districts: rows.map(r => ({ place: r.d.name, average: Math.round(r.s.mean), level: level(r.s.mean).word })) } };
  },

  async compare(d, day, ctx) {
    const { from, to } = ctx.period, per = periodLabel(from, to);
    if (ctx.places.length < 2) return { parts: [p(t('a.cmp.one'))] };
    const rows = await comparePeriod(ctx.places, from, to), got = rows.filter(r => r.s.n);
    if (got.length < 2) return { parts: [p(t('a.cmp.none', { per }))] };
    const hi = got.reduce((a, b) => (b.s.mean > a.s.mean ? b : a)), lo = got.reduce((a, b) => (b.s.mean < a.s.mean ? b : a));
    const close = hi.s.mean - lo.s.mean < 0.1 * hi.s.mean;
    return { parts: [
      p(close ? t('a.cmp.same', { per, names: andList(got.map(r => r.d.name)) }) : t('a.cmp', { per, hi: hi.d.name, lo: lo.d.name })),
      listOf(rows.map(r => r.s.n
        ? { name: r.d.name, key: r.d.id, v: r.s.mean, note: from === to ? level(r.s.mean).word : t('a.cmp.row', { smog: r.s.smog, n: r.s.n }), onPick: ctx.pick }
        : { name: r.d.name, key: r.d.id, note: t('a.cmp.nodata') })),
      note(from === to ? t('a.cmp.note1') : t('a.cmp.note')), trendNote(from, to),
    ].filter(Boolean), facts: { period: per, places: got.map(r => ({ place: r.d.name, average: Math.round(r.s.mean), level: level(r.s.mean).word,
      smog_days: r.s.smog, days_with_data: r.s.n })) } };
  },

  none: () => ({ parts: [p(t('a.offtopic'))] }),
};

const periodLabel = (from, to) => (from === to ? dayName(from) : t('period', { from: shortDay(from), to: shortDay(to) }));
const basisLine = s => t('a.basis', { n: s.n, total: s.total, m: s.basis.m || 0, e: (s.basis.e || 0) + (s.basis.f || 0), l: s.basis.l || 0 });
// Only for periods longer than about a year: a winter crosses New Year without comparing years.
const trendNote = (from, to) => ((Date.parse(to) - Date.parse(from)) / 864e5 > 400 ? note(t('a.trend')) : null);
// "Lahore's worst day in 2024" asks about Lahore; "which districts were worst" and "is Lahore the worst city" ask for a ranking.
const RANKING = /\b(districts?|cit(y|ies)|areas?|places?|towns?|rank|ranking|ranked)\b|اضلاع|شہر/;
const COMPARE = /\b(compare|compared|comparison|versus|vs)\b|موازنہ/;
const NOWISH = /\b(today|tonight|right now|now|current|currently|live|at the moment)\b|آج|ابھی/;
const FOLLOW_UP = /^(and|what about|how about|same for|then|اور)(\s|$)/;

// Where the district stood among all districts over the same days (like with like: same period, same rule as rankings).
async function rankContext(d, from, to, s) {
  if (s.n < s.total / 2) return null;
  const r = await rankOf(d.id, from, to);
  return !r || r.n < 5 ? null : note(t('a.ctx.rank', { d: d.name, k: r.k, n: r.n }));
}

// A small bar for every day of the period (by month when it is longer than about 13 months), coloured by level.
function strip(series, from, to, worstDay) {
  if (series.length < 2) return null;
  const long = (Date.parse(to) - Date.parse(from)) / 864e5 > 400;
  let bars = series.map(x => ({ key: x.day, v: x.v }));
  if (long) {
    const m = new Map();
    for (const x of series) { const k = x.day.slice(0, 7), a = m.get(k) || m.set(k, { key: k, sum: 0, n: 0 }).get(k); a.sum += x.v; a.n++; }
    bars = [...m.values()].map(a => ({ key: a.key, v: a.sum / a.n }));
  }
  const W = 600, H = 64, max = Math.max(...bars.map(b => b.v), 80), bw = W / bars.length;
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('viewBox', `0 0 ${W} ${H}`); svg.setAttribute('preserveAspectRatio', 'none');
  svg.setAttribute('role', 'img'); svg.setAttribute('aria-label', t(long ? 'a.strip.months' : 'a.strip.days', { n: bars.length }));
  const y75 = H - (75 / max) * H;
  svg.innerHTML = bars.map((b, i) => {
    const h = Math.max(2, (b.v / max) * H);
    return `<rect x="${(i * bw).toFixed(2)}" y="${(H - h).toFixed(2)}" width="${Math.max(1, bw - (bw > 3 ? 1 : 0)).toFixed(2)}" height="${h.toFixed(2)}" fill="${level(b.v).bg}"${!long && b.key === worstDay ? ' stroke="#16181b" stroke-width="1.5"' : ''}><title>${long ? b.key : shortDay(b.key)}: ${fmt(b.v)} µg/m³</title></rect>`;
  }).join('') + `<line x1="0" x2="${W}" y1="${y75.toFixed(1)}" y2="${y75.toFixed(1)}" stroke="#16181b" stroke-dasharray="4 4" stroke-width="1" opacity=".55"/>`;
  const label = (from === to ? '' : shortDay(series[0].day)), end = shortDay(series.at(-1).day);
  return el('figure', { className: 'strip-mini', dir: 'ltr' }, svg,
    el('figcaption', {}, el('span', { textContent: label }), el('span', { className: 'small', textContent: t('a.strip.line') }), el('span', { textContent: end })));
}

// The answer kind from the AI's reading of the question (null: let the rules decide).
function kindFromAI(plan, rule, { places, period, provinces }) {
  if (!plan) return null;
  const isRange = period.named && period.from !== period.to;
  switch (plan.type) {
    case 'none': return 'none';
    case 'learn': return 'learn';
    case 'day': return ['safe', 'mask', 'next', 'why'].includes(rule) ? rule : isRange ? 'range' : 'level';
    case 'range': return isRange ? 'range' : 'level';
    case 'rank': return isRange || provinces.length ? 'rankp' : plan.order === 'cleanest' ? 'cleanest' : 'worst';
    case 'compare': return places.length < 2 && isRange ? 'range' : 'compare'; // one place over a period: its summary
    case 'monitors': return rule === 'count' ? 'count' : 'spots';
    case 'chance': return 'chance';
    case 'forecast_check': return rule === 'miss' ? 'miss' : 'yesterday';
  }
  return null;
}
// The rules' answer kind, extended for periods, provinces and comparisons.
function kindFromRules(rule, { places, period, provinces }) {
  const isRange = period.named && period.from !== period.to;
  if (places.length >= 2 && (!rule || ['level', 'worst', 'cleanest', 'safe'].includes(rule))) return 'compare';
  if ((isRange || provinces.length) && ['worst', 'cleanest'].includes(rule)) return 'rankp';
  if (isRange && (!rule || ['level', 'safe', 'count', 'next'].includes(rule))) return rule === 'next' ? 'next' : 'range';
  return rule;
}
// The rule a kind stands for, so a follow-up ("and in 2024?") can repeat it.
const ruleOf = (kind, order) => ({ rankp: order, range: 'level', compare: 'level' }[kind] || kind);

function nextQuestions(kind, d, day) {
  const order = { level: ['next', 'spots', 'safe'], safe: ['next', 'level', 'worst'], mask: ['next', 'level', 'worst'],
    worst: ['cleanest', 'level', 'yesterday'], cleanest: ['worst', 'level', 'next'], spots: ['count', 'level', 'miss'],
    count: ['spots', 'level', 'worst'], next: ['yesterday', 'safe', 'worst'], yesterday: ['miss', 'next', 'level'],
    miss: ['yesterday', 'spots', 'next'], why: ['level', 'worst', 'next'], chance: ['next', 'level', 'yesterday'],
    range: ['level', 'worst', 'next'], rankp: ['worst', 'level', 'next'], compare: ['level', 'worst', 'next'] }[kind] || ['level', 'worst', 'next'];
  const fits = k => d.ids.length || d.hasMon || !['spots', 'count', 'yesterday', 'miss'].includes(k);
  const ks = order.filter(fits);
  if (CHANCE_CITY[d.id] && kind !== 'chance' && !ks.includes('chance')) ks.splice(1, 0, 'chance');
  for (const k of ['worst', 'next', 'safe']) if (ks.length < 3 && k !== kind && !ks.includes(k)) ks.push(k);
  return ks.slice(0, 3).map(k => Q[k](d, day));
}

// Starter questions in three groups: the chosen day, periods and rankings, and what things mean.
function starterGroups(d, day) {
  const y = +day.slice(0, 4), m = +day.slice(5, 7), wy = Math.max(2018, m <= 2 ? y - 2 : y - 1); // the last complete winter
  const other = isKarachi(d.id) ? { name: 'Lahore' } : { name: 'Karachi' };
  return [
    [t('ask.g.day', { day: dayName(day) }), starterQuestions(d, day).slice(0, 3)],
    [t('ask.g.period'), [t('q.month', { d: d.name, month: monthName(day) }), t('q.winter', { y: wy }),
      t('q.cmp', { d: d.name, o: other.name, month: monthName(day) })]],
    [t('ask.g.learn'), [t('q.learn.pm'), t('q.learn.smogday'), t('q.learn.source')]],
  ];
}

// getDistrict()/getDay(): the shared choice. pick(id) / pickDay(day) / pickMonitor(id): change it everywhere.
export function setupAsk({ getDistrict, getDay, pick, pickDay, pickMonitor, mount }) {
  let panel, thread, sel, daySel, input, sendBtn, welcome, welcomeChips, aiBar, shown = '', busy = false, aiState = null;
  // What the conversation is about, for follow-ups: the last question, its places, period and answer kind.
  let convo = { question: null, places: [], provinces: [], period: null, kind: null, order: null };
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
    input.setAttribute('aria-label', t('ask.input')); input.enterKeyHint = 'send';
    sendBtn = el('button', { type: 'submit', textContent: '↑', ariaLabel: t('ask.send') });
    const form = el('form', {}, input, sendBtn);
    form.onsubmit = e => { e.preventDefault(); const q = input.value.trim(); if (q && !busy) { input.value = ''; ask(q); } };
    const newChat = el('button', { className: 'btn linkish newchat', type: 'button', textContent: t('ask.new'), onclick: reset });
    const ctx = el('div', { className: 'ctx' }, el('span', { className: 'pair' }, el('label', { htmlFor: 'askd', textContent: t('ask.label') }), sel),
      el('span', { className: 'pair' }, el('label', { htmlFor: 'askday', textContent: t('ask.daylabel') }), daySel), newChat);
    aiBar = el('div', { className: 'aibar' });
    panel = el('section', { className: 'ask inline', ariaLabel: t('ask.title') }, ctx, aiBar, thread, form, el('p', { className: 'note', textContent: t('ask.note') }));
    mount.replaceChildren(panel);
    showWelcome();
    ai.onLost(() => { aiState = 'lost'; drawAI(); });
    drawAI();
    if (ai.supported() && ai.wanted() && await ai.cached()) turnOnAI(); // chosen before and already saved here
  }

  function showWelcome() {
    welcomeChips = el('div', { className: 'groups' });
    welcome = el('div', { className: 'welcome' }, el('h2', { textContent: t('ask.title') }), el('p', { className: 'sub', textContent: t('ask.sub') }), welcomeChips);
    thread.replaceChildren(welcome);
  }
  function reset() {
    if (busy) return;
    convo = { question: null, places: [], provinces: [], period: null, kind: null, order: null };
    shown = ''; showWelcome(); refresh(); focusInput();
  }

  // Not on touch screens, where focusing opens the keyboard over the suggestions.
  const focusInput = () => { if (matchMedia('(pointer: fine)').matches) input.focus({ preventScroll: true }); };

  // ---------- The optional AI ----------
  async function drawAI(state) {
    const what = () => el('details', { className: 'aiwhat' }, el('summary', { textContent: t('ai.whatbtn') }), el('p', { textContent: t('ai.what', { mb: Math.round(ai.MODEL_MB / 100) / 10 }) }));
    if (!ai.supported()) { aiBar.replaceChildren(el('span', { className: 'dot off' }), el('span', { className: 'small inline', textContent: t('ai.unsupported') })); return; }
    if (ai.ready()) {
      aiBar.replaceChildren(el('span', { className: 'dot on' }), el('span', { className: 'aion', textContent: t('ai.ready') }),
        el('button', { className: 'btn linkish', type: 'button', textContent: t('ai.offbtn'), onclick: async () => { await ai.disable(); aiState = null; drawAI(); } }),
        ...(LANG === 'ur' ? [el('p', { className: 'small', textContent: t('ai.ur') })] : []));
      return;
    }
    if (state?.loading != null) {
      aiBar.replaceChildren(el('span', { className: 'dot busy' }), el('span', { className: 'small inline', textContent: t('ai.loading', { p: Math.round(state.loading * 100) }) }),
        el('progress', { max: 1, value: state.loading }));
      return;
    }
    const msg = aiState === 'failed' ? t('ai.fail') : aiState === 'lost' ? t('ai.lost') : null;
    // After the GPU was lost, only a fresh page gets it back.
    const button = el('button', { className: 'btn aibtn', type: 'button', textContent: t(aiState ? 'ai.reload' : 'ai.on'),
      onclick: aiState ? () => location.reload() : turnOnAI });
    aiBar.replaceChildren(button, msg ? el('p', { className: 'small warn', textContent: msg }) : what());
    // Whether the model is already saved needs a library from the network, so the button does not wait for it.
    if (!aiState && await ai.cached()) button.textContent = t('ai.on.saved');
  }
  async function turnOnAI() {
    drawAI({ loading: 0 });
    const ok = await ai.enable(f => drawAI({ loading: f }));
    aiState = ok ? null : 'failed';
    drawAI();
  }

  const chips = qs => el('div', { className: 'chips' },
    qs.map(q => el('button', { className: 'chip', type: 'button', textContent: q, onclick: () => ask(q, true) })));

  // Suggestions for the chosen district and day: in the welcome, or as a divider in an ongoing conversation.
  async function refresh() {
    if (!panel) return;
    const d = await current(), day = getDay(); if (!d) return;
    sel.value = d.id; daySel.value = day;
    if (d.id + day === shown) return;
    shown = d.id + day;
    if (welcome) {
      welcomeChips.replaceChildren(...starterGroups(d, day).map(([title, qs]) => el('div', { className: 'group' }, el('h3', { textContent: title }), chips(qs))));
      return;
    }
    thread.append(el('div', { className: 'divider' }, note(t('ask.now', { d: d.name, day: dayName(day) })), chips(starterQuestions(d, day))));
    thread.lastChild.scrollIntoView({ block: 'end' });
  }

  // own: one of the page's suggested questions, which the rules read reliably, so the (slow) AI need not read it.
  async function ask(question, own = false) {
    if (busy) return;
    busy = true; panel.classList.add('busy'); sendBtn.disabled = true; thread.setAttribute('aria-busy', 'true');
    try { await answer(question, own); } catch (err) { // a file did not load: say so instead of "Looking it up…" for ever
      console.error(err);
      let box = thread.lastElementChild;
      if (!box?.matches('.a') || !box.querySelector('.loading')) thread.append(el('div', { className: 'q', textContent: question }), box = el('div', { className: 'a' }));
      box.replaceChildren(p(t('ask.err')), chips([question]));
    } finally {
      busy = false; panel.classList.remove('busy'); sendBtn.disabled = false; thread.removeAttribute('aria-busy');
    }
  }

  async function answer(question, own) {
    const q0 = question.toLowerCase().replace(/[?!.؟۔]+$/, '').trim();
    // Places (all of them, and provinces) and the day or period named (easy-query.js).
    const selected = getDay();
    let found = await placesIn(q0, getDistrict()), period = await periodIn(q0, selected);
    // A short follow-up ("and Multan?", "what about 2024?", "and the cleanest?") keeps what it does not name.
    const follow = FOLLOW_UP.test(q0) && convo.kind && !['learn', 'none'].includes(convo.kind);
    let inherited = false;
    if (follow) {
      if (!period.named && convo.period?.named) {
        period = convo.period.issue ? tomorrowFrom(selected) : convo.period;
        inherited = true;
      }
      if (!found.ids.length && !found.provinces.length && (convo.places.length > 1 || convo.provinces.length)) {
        found = { ...found, ids: convo.places, provinces: convo.provinces }; inherited = true;
      }
    }
    const said = text => { // an answer that needs no reading from the archive
      if (welcome) { welcome.remove(); welcome = null; }
      const box = el('div', { className: 'a' }, ...text);
      thread.append(el('div', { className: 'q', textContent: question }), box); box.scrollIntoView({ block: 'end' });
    };
    if (period.problem) {
      if (period.problem === 'unclear') return said([p(t('a.period.unclear'))]);
      const a = await archive();
      return said([p(period.problem === 'invalid' ? t('a.period.invalid')
        : t('a.period.outside', { per: periodLabel(period.from, period.to), from: shortDay(a.first), to: shortDay(a.last) }))]);
    }
    // A place that is not in the archive: say so, rather than answer for the district that is selected.
    const comparing = COMPARE.test(q0);
    const against = comparing || /\bthan\b/.test(q0); // names a second place
    const look = (!found.ids.length && !found.provinces.length) || (against && found.ids.length === 1);
    const stranger = look && (period.issue || comparing || !LEARN_CUE.test(q0)) ? await unknownPlace(found.rest.trim(), against) : null;
    if (stranger) {
      const title = s => s.replace(/(^|[\s-])[a-z]/g, c => c.toUpperCase());
      return said(stranger.like
        ? [p(t('a.place.like', { x: title(stranger.name) })), chips([question.replace(new RegExp(stranger.name, 'i'), title(stranger.like))])]
        : [p(t('a.place.unknown', { x: title(stranger.name) })), chips(starterQuestions(await current(), getDay()).slice(0, 2))]);
    }
    if (period.issue && (comparing || found.ids.length > 1 || found.provinces.length))
      return said([p(t('a.chance.fullDay', { day: shortDay(period.from) }) + ' ' + t('a.chance.one'))]);
    // For tomorrow use the reference monitor's district, not a lookup of later readings.
    if (period.issue && found.karachi && !isKarachi(getDistrict())) {
      found.ids = [(await archive()).stations['us-karachi'].d];
    } else if (!period.issue && found.karachi && !isKarachi(getDistrict()) && found.ids.includes(CITY_HOME.Karachi)) {
      let best = null;
      for (const id of ['146', '150', '166', '154', '148', '149', '147']) {
        const s = await rangeSummary(id, period.from, period.to);
        if (!best || s.n > best.n) best = { id, n: s.n };
        if (s.n >= s.total / 2) break;
      }
      if (best.n) found = { ...found, ids: found.ids.map(id => (id === CITY_HOME.Karachi ? best.id : id)) };
    }
    const named = found.ids[0] || null, rest = found.rest;
    const namedDay = !period.issue && period.named && period.from === period.to ? period.from : null;
    // The question already names them, so no "Now asking about" divider.
    if (named && named !== getDistrict()) { shown = named + (namedDay || getDay()); pick(named); }
    if (namedDay && namedDay !== getDay()) { shown = (named || getDistrict()) + namedDay; pickDay(namedDay); }
    const d = await current(), day = period.issue || getDay();
    if (welcome) { welcome.remove(); welcome = null; }
    thread.append(el('div', { className: 'q', textContent: question }));
    const box = el('div', { className: 'a' }, el('p', { className: 'loading', textContent: t(ai.ready() ? 'ai.thinking' : 'ask.looking') }));
    thread.append(box); box.scrollIntoView({ block: 'end' });

    let rule = intent(rest);
    if (period.issue && rule !== 'none') rule = 'chance';
    // The worst or cleanest time in one named place: a summary of that place, over the whole archive if no period is named.
    const ownExtreme = ['worst', 'cleanest'].includes(rule) && found.ids.length === 1 && !comparing && !RANKING.test(rest);
    if (ownExtreme && !period.named) { const a = await archive(); period = { from: a.first, to: a.last, named: true }; }
    const facts = { places: found.ids, provinces: found.provinces, period };
    if (!rule && follow && convo.kind) { rule = ruleOf(convo.kind, convo.order); inherited = true; }
    rule ||= named || namedDay ? 'level' : null;
    // Notes: a "what does … mean / how does … work" question, or one the rules cannot place, may be answered by a note.
    const learnish = LEARN_CUE.test(q0) || rule === 'why';
    // The archive determines the issue, target and text. Neither a matching
    // note nor an optional AI classification may turn it into a daily reading.
    const fixedChance = period.issue || (rule === 'chance' && (period.named || named || own));
    const hits = fixedChance ? [] : await search(question).catch(() => []);
    const strong = hits[0]?.score >= (learnish ? 2 : 4);
    // A note wins over a reading only when nothing else was asked: no rule, a "why", or a "what does … mean"
    // whose rule is just the generic one (words like "air", "AQI", "smog day").
    // Or when it is a "how accurate / what … mean" question that one note matches very closely ("How accurate are the estimate maps?").
    const noteFits = !rule || rule === 'why' || (learnish && (['level', 'chance', 'safe'].includes(rule) || hits[0]?.score >= 6));
    let plan = null;
    // Follow-ups are read by the rules, which carry over the last question's kind; the model tended to restart them.
    if (!fixedChance && ai.ready() && !own && !follow && !hits.some(h => h.title.toLowerCase() === question.trim().toLowerCase())) plan = await ai.classify(question, await hintFor(found, period, day), convo.question);
    if (plan?.type === 'none' && learnish && strong) plan = { ...plan, type: 'learn' };
    // "and Multan?" with nothing before it is still about Multan, not off-topic.
    if (plan?.type === 'none' && named && FOLLOW_UP.test(q0)) plan = null;
    // A note's own title (from the "more notes" buttons) opens that note.
    const exact = hits.find(h => h.title.toLowerCase() === question.trim().toLowerCase());
    let kind = exact ? 'learn' : kindFromAI(plan, rule, facts);
    const dataNamed = !!(named || period.named || found.provinces.length);
    if (!kind) {
      kind = strong && noteFits && (!dataNamed || rule === 'why') ? 'learn' : kindFromRules(rule, facts);
    }
    if (kind === 'why') kind = 'learn';
    if (ownExtreme && kind !== 'learn') kind = period.from === period.to ? 'spots' : 'range';
    // "The air in Punjab in winter 2024": the province's districts, not the one that is selected.
    if (found.provinces.length && !found.ids.length && ['level', 'range', 'safe'].includes(kind)) kind = 'rankp';
    if (comparing && found.ids.length === 1 && kind !== 'learn') kind = 'compare'; // asks for a second place
    const order = plan?.order || (rule === 'cleanest' ? 'cleanest' : 'worst');

    let res, ctx;
    try {
      ctx = {
        pick: async id => { const nd = (await districts()).byId.get(id); shown = id + day; pick(id); ask(Q.level(nd, day), true); },
        suggest: q => ask(q, true),
        pickMonitor: id => pickMonitor(id),
        period, places: found.ids, province: found.provinces[0] || null, order, dataNamed, extreme: ownExtreme,
        horizon: Number(rest.match(/\b(24|72)\s*[-‑–]?\s*(?:h(?:ours?|rs?)?\b|گھنٹ)/)?.[1]) || null,
      };
      if (kind === 'learn') {
        const cands = hits.length ? hits : await search(question);
        // The model chooses only when the search is unsure (no clear winner); it can also say none fits.
        const clear = cands[0]?.score >= 2.5 && cands[0].score >= 1.4 * (cands[1]?.score || 0);
        if (exact) ctx.passageId = exact.id;
        else if (rule === 'why') ctx.passageId = 'causes';
        else if (clear) ctx.passageId = cands[0].id;
        else if (ai.ready() && cands.length) ctx.passageId = await ai.pickPassage(question, cands); // may be "none of these"
        else if (cands[0]?.score >= (learnish ? 2 : 3)) ctx.passageId = cands[0].id;
        ctx.related = cands;
      }
      res = kind ? await ANSWER[kind](d, day, ctx) : { parts: [p(t('ask.sorry'))] };
    } catch (err) {
      console.error(err); res = { parts: [p(t('ask.err'))] };
    }
    if (found.karachi && !['worst', 'cleanest', 'rankp', 'learn', 'none', 'chance'].includes(kind) && isKarachi(d.id) && kind !== 'compare')
      res.parts.push(note(t('a.karachi', { d: d.name })));
    if (!period.issue && NOWISH.test(q0) && kind && !['learn', 'none'].includes(kind))
      res.parts.unshift(note(t('a.fixed', { end: shortDay((await archive()).last), day: dayName(day) })));
    // Don't revive a relative forecast after an unrelated question about the selected day.
    const remembered = period.named || convo.period?.issue ? period : convo.period;
    convo = { question, places: found.ids, provinces: found.provinces, period: remembered, kind, order };

    // Show the computed answer at once; the AI's sentence (if any) is added when it has passed the checks.
    const { byId } = await districts();
    const sumSlot = kind !== 'chance' && (plan || ((follow || own) && ai.ready())) && res.facts && LANG === 'en' ? el('p', { className: 'aisum pending', textContent: t('ai.writing') }) : null;
    const understood = understoodLine(kind, d, day, ctx, found.ids.map(id => byId.get(id)?.name).filter(Boolean), plan || sumSlot, inherited, res);
    const more = kind === 'learn' && res.related?.length
      ? [note(t('a.learn.more')), chips(res.related.slice(0, 3).map(r => r.title))]
      : [note(kind && kind !== 'none' ? t('ask.next') : t('ask.try')), chips(kind && kind !== 'none' ? nextQuestions(kind, d, day) : starterQuestions(d, day))];
    box.replaceChildren(...[understood, sumSlot].filter(Boolean), ...res.parts, ...more);
    box.scrollIntoView({ block: 'start', behavior: 'smooth' });
    if (sumSlot) {
      const summary = await ai.summarize(question, res.facts);
      if (summary) { sumSlot.textContent = summary; sumSlot.classList.remove('pending'); } else sumSlot.remove();
    }
  }

  // "Understood as: Lahore · 1 Dec 2025 to 31 Dec 2025 · a period" so a wrong reading is easy to spot.
  function understoodLine(kind, d, day, ctx, names, plan, inherited, res) {
    if (!kind || kind === 'none') return null;
    const bits = [];
    if (kind === 'learn' && res?.passage?.id === 'causes' && ctx?.dataNamed) bits.push(d.name, ctx.period?.named && ctx.period.from !== ctx.period.to ? periodLabel(ctx.period.from, ctx.period.to) : dayName(day), t('u.why'));
    else if (kind === 'learn') bits.push(t('u.learn'));
    else {
      const per = ctx.period.issue ? t('u.archiveDay', { day: shortDay(day) })
        : ctx.period.named && ctx.period.from !== ctx.period.to ? periodLabel(ctx.period.from, ctx.period.to) : dayName(day);
      const where = ['worst', 'cleanest', 'rankp'].includes(kind) ? (ctx?.province ? province(ctx.province) : t('u.all'))
        : kind === 'compare' ? andList(names) : kind === 'chance' ? CHANCE_CITY[d.id] || d.name : d.name;
      if (where) bits.push(where);
      bits.push(per);
      bits.push(t('u.' + (kind === 'rankp' ? ctx.order : kind === 'mask' ? 'safe' : kind)));
    }
    const line = el('p', { className: 'understood' },
      plan ? el('span', { className: 'aitag', textContent: t('ai.tag'), title: t('ai.tag.title') }) : null,
      el('span', { textContent: t('u.as') + ' ' + bits.join(' · ') + (inherited ? ' ' + t('u.follow') : '') }));
    return line;
  }

  async function hintFor(found, period, day) {
    const { byId } = await districts();
    const names = [...found.ids.map(id => byId.get(id)?.name), ...found.provinces.map(x => x + ' (province)')].filter(Boolean);
    const when = !period.named ? `none named (the chosen day is ${day})` : period.from === period.to ? `one day, ${period.from}` : `a period, ${period.from} to ${period.to}`;
    return `Places found: ${names.length ? names.join(', ') : 'none'}. Date found: ${when}.`;
  }

  return {
    async open() { if (!panel) await build(); await refresh(); focusInput(); },
    changed() { refresh(); },
  };
}
