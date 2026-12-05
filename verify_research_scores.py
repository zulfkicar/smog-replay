"""Independent stdlib verification of the README research assets; no private caches or fitting."""
from pathlib import Path
from statistics import mean
import csv,json,math,struct
base=Path(__file__).resolve().parent;assets=base/'docs/research'
rows=list(csv.DictReader((assets/'challenger-pairs.csv').open()));idx={(r['day'],r['site']):r for r in rows};assert len(idx)==len(rows)==616
root=base/'public/holdout-data';catalog=json.loads((root/'catalog.json').read_bytes());support=set()
for day,f in catalog['days'].items():
    for r in json.loads((root/f).read_bytes()):
        k=(day,r['site']);support.add(k);a=idx[k];assert catalog['stations'][r['site']]['city']==a['city']
        for key in ['y','p','temp','wind']:assert math.isclose(float(a[key]),r[key],abs_tol=1e-8)
assert support==set(idx)
scores=list(csv.DictReader((assets/'model-scores.csv').open()))
for s in scores:
    sample=[r for r in rows if s['sample']=='Pooled' or r['city']+' '+r['winter']==s['sample']]
    y=[float(r['y']) for r in sample];err=[float(r[s['model']])-v for r,v in zip(sample,y)];avg=mean(y);sq=sum(e*e for e in err)
    assert len(sample)==int(s['n']);actual=[mean(map(abs,err)),math.sqrt(sq/len(y)),1-sq/sum((v-avg)**2 for v in y)]
    for k,v in zip(['mae','rmse','r2'],actual):assert abs(v-float(s[k]))<1e-6
for name in ['forecast-curves','error-curves']:
    b=(assets/(name+'.png')).read_bytes();assert b[:8]==b'\x89PNG\r\n\x1a\n' and min(struct.unpack('>II',b[16:24]))>=500
print('Verified',len(scores),'score rows, all 616 forecast/observation identities and both figure assets.')
