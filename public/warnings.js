import { $, el } from './easy-ui.js';
import { LANG, RTL, setLang, iso } from './easy-i18n.js';
import { load, shortDay, chancePeriod, chanceSource } from './easy-data.js';
import { cities, decode, compare, counts, outcome } from './warning-core.mjs';

const say = (en, ur) => RTL ? ur : en;
const text = (id, value) => { $('#' + id).textContent = value; };
const number = n => n.toLocaleString('en-GB');
const rate = (n, d) => d ? iso(Number((n * 100 / d).toFixed(1)) + '%') : '—';
const percent = p => p > 0 && p < .00001 ? '<0.001%' : p < 1 && p > .99999 ? '>99.999%' : Number((p * 100).toFixed(3)) + '%';
const pm = n => iso(n.toFixed(1) + ' µg/m³');
const option = (value, label) => el('option', { value, textContent: label });
const labels = {
  missed: say('Missed crossings', 'نئی سموگ کی چھوٹی ہوئی پیشگوئیاں'),
  lost: say('Missed continuations', 'جاری سموگ کی چھوٹی ہوئی پیشگوئیاں'),
  false: say('False alarms', 'غلط انتباہ'),
  caught: say('Crossings caught', 'نئی سموگ کے درست انتباہ'),
  kept: say('Continuations caught', 'جاری سموگ کے درست انتباہ'),
  quiet: say('Correct non-alerts', 'درست طور پر انتباہ نہیں دیا'),
  all: say('All forecasts', 'تمام پیشگوئیاں'),
};
const verdict = {
  missed: say('Missed crossing', 'اوسط حد سے بڑھی، انتباہ نہیں دیا'),
  lost: say('Missed continuation', 'اوسط حد سے اوپر رہی، انتباہ نہیں دیا'),
  false: say('False alarm', 'غلط انتباہ'),
  caught: say('Crossing caught', 'حد عبور کرنے کا درست انتباہ'),
  kept: say('Continuation caught', 'حد سے اوپر رہنے کا درست انتباہ'),
  quiet: say('Correct non-alert', 'درست طور پر انتباہ نہیں دیا'),
};

document.documentElement.lang = LANG;
document.documentElement.dir = RTL ? 'rtl' : 'ltr';
text('title', say('Warning explorer', 'سموگ کی پیشگوئیوں کا جائزہ'));
document.title = $('#title').textContent + ' · Smog Replay';
text('language', say('اردو', 'English'));
$('#language').lang = RTL ? 'en' : 'ur';
$('#language').onclick = () => setLang(RTL ? 'en' : 'ur');
text('data', say('Archive data', 'ریکارڈ کا ڈیٹا'));
for (const link of document.querySelectorAll('nav a')) link.search = '?lang=' + LANG;
text('cityLabel', say('City', 'شہر'));
text('completeLabel', say('Complete PM inputs only', 'صرف مکمل سابقہ پیمائشیں'));
text('loading', say('Loading reference forecasts…', 'پیشگوئیاں لوڈ ہو رہی ہیں…'));
text('retry', say('Try again', 'دوبارہ کوشش کریں'));
text('caught', say('Share of events caught', 'درست انتباہ کی شرح'));
text('newLabel', say('New crossings', 'حد عبور کی'));
text('contLabel', say('Continuations', 'حد سے اوپر رہی'));
text('cutLabel', say('Alert at or above', 'اس امکان یا اس سے زیادہ پر انتباہ'));
text('reset', say('Reset to 50%', 'واپس ⁦50%⁩ پر'));
text('result', say('24-hour results', '24 گھنٹے کے نتائج'));
text('model', say('Model', 'ماڈل'));
text('repeat', say('Persistence', 'پچھلی حالت'));
text('baseline', say('Persistence repeats the previous 24-hour state. An event means a PM2.5 average above 75 µg/m³.',
  'موازنے میں پچھلے 24 گھنٹوں کی حالت دہرائی گئی ہے۔ سموگ کی حد ⁦75 µg/m³⁩ سے زیادہ اوسط ہے۔'));
text('filterLabel', say('Show cases', 'پیشگوئیاں چنیں'));
text('prev', say('Previous', 'پچھلے'));
text('next', say('Next', 'اگلے'));
text('method', say('How to read the comparison', 'اس موازنے کو کیسے پڑھیں؟'));
text('definitions', say('The curves show the share of events caught at each cutoff. A new crossing starts at or below 75. A continuation starts above 75. An alert requires a probability at least as high as the cutoff. Percentages are rounded for display only. The buttons match persistence using known outcomes. More than one cutoff can match when another hit adds no false alarm. These are retrospective comparisons.',
  'لکیریں ہر حد پر درست شناخت ہونے والے واقعات کی شرح دکھاتی ہیں۔ نئی سموگ سے پہلے اوسط 75 یا کم تھی، جاری سموگ سے پہلے 75 سے زیادہ۔ فیصلہ اصل امکان پر ہوتا ہے۔ دکھائے گئے فیصد قریب ترین عدد تک ہیں۔ اگر ایک مزید درست انتباہ سے غلط انتباہ کی تعداد نہ بڑھے تو کئی حدوں پر موازنہ ممکن ہے۔ یہ موازنہ ماضی کے نتائج سے نکالا گیا ہے۔'));
text('source', say('US embassy and consulate monitors via OpenAQ. Forecasts issued at 08:00 PKT cover 09:00 to 09:00 the next morning. The preceding mean ends at 08:00. Only unfilled outcomes count. The optional filter removes any filled PM inputs in the previous 72 hours. No 2026 tuning records or live warnings.',
  'امریکی سفارت خانے اور قونصل خانوں کے مانیٹر، بذریعہ OpenAQ۔ پچھلی اوسط صبح 8 بجے تک ہے۔ صبح 8 بجے کی پیشگوئی صبح 9 سے اگلی صبح 9 بجے تک کی ہے۔ صرف مکمل نتائج شامل ہیں۔ فلٹر پچھلے 72 گھنٹوں میں تخمینے والی پیمائشیں نکال دیتا ہے۔ 2026 کا تجربہ شامل نہیں۔'));

const params = new URLSearchParams(location.search);
const city = $('#city'), complete = $('#complete'), filter = $('#filter'), slider = $('#cut');
city.append(option('', say('All four cities', 'چاروں شہر')), ...cities.map(c => option(c, c)));
if (cities.includes(params.get('city'))) city.value = params.get('city');
complete.checked = params.get('complete') === '1';
for (const [id, label] of Object.entries(labels)) filter.append(option(id, label));
if (Object.hasOwn(labels, params.get('show'))) filter.value = params.get('show');
let cutoff = Number(params.get('p'));
if (!params.get('p')?.trim() || !(cutoff >= 0 && cutoff <= 1)) cutoff = .5;
let all, stations, sample, result, selected, visible, start = 0;
const size = 5;
const mobile = matchMedia('(max-width: 780px)');

function remember() {
  const query = new URLSearchParams({ lang: LANG, p: String(cutoff), show: filter.value });
  if (city.value) query.set('city', city.value);
  if (complete.checked) query.set('complete', '1');
  if (selected) query.set('case', selected.key);
  history.replaceState(null, '', '?' + query);
}

// Chart coordinates run from 0 to 100 regardless of text direction.
function plot() {
  const root = $('#plot');
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('viewBox', '0 0 100 100');
  svg.setAttribute('preserveAspectRatio', 'none');
  root.replaceChildren(svg);
  const draw = (tag, attrs) => {
    const node = document.createElementNS(svg.namespaceURI, tag);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
    svg.append(node);
  };
  for (const k of [0, 25, 50, 75, 100]) {
    draw('line', { x1: 0, x2: 100, y1: k, y2: k, class: 'grid' });
    root.append(el('span', { className: 'y', style: 'top:' + k + '%', textContent: (100-k) + '%' }),
      el('span', { className: 'x', style: 'left:' + k + '%', textContent: k + '%' }));
  }
  for (const field of ['ongoing', 'fresh']) {
    if (!result[field]) continue;
    let d = 'M100 100';
    for (const point of result.curve) d += 'H' + point.p*100 + 'V' + (100 - 100*point[field]/result[field]);
    draw('path', { d: d + 'H0', class: field });
  }
  root.append(el('div', { id: 'cursor' }, ...['ongoing', 'fresh'].map(field => el('i', { className: field }))));
}

function chooseSample(initial = false) {
  sample = all.filter(r => (!city.value || r.city === city.value) && (!complete.checked || !r.filled));
  result = compare(sample);
  text('sample', say('2021–2025  ·  ' + number(sample.length) + ' archived forecasts',
    '2021 سے 2025  ·  ' + number(sample.length) + ' پیشگوئیاں'));
  plot();
  text('match', say('Match ' + result.budget + ' false alarms', result.budget + ' غلط انتباہ کے برابر موازنہ'));
  $('#choices').replaceChildren(...result.matches.map(point => el('button', {
    className: 'chip', type: 'button', textContent: iso(percent(point.p)) + ' · ' +
      (point.fresh + point.ongoing) + say(' hits', ' درست انتباہ'), title: 'p ≥ ' + point.p,
    onclick: () => update(point.p),
  })));
  // On a scope change, retain the numeric cutoff and start a new case list.
  selected = initial ? sample.find(r => r.key === params.get('case')) : null;
  update(cutoff);
}

function update(p) {
  cutoff = p;
  slider.value = String(100*p);
  slider.setAttribute('aria-valuetext', percent(p));
  text('value', percent(p));
  const point = counts(result.curve, p);
  const hits = point.fresh + point.ongoing;
  const cursor = $('#cursor');
  cursor.style.left = p*100 + '%';
  for (const [field, name] of [['fresh', 'newRate'], ['ongoing', 'contRate']]) {
    text(name, rate(point[field], result[field]));
    const mark = cursor.querySelector('.' + field);
    mark.hidden = !result[field];
    if (result[field]) mark.style.top = (100 - point[field]*100/result[field]) + '%';
  }
  const row = (label, a, b) => el('tr', {}, el('th', { scope: 'row', textContent: label }),
    ...[a, b].map(value => el('td', { dir: 'ltr', textContent: value })));
  $('#comparison').replaceChildren(
    row(labels.caught, point.fresh + ' / ' + result.fresh, '0 / ' + result.fresh),
    row(labels.kept, point.ongoing + ' / ' + result.ongoing, result.ongoing + ' / ' + result.ongoing),
    row(say('All misses', 'کل چھوٹے ہوئے واقعات'), result.fresh + result.ongoing - hits, result.fresh),
    row(labels.false, point.alarms, result.budget));
  [...$('#choices').children].forEach((b, i) => b.setAttribute('aria-pressed', String(result.matches[i].p === p)));
  text('trade', result.matches.length ? say(
    'False alarms now · ' + point.falseLow + ' after a mean ≤75 and ' + point.falseHigh + ' after a mean >75.',
    'اس حد پر ' + point.falseLow + ' غلط انتباہ 75 یا کم اوسط کے بعد اور ' + point.falseHigh + ' زیادہ اوسط کے بعد آئے۔')
    : say('Tied scores prevent an exact match.', 'برابر امکانات کی وجہ سے عین موازنہ ممکن نہیں۔'));
  listCases();
}

function listCases() {
  visible = sample.filter(r => filter.value === 'all' || outcome(r, cutoff) === filter.value);
  if (!selected) selected = visible[0];
  start = Math.max(0, Math.floor(visible.indexOf(selected) / size) * size);
  renderCases();
}

function renderCases() {
  text('caseHeading', say('Replay cases', 'ریکارڈ دیکھیں') + ' · ' + number(visible.length));
  const rows = visible.slice(start, start + size);
  $('#rows').replaceChildren(...rows.map(r => el('button', {
    type: 'button', className: 'issue', ariaPressed: String(r === selected),
    onclick: e => {
      selected = r;
      for (const button of $('#rows').children) button.setAttribute('aria-pressed', String(button === e.currentTarget));
      detail();
      if (mobile.matches) $('#case').focus();
    },
  }, el('strong', { textContent: r.city }), el('span', { textContent: shortDay(r.date) }),
  el('span', { dir: 'ltr', textContent: percent(r.p) }))));
  if (!rows.length) $('#rows').append(el('p', { className: 'empty' },
    say('No cases match this filter. ', 'اس انتخاب میں کوئی ریکارڈ نہیں۔ '),
    el('button', { type: 'button', className: 'link', textContent: labels.all, onclick: () => {
      filter.value = 'all'; listCases(); filter.focus();
    } })));
  $('#prev').disabled = start === 0;
  $('#next').disabled = start + size >= visible.length;
  text('page', rows.length ? iso((start+1) + '–' + (start+rows.length) + ' / ' + visible.length) : '0');
  detail();
}

function detail() {
  remember();
  const box = $('#case'), r = selected;
  if (!r) { box.replaceChildren(); return; }
  const station = stations['us-' + r.city.toLowerCase()];
  const { scope } = chanceSource(r.city, r.date, 'paper');
  const line = (label, v) => el('div', {}, el('dt', { textContent: label }), el('dd', { textContent: v }));
  const call = r.p >= cutoff ? say('Alert', 'انتباہ') : say('No alert', 'کوئی انتباہ نہیں');
  const href = './?' + new URLSearchParams({ d: station.d, day: r.date, lang: LANG }) + '#districts';
  box.replaceChildren(
    el('p', { className: 'small', textContent: scope }),
    el('h3', { textContent: shortDay(r.date) + ' · ' + verdict[outcome(r, cutoff)] }),
    el('p', { className: 'small', textContent: chancePeriod(r.date) + say('', ' (پاکستانی وقت)') }),
    el('dl', {}, line(say('Forecast', 'پیشگوئی'), iso(percent(r.p)) + ' · ' + call),
      line(say('Previous 24 h', 'پچھلے 24 گھنٹے'), pm(r.past)),
      line(say('Target 24 h', 'اگلے 24 گھنٹے'), pm(r.mean)),
      line(say('Persistence', 'پچھلی حالت'), r.high ? say('Alert', 'انتباہ') : say('No alert', 'کوئی انتباہ نہیں'))),
    el('p', { className: 'small', textContent: r.filled ? say('Some PM inputs were filled.', 'کچھ پیمائشوں کی جگہ تخمینے استعمال ہوئے۔')
      : say('Complete PM inputs', 'تمام پیمائشیں دستیاب ہیں') }),
    el('a', { className: 'btn dark', href, textContent: say('Open district replay →', 'ضلع دیکھیں ←') }));
  if (!visible.includes(r)) box.prepend(el('p', { className: 'changed', textContent:
    say('Selected case now falls outside the filter.', 'منتخب ریکارڈ اب اس فہرست سے باہر ہے۔') }));
}

async function startExplorer() {
  city.disabled = complete.disabled = true;
  $('#failure').hidden = true;
  $('#loading').hidden = false;
  try {
    const dir = 'full/alert-library/';
    const index = await load(dir + 'index.json');
    const files = index.series.filter(s => s.horizon === 24);
    if (files.length !== 5 || files.some(s => !/^(lahore|islamabad(_extension)?|karachi|peshawar)-24\.json$/.test(s.file)))
      throw Error('Unexpected manifest');
    all = decode(await Promise.all(files.map(async s => [s, await load(dir + s.file)])));
    stations = (await load('full/archive.json')).stations;
    if (all.length !== 2096 || cities.some(c => !stations['us-' + c.toLowerCase()]?.d ||
        !all.some(r => r.city === c && !r.filled))) throw Error('Incomplete reference archive');
    chooseSample(true);
    city.disabled = complete.disabled = false;
    $('#ready').hidden = false;
  } catch (error) {
    console.error(error);
    $('#failure').hidden = false;
    $('#failure p').textContent = say('Cannot verify the local archive. Check the files and retry.',
      'مقامی ریکارڈ کی تصدیق نہیں ہوئی۔ فائلیں دیکھ کر دوبارہ کوشش کریں۔');
  } finally { $('#loading').hidden = true; }
}
$('#retry').onclick = () => location.reload();
for (const input of [city, complete]) input.onchange = () => { if (result) chooseSample(); };
slider.oninput = () => {
  const next = Math.round(Number(slider.value)) / 100;
  if (next !== cutoff) update(next);
};
$('#reset').onclick = () => update(.5);
filter.onchange = () => { selected = null; listCases(); };
function page(delta) {
  start += delta;
  selected = visible[start];
  renderCases();
  $('#rows button').focus();
}
$('#prev').onclick = () => page(-size);
$('#next').onclick = () => page(size);
startExplorer();
