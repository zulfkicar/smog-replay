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

test('places, short names and Urdu names', async () => {
  const id = async q => (await placesIn(q, '044')).ids[0];
  assert.equal(await id('how was di khan'), await id('dera ismail khan'));
  assert.equal(await id('اوکاڑہ میں ہوا'), await id('okara'));
  assert.equal((await placesIn('karachi in 2023', '044')).karachi, true);
  assert.equal((await placesIn('karachi east in 2023', '044')).karachi, false);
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
