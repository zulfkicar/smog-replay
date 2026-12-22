// Optional cross-check of the browser engine against every Python operating point.
import test from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { compare, counts, decode, outcome } from '../public/warning-core.mjs';

const read = name => JSON.parse(readFileSync(new URL('../public/full/alert-library/' + name, import.meta.url)));
const series = read('index.json').series.filter(s => s.horizon === 24).map(s => [s, read(s.file)]);
const rows = decode(series);

test('the browser and independent Python sweeps agree at every distinct cutoff', () => {
  const csv = execFileSync(process.env.PYTHON || 'python', ['-B', '-m', 'pipeline.warning_study', '--curve'],
    { encoding: 'utf8', cwd: new URL('../', import.meta.url) });
  const lines = csv.trim().split(/\r?\n/).slice(1);
  for (const [name, sample] of [['Unfilled targets', rows], ['Complete PM inputs', rows.filter(r => !r.filled)]]) {
    const { curve, matches, budget } = compare(sample);
    const expected = lines.filter(line => line.startsWith(name + ',')).slice(1); // drop no-alert sentinel
    assert.equal(curve.length, expected.length);
    for (const [i, pt] of curve.entries()) {
      const actual = [pt.p, pt.fresh, pt.ongoing, pt.falseLow, pt.falseHigh];
      assert.deepEqual(actual, expected[i].split(',').slice(1).map(Number));
    }
    assert.deepEqual(matches.map(pt => pt.fresh + pt.ongoing), budget === 114 ? [634,635] : [354,355,356,357]);
  }
});

test('case outcomes, links and both scopes agree with site records', () => {
  const archive = name => JSON.parse(readFileSync(new URL('../public/full/archive' + name + '.json', import.meta.url)));
  const { stations } = archive('');
  for (const year of [2021, 2022, 2023, 2024, 2025]) {
    const data = archive('-' + year);
    for (const r of rows.filter(r => r.date.startsWith(String(year)))) {
      const key = stations['us-' + r.city.toLowerCase()].d;
      const district = data.districts[key];
      const i = (Date.parse(r.date) - Date.parse(data.days[0])) / 86400000 - district.o;
      assert.ok(Number.isFinite(district.v[i]));
      const [p, y, avg, src] = data.chance[r.city][24][r.date];
      assert.equal(src, 'paper');
      assert.equal(p >= .5, r.p >= .5);
      assert.equal(Boolean(y), r.event);
      assert.ok(Math.abs(avg - r.mean) < .05001);
    }
  }
  assert.equal(rows.length, 2096);
  assert.equal(rows.filter(r => outcome(r, .5) === 'missed').length, 65);
  const example = rows.find(r => r.key === 'Lahore-2021-04-08');
  assert.equal(outcome(example, .5), 'missed');
  assert.equal(outcome(example, .35), 'caught');
});

test('invalid, duplicate and incomplete records cannot silently change the sample', () => {
  assert.throws(() => decode([series[0], series[0]]));
  const fixture = { date: '2024-01-01', mean: 75, past: 75, p: .5, estimated: false, input_estimated: false };
  const single = patch => decode([[{ city: 'lahore', n: 1 }, [{ ...fixture, ...patch }]]]);
  assert.equal(single({ estimated: true }).length, 0);
  assert.throws(() => single({ past: null }));
  assert.throws(() => single({ p: 2 }));
  assert.throws(() => single({ date: '2024-02-31' }));
  assert.throws(() => compare([]));
  const low = single({})[0], high = single({ past: 76 })[0];
  const { curve, matches } = compare([low, high, single({ mean: 76 })[0]]);
  assert.equal(curve.length, 1);
  assert.equal(matches.length, 0);
  assert.equal(counts(curve, .5).alarms, 2);
  assert.equal(counts(curve, .51).alarms, 0);
  assert.equal(outcome(low, .5), 'false');
});
