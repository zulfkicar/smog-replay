"""As-issued, append-only head-to-head. No fitting or retrospective issue mode."""
import hashlib,json,sys
from datetime import timedelta
from urllib.parse import urlencode
import joblib,numpy as np,pandas as pd,sklearn
import prospective as p
import oct31_live as ledger
from carry_challenger import inputs,pred,DEST,COLS
from carry_weather import T,W,V
from threadpoolctl import threadpool_limits
SHA='30b20595b83b703e1fa5e34cd2f67b5c1a4d94ff65c6985e36cce654741a87b4'
def load():
    path=DEST/'frozen-v1.joblib'
    if hashlib.sha256(path.read_bytes()).hexdigest()!=SHA:raise ValueError('wrong model hash')
    m=joblib.load(path)
    if m['sklearn']!=sklearn.__version__:raise ValueError('wrong sklearn version')
    return m
def met(coords,day):
    q=dict(latitude=coords[0],longitude=coords[1],hourly=T+','+W,models='gfs_seamless',timezone='Asia/Karachi',wind_speed_unit='ms',start_date=str(day-timedelta(days=1)),end_date=str(day))
    r,ref=p.save('https://previous-runs-api.open-meteo.com/v1/forecast?'+urlencode(q))
    h=r['hourly'];ix=pd.date_range(str(day-timedelta(days=1)),periods=48,freq='h')
    if not(pd.to_datetime(h['time']).equals(ix) and r['utc_offset_seconds']==18000 and r['hourly_units'][T]=='°C' and r['hourly_units'][W]=='m/s'):raise ValueError('weather schema')
    v,w=(np.array(h[k],dtype=float) for k in (T,W))
    if not (np.isfinite(v).all() and np.isfinite(w).all()):return None,ref
    return dict(wind=w[24:].mean(),wind_change=w[24:].mean()-w[:24].mean(),temp_change=v[24:].mean()-v[:24].mean()),ref
def issue(c):
    t=p.now();d=t.date();target=d+timedelta(days=1);m=load()
    if not(p.START<=d<p.END and 8<=t.hour<=12):raise ValueError('outside daytime window')
    cutoff=t.replace(minute=0,second=0,microsecond=0)-timedelta(hours=2)
    issues=[]
    for city,v in p.enroll()['cities'].items():
        try:
            ids=[s['id'] for s in v['sites']]
            wx,wr=met(m['coords'][city],target)
            _,ref,b=p.observations(ids,cutoff-timedelta(hours=74),cutoff,True)
            for k in ids:
                hourly={pd.Timestamp(h).tz_localize(None):val for (s,_),slots in b.items() if s==k for h,val in slots.items()}
                if not hourly:continue
                h=pd.Series(hourly).reindex(pd.date_range(min(hourly),cutoff.replace(tzinfo=None),freq='h'))
                x=inputs(h)[0].iloc[[-1]]
                carry=float(x.carry.iloc[0])
                if not np.isfinite(carry):continue
                station=float(pred(m['station'],x,1).iloc[0])
                correction=(20+carry)*m['weather'].predict(pd.DataFrame([wx])[V])[0] if wx is not None else 0.
                stamp=p.now()
                if stamp.date()!=d or stamp.hour>12 or any(pd.Timestamp(z['retrieved'])>stamp for z in (ref,wr)):raise ValueError('late input')
                proof=dict(model=SHA,cutoff=cutoff.isoformat(),weather=wx,weather_ref=wr,station_ref=ref,
                    station_features=json.loads(x[COLS].iloc[0].to_json()),station_fallback=bool(x[COLS].isna().any(axis=None)))
                ledger.insert(c,'ours',(str(target),k,stamp.isoformat(),ref['sha256'],station,max(0,station+correction),carry,json.dumps(proof,allow_nan=False)))
        except Exception as err:issues.append((city,str(err)))
    if issues:raise RuntimeError(issues)
def report(c):
    rows=c.execute('select o.pred,o.carry,q.pred,t.y from ours o join paqi q using(day,site) join truth t using(day,site)').fetchall()
    out={}
    for i,name in enumerate(['station_weather','carry','hawanama']):
        s={'mae':np.mean([abs(r[i]-r[3]) for r in rows]) if rows else None}
        for sign,direction in [(1,'rise'),(-1,'fall')]:
            flags=[(sign*(r[i]-r[1])>=25,sign*(r[3]-r[1])>=25) for r in rows]
            s[direction]=dict(hits=sum(a and b for a,b in flags),misses=sum(b and not a for a,b in flags),false_alarms=sum(a and not b for a,b in flags))
        out[name]=s
    return dict(hash=SHA,issued=c.execute('select count(*) from ours').fetchone()[0],paired=c.execute('select count(*) from paqi').fetchone()[0],settled=len(rows),models=out,
        without_weather=sum(json.loads(a)['weather'] is None for a, in c.execute('select features from ours')))
def main(mode):
    c=ledger.init(p.P/'weather-live-v1')
    try:
        if mode=='issue':issue(c)
        elif mode=='evening':ledger.evening(c)
        elif mode!='report':raise ValueError(mode)
    finally:
        data=report(c);c.close();path=p.base/'public/full/weather-trial.json';tmp=path.with_suffix('.tmp')
        tmp.write_text(json.dumps(data,allow_nan=False));tmp.replace(path);print(data)
if __name__=='__main__':
    with threadpool_limits(2):main(sys.argv[1])
