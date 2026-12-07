"""Recompute scores from the paired ledger and forecast inputs without training."""
from winter_inputs import *
import csv,math,statistics
D=cache/'dispersion'
rows=list(csv.DictReader((D/'karachi-ledger.csv').open()));results=json.loads((base/'public/full/karachi-dispersion.json').read_bytes())
hold=json.loads((D/'holdout.json').read_bytes())
old=list(csv.DictReader((cache/'held-out-predictions.csv').open()))
assert not (set(hold['eligible'])&{r['site'] for r in old})
assert not any(r['city']=='karachi' and r['winter']=='2025' for r in old)
assert len(rows)==results['pooled']['n']==len(set((r['target_pkt_date'],r['site']) for r in rows))
days={s['id']:{t:v for t,n,v in s['days']} for s in hold['stations']}
from datetime import timedelta
for r in rows:
    t=r['target_pkt_date'];k=r['site'];dt=date.fromisoformat(t)
    assert '2025-12-01'<=t<'2026-03-01' and float(r['y'])==days[k][t] and math.isclose(float(r['p']),days[k][(dt-timedelta(days=1)).isoformat()])
    src=json.loads((D/(t+'.json')).read_bytes())
    assert src['init']==(dt-timedelta(days=1)).strftime('%Y%m%d00') and math.isclose(float(r['height']),src['cells']['karachi']['value'])
for k in ['p','temp','wind','height_model','both']:
    assert abs(statistics.mean(abs(float(r[k])-float(r['y'])) for r in rows)-results['pooled'][k])<.00051
print('PASS disjoint test, matched unique rows, exact truth/persistence/forecast-height join, all five pooled scores.')
