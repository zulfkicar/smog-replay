"""Validate the cached archive; exact timestamp joins only. Outputs are local."""
import csv,gzip,json,hashlib,math
from datetime import datetime,timedelta,timezone
from export_geo import pack,ROOT,RAW
from download_playback_constants import run_ids,leads
cache=ROOT/'source-playback'; public=ROOT/'public'; pkt=timezone(timedelta(hours=5))
base=json.loads((public/'geo-episode.json').read_bytes())
def load(p):return json.loads(p.read_bytes())
def emit(name,v):(public/name).write_text(json.dumps(v,allow_nan=False,separators=(',',':')),encoding='utf8')
def main():
    frames=[];est={};hashes={};omitted=[]
    def track(p):
        if p.name not in hashes:hashes[p.name]=hashlib.sha256(p.read_bytes()).hexdigest()
    for run in run_ids:
        for h in leads:
            p=RAW/'forecast.json' if (run,h)==('20261120T00',24) else cache/f'{run}-{h}.json'
            if not p.exists():omitted.append([run,h]);continue
            f=load(p); track(p)
            init,created,end=[datetime.fromisoformat(f[k]) for k in ['init_time','generated_at','valid_time']]
            assert init.strftime('%Y%m%dT%H')==run and f['lead_h']==h and end-init==timedelta(hours=h) and init<=created<end
            valid=end.astimezone(pkt);day=str(valid.date())
            if day not in est:
                efile=RAW/'estimate.json' if day=='2026-11-21' else cache/f'e-{day}.json'
                e=load(efile);track(efile);assert e['date']==day and e['model']=='support_aware' and not e['provisional']
                est[day]=pack(e,False)
            stations=[]
            for meta in base['stations']:
                loc=meta['id'];n=f'location-{loc}-{valid:%Y%m%d}.csv.gz'
                s=RAW/(loc+'.csv.gz') if day=='2026-11-21' else cache/n
                val=None
                if s.exists():
                    track(s)
                    with gzip.open(s,'rt',encoding='utf-8-sig') as stream:
                        rs=[r for r in csv.DictReader(stream) if r['parameter']=='pm25' and datetime.fromisoformat(r['datetime'])==end]
                    assert len(rs)<=1
                    if rs:
                        r=rs[0];assert r['location_id']==loc and r['sensors_id']==meta['sensor'] and r['units'] in ('µg/m³','μg/m³','ug/m3')
                        assert abs(float(r['lat'])-meta['lat'])<1e-4 and abs(float(r['lon'])-meta['lon'])<1e-4
                        val=float(r['value']);assert val>=0 and math.isfinite(val)
                stations.append(dict(meta,value=val,time=valid.isoformat() if val is not None else None,url=meta['url'].rsplit('/',1)[0]+'/'+n))
            frames.append(dict(run=run,h=h,forecast=pack(f,True),day=day,valid=valid.isoformat(),init=init.astimezone(pkt).isoformat(),
                issued=created.astimezone(pkt).isoformat(),status=f['status'],stations=stations,
                forecastUrl=f'https://hawanama.org/api/v1/open/forecast/grid/{run}/{h}',
                estimateUrl=f'https://hawanama.org/api/v1/open/estimation/{day}'))
    frames.sort(key=lambda f:(f['valid'],f['init']))
    assert len(set(f['run'] for f in frames))>=2 and len(set(f['h'] for f in frames))>=2
    emit('playback.json',dict(frames=frames,estimates=est,omitted=omitted,sha256=hashes))
    print('frames',len(frames),'days',list(est),'leads',sorted({f['h'] for f in frames}),'missing readings',sum(s['value'] is None for f in frames for s in f['stations']),'omitted',omitted)
if __name__=='__main__':main()
