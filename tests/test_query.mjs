// How the chat reads dates and places. Run: node --test tests/test_query.mjs
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';

globalThis.location = { search: '', href: 'http://localhost/' };
globalThis.fetch = async path => { // the archive files, from disk
  const body = await readFile(new URL('../public/' + path, import.meta.url), 'utf8');
  return { ok: true, json: async () => JSON.parse(body) };
};
const { periodIn, placesIn, unknownPlace } = await import('../public/easy-query.js');
const { chancePeriod, issueHour } = await import('../public/easy-data.js');
const DAY = '2026-12-04';
const period = async q => { const p = await periodIn(q, DAY); return p.problem || (p.named ? p.from + ' ' + p.to : null); };

test('days and periods', async () => {
  for (const [q, want] of Object.entries({
    'lahore on 4 dec 2025': '2025-12-04 2025-12-04',
    'lahore on 4/12/2025': '2025-12-04 2025-12-04', // day first
    'lahore on 13-12-2025': '2025-12-13 2025-12-13',
    'lahore on 12/13/2025': '2025-12-13 2025-12-13', // only possible month first
    'from january to march 2025': '2025-01-01 2025-03-31',
    'between november 2024 and february 2025': '2024-11-01 2025-02-28',
    'between 25 nov and 5 dec 2025': '2025-11-25 2025-12-05',
    'from 25 dec to 5 jan 2026': '2025-12-25 2026-01-05',
    'between 1 and 15 january 2026': '2026-01-01 2026-01-15',
    'from 2023 to 2025': '2023-01-01 2025-12-31',
    'winter 2024-25': '2024-11-01 2025-02-28',
    'in 2026': '2026-01-01 2026-12-07', // cut at the archive's end
    'highest ever': '2018-01-01 2026-12-07',
    'the last 2 weeks': '2026-11-21 2026-12-04',
    'yesterday': '2026-12-03 2026-12-03',
    'کل ہوا کیسی تھی': '2026-12-03 2026-12-03',
    'how was the air': null,
  })) assert.equal(await period(q), want, q);
});

test('dates that do not exist or are not in the archive are reported', async () => {
  for (const q of ['31 feb 2025', '2025-02-31', '2025-13-45', '31/4/2025']) assert.equal(await period(q), 'invalid', q);
  for (const q of ['5 jan 2027', 'in 2017', 'december 2027']) assert.equal(await period(q), 'outside', q);
});

test('tomorrow is a target, not a new issue or a clamped archive day', async () => {
  for (const [issue, target] of [
    ['2024-08-01', '2024-08-02'], ['2024-02-28', '2024-02-29'], ['2024-02-29', '2024-03-01'],
    ['2023-02-28', '2023-03-01'], ['2024-12-31', '2025-01-01'], ['2026-12-07', '2026-12-08'],
  ]) {
    for (const q of ['TOMORROW?', 'tomorow', 'tommorow', 'tomorrow’s forecast', 'tmrw', 'next day',
      'Lahore میں کل سموگ کا کیا امکان ہے؟', 'کل لاہور میں سموگ ہو گی؟', 'کل کراچی میں سموگ رہے گی؟',
      'کَل، اسلام آباد میں اسموگ کا کتنا چانس ہے؟', 'پشاور میں كل دھند ہوگی؟', 'کل کی پیش گوئی',
      'کیا کل سموگ ہو سکتی ہے؟', 'کل سموگ متوقع ہے؟', 'کل سموگ ہونے والی ہے؟', 'کل کی پیشین گوئی',
      'اگلے دن', 'kal smog hogi?', 'kal smog ka kya imkaan hai?', 'tmw', 'tomrrow']) {
      assert.deepEqual(await periodIn(q, issue), { from: target, to: target, named: true, issue }, q);
    }
  }
});

test('past, ambiguous and explicit questions do not borrow a tomorrow issue', async () => {
  for (const q of ['yesterday', 'کل لاہور میں سموگ تھی؟', 'کل سموگ کا امکان کیا تھا؟', 'کیا کل سموگ ہوئی؟',
    'کل ہوا کیسی رہی؟', 'گزشتہ روز', 'kal smog ka chance tha?']) {
    assert.deepEqual(await periodIn(q, '2025-01-01'), { from: '2024-12-31', to: '2024-12-31', named: true }, q);
  }
  for (const q of ['کل؟', 'کل لاہور میں سموگ؟', 'kal', 'day after tomorrow', 'tomorrow, 15 Aug 2024', 'yesterday or tomorrow?'])
    assert.equal((await periodIn(q, '2024-08-01')).problem, 'unclear', q);
  for (const q of ['۲/۸/۲۰۲۴', '۲ اگست، ۲۰۲۴', 'Aug 2, 2024', '2024-08-02',
    '72 hour forecast for Lahore issued on 2 August 2024', '۲۴ گھنٹے کی پیش گوئی ۲ اگست ۲۰۲۴'])
    assert.deepEqual(await periodIn(q, '2024-08-01'), { from: '2024-08-02', to: '2024-08-02', named: true }, q);
  assert.equal((await periodIn('tomorrow, 2/8/2024', '2024-08-01')).issue, '2024-08-01');
  assert.equal((await periodIn('yesterday', '2018-01-01')).problem, 'outside');
  for (const q of ['کلین', 'مشکل', 'tomorrowland']) assert.equal(await period(q), null, q);
});

test('PKT windows use the issue and horizon, not local midnight or the requested date', () => {
  assert.equal(issueHour('2024-08-01'), '08:00');
  assert.equal(chancePeriod('2024-08-01'), '1 Aug 09:00 to 2 Aug 09:00 PKT');
  assert.equal(chancePeriod('2024-02-27', 72), '29 Feb 09:00 to 1 Mar 09:00 PKT');
  assert.equal(chancePeriod('2024-12-31'), '31 Dec 2024 09:00 to 1 Jan 2025 09:00 PKT');
  assert.equal(chancePeriod('2024-12-30', 72), '1 Jan 2025 09:00 to 2 Jan 2025 09:00 PKT');
});

test('places, short names and Urdu names', async () => {
  const id = async q => (await placesIn(q, '044')).ids[0];
  assert.equal(await id('how was di khan'), await id('dera ismail khan'));
  assert.equal(await id('اوکاڑہ میں ہوا'), await id('okara'));
  assert.equal((await placesIn('karachi in 2023', '044')).karachi, true);
  assert.equal((await placesIn('karachi east in 2023', '044')).karachi, false);
  for (const [name, expected] of [['لاهور،', '044'], ['كراچي؟', '146'], ['پشاور۔', '025'],
    ['اسلام آباد', '128'], ['اسلام آباد', '128'], ['اسلاماباد', '128'], ['Islam Abad', '128']])
    assert.equal(await id(name), expected, name);
});

test('a place the archive does not have is noticed', async () => {
  const find = async (q, comparing) => unknownPlace((await placesIn(q, '044')).rest.trim(), comparing);
  assert.deepEqual(await find('how was the air in paris on 4 dec 2025'), { name: 'paris', like: null });
  assert.equal((await find('how was lahor on 4 dec 2026')).like, 'lahore');
  assert.equal((await find('compare lahore and delhi in december 2025', true)).name, 'delhi');
  for (const q of ['how was the air in lahore', 'how was it yesterday', 'how bad was the smog in general', 'which districts were worst in winter 2025',
    'was it safe to run outside in the evening', 'how was the air in december 2025']) assert.equal(await find(q), null, q);
});

test('questions about meanings find the right note', async () => {
  const real = globalThis.fetch;
  globalThis.fetch = async url => ({ json: async () => JSON.parse(await readFile(new URL(url), 'utf8')) });
  const { search } = await import('../public/easy-knowledge.js');
  for (const [q, id] of Object.entries({ 'What does AQI mean?': 'levels', 'AQI کا کیا مطلب ہے؟': 'levels', 'What does PM2.5 mean?': 'pm25',
    'What is a smog day?': 'smogday', 'Where does the data come from?': 'sources', 'How accurate are the estimate maps?': 'estimates' }))
    assert.equal((await search(q))[0].id, id, q);
  globalThis.fetch = real;
});
