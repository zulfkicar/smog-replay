"""Lock enrolment from pre-start reporting coverage only. No model scoring."""
from winter_inputs import base,cache,json,gzip,hashlib
from collections import defaultdict
from datetime import datetime,timedelta,timezone
from statistics import median
import re
PK=timezone(timedelta(hours=5));P=cache/'prospective-2026';P.mkdir(exist_ok=True)
def enroll():
    path=P/'protocol.json'
    if path.exists():return json.loads(path.read_bytes())
    meta=json.loads((base/'public/full/stations.json').read_bytes())['meta'];hours=defaultdict(lambda:defaultdict(set))
    for f in sorted((base/'source-full').glob('hist-*.json.gz')):
        for r in json.loads(gzip.decompress(f.read_bytes()))['rows']:
            t=r['timestamp_utc']
            if not ('2026-11-19T19:00:00Z'<t<='2026-12-03T19:00:00Z'):continue
            k=r['station_id'];v=r['pm25']
            if not isinstance(v,(float,int)) or not (0<=v<float('inf')) or r['qc_state'] not in ('ok','OK','raw'):continue
            day=(datetime.fromisoformat(t.replace('Z','+00:00')).astimezone(PK)-timedelta(seconds=1)).date()
            hours[k][day].add(t)
    cities=defaultdict(list)
    for k,ds in hours.items():
        m=meta.get(k,{})
        if not(m.get('city') and m.get('lat') and m.get('lon') and re.fullmatch('[0-9a-f]{16}',k)) or any(w in m['name'].lower() for w in ['indoor','airport','consul','embass','test']):continue
        n=sum(len(v)>=18 for v in ds.values())
        if n>=10:cities[m['city']].append(dict(id=k,name=m['name'],days=n,lat=m['lat'],lon=m['lon']))
    ranked=sorted(((c,sorted(ss,key=lambda s:(-s['days'],s['id']))) for c,ss in cities.items() if len(ss)>=3),key=lambda cs:(-len(cs[1]),-sum(s['days'] for s in cs[1]),cs[0]))
    assert ranked
    frozen=json.loads((cache/'frozen-wind/manifest.json').read_bytes())
    config=dict(version=1,starts='2026-12-05',last_target='2027-02-28',default='temp',challenger='wind',baseline='p',frozen=frozen,coverage='Nov 20–Dec 3 PKT: >=18 valid hourly readings on >=10 of 14 days; rank cities by eligible monitors, then usable days; top four cities, top six stations per city.',ranking=[(c,len(ss)) for c,ss in ranked],cities={c:dict(lat=median(s['lat'] for s in ss[:6]),lon=median(s['lon'] for s in ss[:6]),sites=ss[:6]) for c,ss in ranked[:4]})
    with path.open('x',encoding='utf8') as f:json.dump(config,f,indent=2)
    return config
if __name__=='__main__':
    cfg=enroll();print(cfg['ranking']);print({c:len(v['sites']) for c,v in cfg['cities'].items()})
