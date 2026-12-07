"""One-off observed-at-issue comparison, not a frozen-model issue or nightly ledger input."""
from datetime import timedelta
import gzip,hashlib,json,math,sqlite3,statistics
from prospective import P,base,enroll,now,midnight,cams,seasonal,save,urlencode
from station_export import write,packed

def build():
    target=now().date()+timedelta(days=1)
    # This supplementary issue is specifically for the requested day, not a recurring job.
    if str(target)!='2026-12-06':raise RuntimeError('Outside requested forecast date; no issue or backfill')
    cfg=enroll();folder=P/'early-outlooks';folder.mkdir(exist_ok=True)
    path=folder/(str(target)+'.json');public=base/'public/full/early-outlook.json'
    if path.exists():data=json.loads(path.read_bytes())
    else:
        start=now().replace(minute=0,second=0,microsecond=0);lo=start-timedelta(hours=24)
        cities={}
        for name,c in cfg['cities'].items():
            ids=[s['id'] for s in c['sites']]
            air,airref=cams(c,target)
            url='https://hawanama.org/api/v1/reports/stations/history?'+urlencode(dict(station_ids=','.join(ids),start=lo.isoformat(),end=(start+timedelta(seconds=1)).isoformat(),parameters='pm25',include_punjab='true'))
            raw,ref=save(url);assert raw['meta']['units']['pm25']=='µg/m³' and not raw['meta']['truncated']
            from datetime import datetime
            slots={k:{} for k in ids}
            for r in raw['rows']:
                k=r['station_id'];t=datetime.fromisoformat(r['timestamp_utc'].replace('Z','+00:00'));v=r['pm25']
                if k not in slots or not lo<t<=start or t.minute or t.second or t.microsecond or r.get('qc_state') not in ['raw','ok','OK'] or not isinstance(v,(int,float)) or not math.isfinite(v) or v<0:continue
                assert t not in slots[k] or slots[k][t]==v
                slots[k][t]=v
            cities[name]=dict(cams=air,seasonal=seasonal(name,target),cams_ref=airref,obs_ref=ref,sites=[dict(id=s['id'],name=s['name'],hours=len(slots[s['id']]),forecast=statistics.mean(slots[s['id']].values()) if len(slots[s['id']])>=18 else None) for s in c['sites']])
        issued=now();assert issued<midnight(target)
        data=dict(product='Morning reference outlook — not the frozen evening model',issued=issued.isoformat(),day=str(target),cutoff=start.isoformat(),units='µg/m³',method='Station forecast is the mean of raw/OK readings during the 24 hours ending at cutoff, carried forward to tomorrow’s daily mean. Requires at least 18 hours; no fitted corrections. CAMS and seasonal values are separate city-point and historical baselines.',cities=cities)
        with path.open('x',encoding='utf8') as f:json.dump(data,f,ensure_ascii=False,allow_nan=False)
    for c in data['cities'].values():
        for k in ['cams_ref','obs_ref']:
            ref=c[k];digest=ref['sha256'];assert hashlib.sha256(gzip.decompress((P/'source'/(digest+'.json.gz')).read_bytes())).hexdigest()==digest and ref['retrieved']<=data['issued']
    out={**data,'cities':{n:{**{k:c[k] for k in ['cams','seasonal','sites']},'cams_retrieved':c['cams_ref']['retrieved']} for n,c in data['cities'].items()}}
    write(public,packed(out));print(data['issued'],data['day'])
    for n,c in data['cities'].items():
        forecasts=[s['forecast'] for s in c['sites'] if s['forecast'] is not None]
        print(n,len(forecasts),round(statistics.mean(forecasts),1) if forecasts else None,round(c['cams'],1))
if __name__=='__main__':build()
