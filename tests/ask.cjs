// Run from the project root with Playwright and Chrome: node tests/ask.cjs
// Exercise the real form, chips, shared selection and district card. No model or network access.
const assert = require('node:assert/strict');
const { spawn } = require('node:child_process');
const { once } = require('node:events');
const { chromium } = require('playwright');

const cases = [
  ['Lahore', 'لاہور', '044', '23%'],
  ['Karachi', 'کراچی', '166', '4%'],
  ['Peshawar', 'پشاور', '025', 'under 1%'],
  ['Islamabad', 'اسلام آباد', '128', 'under 1%'],
];
const clean = s => s.replace(/[\u2066\u2069]/g, '');

async function check(page, base) {
  const errors = [];
  page.setDefaultTimeout(6000);
  page.on('pageerror', e => errors.push(e.message));
  page.on('console', msg => { if (msg.type() === 'error') errors.push(msg.text()); });
  await page.addInitScript(() => Object.defineProperty(navigator, 'gpu', { value: undefined }));
  await page.route('**/*', route => {
    if (route.request().url().startsWith(base)) return route.continue();
    errors.push(route.request().url());
    return route.abort();
  });
  const $ = selector => page.locator(selector);
  async function open(lang, day = '2024-08-01', id = '044') {
    const url = base + '?lang=' + lang + '&d=' + id + '&day=' + day + '#ask';
    if (page.url() === url) await page.reload();
    else await page.goto(url);
    await $('.welcome .chip').first().waitFor();
  }
  async function ask(question) {
    const answers = $('.thread .a'), n = await answers.count();
    if (typeof question === 'string') {
      const input = $('.ask form input');
      await input.fill(question);
      await input.press('Enter');
    } else await question.click();
    await answers.nth(n).waitFor();
    await $('.thread:not([aria-busy])').waitFor();
    assert.equal(await answers.count(), n + 1);
    return clean(await answers.nth(n).innerText());
  }
  async function selected(day, id) {
    assert.equal(await $('#askday').inputValue(), day);
    assert.equal(await $('#dsel').inputValue(), day);
    assert.equal(await $('#askd').inputValue(), id);
    const url = new URL(page.url());
    assert.equal(url.searchParams.get('day'), day);
    assert.equal(url.searchParams.get('d'), id);
  }
  for (const lang of ['en', 'ur']) {
    const ur = lang === 'ur';
    await page.setViewportSize({ width: ur ? 375 : 1100, height: 850 });
    await open(lang);
    for (const [city, native, id, display] of cases) {
      const pct = ur && display === 'under 1%' ? '1% سے کم' : display;
      const period = ur ? '1 اگست صبح 9 بجے سے 2 اگست صبح 9 بجے تک' : '1 Aug 09:00 to 2 Aug 09:00 PKT';
      const expected = ur
        ? '2 اگست، 2024 کے پورے دن کے لیے سموگ کا امکان نہیں بتایا گیا۔ پاکستانی وقت کے مطابق ' + period + ' سموگ کا امکان ' + pct + ' تھا۔'
        : 'The archive has no full-day smog probability for 2 Aug 2024. The chance was ' + pct + ' for ' + period + '.';
      const q = ur ? city + ' میں کل سموگ کا کیا امکان ہے؟' : 'What is the chance of smog in ' + city + ' tomorrow?';
      const answer = await ask(q);
      await selected('2024-08-01', id);
      assert.ok(answer.includes(expected), answer);
      assert.match(answer, ur ? /1 اگست، 2024/ : /1 Aug 2024/);
      assert.match(answer, ur ? /صبح 8 بجے/ : /Issued at 08:00 PKT/);
      assert.equal(answer.match(/%/g)?.length, 1, answer);
      assert.doesNotMatch(answer, /µg|AQI|73\.3|72 h|72 گھنٹے|27%|25%|outcome|نتیجہ/i);
      const last = $('.thread .a').last();
      assert.equal(await last.locator('.aisum, .rank, .kb').count(), 0);
      assert.deepEqual((await last.locator('p:not([class])').allTextContents()).map(clean), [expected]);
      const card = $('#dcard .row').filter({ hasText: city });
      await card.waitFor({ state: 'attached' });
      assert.ok(clean(await card.locator('b').textContent()).includes(pct));
      assert.equal(await card.locator('span.small').first().textContent(), period);
      const status = await card.locator('.tag').textContent();
      const scope = clean(await card.locator('span').first().textContent()).replace(status, '').trim();
      assert.ok(answer.includes(scope + ' · ' + status), answer);
      assert.match(scope, city === 'Islamabad' ? /Embassy|سفارت/ : /Consulate|قونصل/);
      assert.match(status, /Held out|تربیت میں شامل نہیں/);
      const variant = ur ? 'کیا کل ' + native + ' میں اسموگ ہوگی؟' : 'Will it be smoggy in ' + city + ' tommorow?';
      assert.equal(await ask(variant), answer);
      // Fresh conversation: resolve "my district" from the chosen location, not a previous message.
      await open(lang, '2024-08-01', id);
      const implicit = ur ? 'میرے ضلع میں کل سموگ کا کیا امکان ہے؟'
        : 'What is the chance of smog in my district tomorrow?';
      assert.equal(await ask(implicit), answer);
      assert.equal(await ask(ur ? 'کل سموگ ہو گی؟' : 'Smog tomorrow?'), answer);
      await selected('2024-08-01', id);
      console.log(lang, city, expected);
    }
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));

    await open(lang);
    const chip = $('.welcome .chip').filter({ hasText: ur ? /کل / : /tomorrow/ });
    const viaChip = await ask(chip);
    assert.match(viaChip, ur ? /پورے دن.*23%/s : /full-day.*23%/s);
    assert.match(await ask(ur ? 'اور کراچی؟' : 'And Karachi?'), ur ? /پورے دن.*4%/s : /full-day.*4%/s);
    await selected('2024-08-01', '166');
    assert.match(await ask(ur ? 'کل؟' : 'kal?'), /تاریخ واضح نہیں|date is unclear/);
    await selected('2024-08-01', '166');
    const explicit = await ask(ur ? '۲ اگست ۲۰۲۴ کو لاہور میں سموگ کا امکان کیا تھا؟' : 'Chance of smog in Lahore on 2/8/2024?');
    assert.match(explicit, /27%/);
    assert.doesNotMatch(explicit, /full-day|پورے دن/);
    await selected('2024-08-02', '044');
    const past = await ask(ur ? 'لاہور میں کل سموگ کا کیا امکان تھا؟' : 'Chance of smog in Lahore yesterday?');
    assert.match(past, /23%/);
    assert.match(past, /73\.3/); // Outcome belongs only to the explicit retrospective replay.
    await selected('2024-08-01', '044');
    assert.match(await ask(ur ? 'اور کل کیا امکان ہے؟' : 'And tomorrow?'), ur ? /پورے دن.*23%/s : /full-day.*23%/s);
    await selected('2024-08-01', '044');

    for (const [day, target] of [['2024-07-31', /1 Aug 2024|1 اگست، 2024/], ['2024-12-31', /1 Jan 2025|1 جنوری، 2025/],
      ['2026-12-07', /8 Dec 2026|8 دسمبر، 2026/]]) {
      await open(lang, day);
      const missing = await ask(ur ? 'کل لاہور میں سموگ کا کیا امکان ہے؟' : 'Smog in Lahore tomorrow?');
      assert.match(missing, target);
      assert.match(missing, /No 24 h forecast|24 گھنٹے کی پیش گوئی ریکارڈ میں نہیں/);
      assert.doesNotMatch(missing, /%|AQI|µg/);
      await selected(day, '044');
    }
    await open(lang, '2021-01-01');
    const only72 = await ask(ur ? 'کل سموگ ہوگی؟' : 'Tomorrow?');
    assert.match(only72, /2 Jan 2021|2 جنوری، 2021/);
    assert.match(only72, /Only the 72 h|صرف 72 گھنٹے/);
    assert.match(only72, /98%/);
    assert.match(only72, /3 Jan 09:00 to 4 Jan 09:00 PKT|3 جنوری صبح 9 بجے سے 4 جنوری صبح 9 بجے تک/);
    assert.doesNotMatch(only72, /149\.6|µg/);
    await selected('2021-01-01', '044');
    await open(lang, '2024-02-29', '025');
    const leap = await ask(ur ? 'کل سموگ ہو گی؟' : 'Will there be smog tomorrow?');
    assert.match(leap, /43%/);
    assert.match(leap, /29 Feb 09:00 to 1 Mar 09:00 PKT|29 فروری صبح 9 بجے سے 1 مارچ صبح 9 بجے تک/);
    await selected('2024-02-29', '025');
    console.log(lang, 'suggestions, follow-ups, explicit/past dates, gaps, 72 h only and leap day passed');
  }
  await open('en', '2024-12-30');
  const later = await ask('What about the 72-hour forecast for tomorrow in Lahore?');
  assert.match(later, /full-day.*31 Dec 2024.*72 h.*95%.*1 Jan 2025 09:00 to 2 Jan 2025 09:00 PKT/s);
  assert.doesNotMatch(later, /99%|299\.4|µg/);
  await selected('2024-12-30', '044');
  await open('ur', '2026-12-06');
  const forward = await ask('کل کراچی میں سموگ کا امکان؟');
  assert.match(forward, /7 دسمبر، 2026.*1%.*AirGradient.*ماڈل کی ترتیب کے بعد/s);
  assert.doesNotMatch(forward, /20%|µg/);
  const distant = await ask('کل کراچی میں سموگ کا امکان، ۷۲ گھنٹے کی پیش گوئی؟');
  assert.match(distant, /8 دسمبر صبح 9 بجے سے 9 دسمبر صبح 9 بجے تک.*20%/s);
  await selected('2026-12-06', '166');
  await open('en', '2026-12-04');
  assert.match(await ask('Latest forecast for Lahore tomorrow?'), /over 99%.*AirGradient.*tuned on these weeks/s);
  const no72 = await ask('72 h chance of smog tomorrow?');
  assert.match(no72, /No 72 h forecast/);
  assert.doesNotMatch(no72, /%/);
  await selected('2026-12-04', '044');
  console.log('72 h across New Year, tuning and post-tuning issues passed');

  await open('en', '2022-04-01', '128');
  const gap = await ask('Tomorrow in Islamabad?');
  assert.match(gap, /full-day.*2 Apr 2022.*3%.*US Embassy Islamabad monitor/s);
  assert.doesNotMatch(gap, /AQI|µg|Incomplete|outcome|Previous/);
  await selected('2022-04-01', '128');
  await open('en');
  const other = await ask('Smog in Multan tomorrow?');
  assert.match(other, /full-day.*only worked out/s);
  assert.doesNotMatch(other, /%/);
  await selected('2024-08-01', '049');
  const switched = await ask($('.thread .chip').filter({ hasText: 'See Karachi' }));
  assert.match(switched, /archive date: 1 Aug 2024.*full-day.*4%.*Consulate Karachi/s);
  await selected('2024-08-01', '166');
  assert.match(await ask('What was the 72 hour forecast for Lahore on 2 August 2024?'), /72 h forecast gave 34% for 4 Aug 09:00 to 5 Aug 09:00 PKT/);
  await selected('2024-08-02', '044');
  assert.match(await ask('What was the forecast for Lahore on 1 August 2024?'), /Issued at 08:00.*23%/s);
  await selected('2024-08-01', '044');
  console.log('Missing district reading, city suggestions and explicit issue dates passed');

  assert.match(await ask('And tomorrow?'), /full-day.*23%/s);
  await $('#askday').fill('2024-08-02');
  await selected('2024-08-02', '044');
  const changed = await ask('And Lahore?');
  assert.match(changed, /archive date: 2 Aug 2024.*full-day.*3 Aug 2024.*27%/s);
  assert.doesNotMatch(changed, /23%|34%|µg/);
  await selected('2024-08-02', '044');
  await ask('How was the air in Lahore?');
  assert.doesNotMatch(await ask('And Islamabad?'), /full-day/);
  assert.doesNotMatch(await ask('Will it rain in Lahore tomorrow?'), /%|AQI|µg/);
  console.log('Manual selection re-anchors tomorrow; unrelated questions do not inherit it');

  // Deliberately wrong classification and summary, with no WebGPU or model download.
  await page.route('**/easy-ai.js', route => route.fulfill({ contentType: 'text/javascript', body: [
    'window.calls = []; export const supported = () => true, ready = () => true, wanted = () => false, onLost = () => {};',
    'export const classify = () => { calls.push("classify"); return { type: "day" }; };',
    'export const summarize = () => { calls.push("summarize"); return "A current forecast for the whole day"; };',
  ].join('\n') }));
  for (const lang of ['en', 'ur']) {
    await open(lang);
    const typed = await ask(lang === 'en' ? 'Explain the chance of smog in Lahore tomorrow' : 'کل لاہور میں سموگ کا امکان کیا ہے؟');
    assert.match(typed, /full-day.*23%|پورے دن.*23%/s);
    assert.doesNotMatch(typed, /current forecast|73\.3|27%|AQI|µg/);
    await $('.newchat').click();
    assert.equal(await ask($('.welcome .chip').filter({ hasText: /tomorrow|کل / })), typed);
    assert.deepEqual(await page.evaluate(() => window.calls), []);
    await ask('Air quality in Lahore?'); // control: the stub is really active
    assert.deepEqual(await page.evaluate(() => window.calls), ['classify']);
  }
  console.log('AI cannot reclassify or rewrite tomorrow answers');
  assert.deepEqual(errors, []);
}

async function run() {
  const server = spawn(process.env.PYTHON || 'python', ['-B', 'serve.py', '0'],
    { stdio: ['ignore', 'pipe', 'ignore'], windowsHide: true });
  let browser;
  try {
    const [line] = await once(server.stdout, 'data');
    const base = line.toString().match(/http:\/\/127\.0\.0\.1:\d+\//)[0];
    browser = await chromium.launch({ channel: 'chrome', headless: true, args: ['--disable-background-networking', '--disable-gpu'] });
    await check(await browser.newPage({ timezoneId: 'America/Los_Angeles', reducedMotion: 'reduce' }), base);
  } finally {
    await browser?.close();
    server.kill();
  }
}
run().catch(e => { console.error(e); process.exitCode = 1; });
