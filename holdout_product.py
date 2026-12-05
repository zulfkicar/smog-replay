"""Repackage previously scored station-days, without fitting or issuing forecasts."""
import csv,hashlib,json,math
from collections import defaultdict
from pathlib import Path
from station_export import packed,write
root=Path(__file__).resolve().parent;pub=root/'public';cache=root/'winter-cache';dest=pub/'holdout-data'
def build():
    dest.mkdir(exist_ok=True)
    meta=json.loads((pub/'full/stations.json').read_bytes())['meta'];roster={};days=defaultdict(list);sources={};seen=set()
    files=[('Karachi',cache/'dispersion/karachi-ledger.csv'),('Rawalpindi',cache/'coverage-gate/paired.csv')]
    for city,prefix in [('Faisalabad',''),('Multan','multan-')]:
        files.extend((city,p) for p in sorted((cache/'frozen-wind').glob(prefix+'20??-12-01-matched.csv')))
    for city,p in files:
        sources[p.name]=hashlib.sha256(p.read_bytes()).hexdigest()
        rows=list(csv.DictReader(p.open(encoding='utf8')))
        if city in ['Karachi','Rawalpindi']:
            report=json.loads((pub/'full'/('karachi-dispersion.json' if city=='Karachi' else 'coverage-wind.json')).read_bytes())['pooled']
        else:
            period=p.name.removeprefix('multan-')[:10]
            report=next(t for t in json.loads((pub/'full'/(city.lower()+'-wind.json')).read_bytes())['periods'] if t['begin']==period)
            report={**report['mae'],'n':report['n']}
        assert len(rows)==report['n']
        for k in ['temp','p','wind']:
            assert abs(sum(abs(float(r[k])-float(r['y'])) for r in rows)/len(rows)-report[k])<.00051
        for r in rows:
            id=r['site'];day=r.get('day') or r['target_pkt_date'];assert (id,day) not in seen;seen.add((id,day))
            s=meta[id];assert s['city']==city and all(isinstance(s[k],(int,float)) for k in ['lat','lon'])
            roster[id]={k:s[k] for k in ['city','name','lat','lon']}
            vals={k:float(r[k]) for k in ['y','temp','wind','p']};assert all(math.isfinite(v) for v in vals.values())
            days[day].append(dict(site=id,day=day,kind='retrospective',issued=None,settled=None,cams=None,season=None,hours=None,camsRetrieved=None,**vals))
    catalog=dict(version=1,kind='retrospective',firstTarget=min(days),lastTarget=max(days),stations=roster,days={},sourceHashes=sources,asof=None)
    for day,rows in sorted(days.items()):
        raw=packed(sorted(rows,key=lambda r:r['site']));f=day+'-'+hashlib.sha256(raw).hexdigest()[:24]+'.json';write(dest/f,raw);catalog['days'][day]=f
    write(dest/'catalog.json',packed(catalog));print(len(seen),'held-out station-days;',len(roster),'sites;',len(days),'dates; reconciled to published local MAEs')
if __name__=='__main__':build()
