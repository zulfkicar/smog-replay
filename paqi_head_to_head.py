"""Daily PM2.5 head-to-head. Offline after fetch_paqi_daily.py. No changes to operational models."""
import json,gzip,hashlib
from pathlib import Path
import numpy as np,pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
base=Path(__file__).resolve().parent
out=base/'docs/research'
F=['carry','late','background','phase','phase2','late_phase']

def features(s):
    # Inputs indexed by local hour END. At cutoff hour H, only use hours ending <= H.
    s=s.sort_index().asfreq('h')
    s=s.where(np.isfinite(s)&(s>=0))
    mean=s.rolling(24,min_periods=18).mean()
    recent=s.rolling(6,min_periods=3).mean()-mean
    phase=np.sin(2*np.pi*s.index.hour/24)
    x=pd.DataFrame(dict(carry=mean,late=recent,background=s.rolling(72,min_periods=45).mean()-mean,
                        phase=phase,phase2=np.cos(2*np.pi*s.index.hour/24),late_phase=recent*phase))
    # Group midnight-ending intervals with the day that just finished.
    g=s.groupby((s.index-pd.Timedelta(seconds=1)).normalize())
    return x,g.mean().where(g.count()>=18)

def fit(end='2025-11-30',freeze=False):
    blocks=[]
    for city in ['lahore','karachi','islamabad','peshawar']:
        d=pd.read_csv(base.parents[2]/f'Research/pm25-conformal/data/raw/openaq_pm25_{city}.csv')
        d.index=pd.to_datetime(d.time_utc,utc=True).dt.tz_convert('Asia/Karachi').dt.tz_localize(None)+pd.Timedelta(hours=1)
        x,y=features(d.pm25)
        targets=x.index.normalize()+pd.Timedelta(days=1)
        x['label']=y.reindex(targets).to_numpy()
        blocks.append(x[(targets<=pd.Timestamp(end))&targets.month.isin([11,12,1,2])&x.index.hour.isin([6,12,18])].dropna())
    t=pd.concat(blocks);m=make_pipeline(StandardScaler(),Ridge(alpha=10))
    m.fit(t[F],t.label-t.carry)
    if freeze:
        scaler,ridge=m.steps[0][1],m.steps[1][1];coef=ridge.coef_/scaler.scale_
        spec=dict(version='oct31-v1',cutoff=end,last_training_target=str((t.index.max()+pd.Timedelta(days=1)).date()),rows=len(t),features=F,coef=coef.tolist(),intercept=float(ridge.intercept_-coef@scaler.mean_),error_window_days=7,shrink=3,lag_hours=2)
        with (out/'oct31-freeze.json').open('x') as fp:json.dump(spec,fp,indent=2)
    return m,len(t)

def run(expanded=False):
    if expanded:
        from oct31_core import spec,predict_delta
        spec();n=spec()['rows']
    else:m,n=fit()
    folder=out/'oct31' if expanded else out;folder.mkdir(exist_ok=True)
    chunks=[]
    for p in [*sorted((base/'source-full').glob('hist-*.json.gz')),* (sorted((base/'winter-cache/october-replay').glob('hist-*.json.gz')) if expanded else [])]:
        r=json.loads(gzip.decompress(p.read_bytes()))
        assert not r['meta']['truncated'] and r['meta']['units']['pm25']=='µg/m³'
        a=pd.DataFrame(r['rows'])
        if len(a):chunks.append(a.loc[a.qc_state.str.lower().isin(['raw','ok']),['station_id','timestamp_utc','pm25']])
    a=pd.concat(chunks).dropna().drop_duplicates()
    # Do not choose between conflicting archived readings.
    conflicts=a.duplicated(['station_id','timestamp_utc'],keep=False)
    if conflicts.any() and not expanded:raise ValueError('conflicting archive')
    a=a[~conflicts]
    a.index=pd.to_datetime(a.timestamp_utc,utc=True).dt.tz_convert('Asia/Karachi').dt.tz_localize(None)
    stations={k:features(g.pm25) for k,g in a.groupby('station_id')}
    pairs=[];runs=[]
    for p in sorted((base/'winter-cache/paqi-daily').glob('*.json.gz')):
        if not expanded and p.name[:10]<'2026-11-14':continue
        r=json.loads(gzip.decompress(p.read_bytes()));q=r['data_quality']
        obs=q.get('obs_asof_utc');issue=q.get('provenance',{}).get('issue_time_utc')
        legacy=not issue or not obs
        if legacy and expanded:
            issue=pd.Timestamp(r['generated_at'],tz='UTC').isoformat()
            obs=obs or issue
        if not obs or not issue:continue
        def local(t):return pd.Timestamp(t).tz_convert('Asia/Karachi').tz_localize(None)
        # Two additional hours of conservatism for unknown historical ingestion delays.
        hour=min(local(obs),local(issue)).floor('h')-pd.Timedelta(hours=2)
        target=pd.Timestamp(r['init_date'])+pd.Timedelta(days=1)
        if hour.normalize()!=target-pd.Timedelta(days=1) or local(issue)>=target:continue
        count=0
        for f in r['forecasts']:
            k=f['station_id']
            if f['lead_days']!=1 or pd.Timestamp(f['target_date'])!=target or k not in stations or f.get('member_station_ids',[k] if expanded and legacy else [])!=[k]:continue
            x,y=stations[k]
            if hour not in x.index or pd.isna(y.get(target,np.nan)) or x.loc[hour].isna().any() or not np.isfinite(f['pm25_forecast']):continue
            pairs.append(dict(day=target,site=k,city=f['city_name'],y=y[target],paqi=f['pm25_forecast'],
                cutoff=hour,issue=issue,version=r['model_version'],basis=f.get('forecast_basis'),legacy_clock=legacy,**x.loc[hour].to_dict()));count+=1
        runs.append(dict(day=str(target.date()),matched=count,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
    z=pd.DataFrame(pairs);assert not z.duplicated(['day','site']).any()
    z['station_model']=np.maximum(0,z.carry+(predict_delta(z) if expanded else m.predict(z[F])))
    z['blend']=(z.station_model+z.paqi)/2
    # Experimental follow-up after inspecting pooled bias, not an untouched model-selection test.
    # Use only that station's prior errors on days fully ended before the issue-day cutoff.
    for key,name in [('station_model','adaptive'),('paqi','paqi_corrected')]:
        daily=z.pivot(index='day',columns='site',values='y')-z.pivot(index='day',columns='site',values=key)
        past=daily.asfreq('D').shift(2).rolling(7,min_periods=1)
        correction=(past.sum()/(past.count()+3)).fillna(0).stack()
        z[name]=np.maximum(0,z[key]+correction.reindex(pd.MultiIndex.from_frame(z[['day','site']])).to_numpy())
    z.to_csv(folder/'paqi-daily-pairs.csv.gz',index=False,compression={'method':'gzip','mtime':0})
    scores=[]
    for kind,groups in [('all',[('All',z)]),('basis',z.groupby('basis')),('city',z.groupby('city')),('date',z.groupby('day'))]:
        for label,g in groups:
            for key in ['paqi','carry','station_model','adaptive','blend','paqi_corrected']:
                err=g[key]-g.y
                scores.append(dict(group=kind,label=str(label),model=key,n=len(g),mae=abs(err).mean(),bias=err.mean(),rmse=np.sqrt((err**2).mean())))
    scores=pd.DataFrame(scores);scores.to_csv(folder/'paqi-daily-scores.csv',index=False)
    print(n,'training examples;',len(z),'pairs',z.site.nunique(),'stations',z.city.nunique(),'cities',z.day.nunique(),'dates',z.day.min(),z.day.max())
    print(scores[scores.group=='all'].round(2).to_string(index=False))
    print(scores[scores.group=='basis'].pivot(index=['label','n'],columns='model',values='mae').round(2))
    gain=((z.paqi-z.y).abs()-(z.adaptive-z.y).abs()).groupby(z.day).agg(['sum','count']).to_numpy()
    days=len(gain);starts=np.random.default_rng(72).integers(0,days-2,(10000,(days+2)//3))
    draws=gain[(starts[:,:,None]+np.arange(3)).reshape(10000,-1)[:,:days]].sum(axis=1)
    print('Paired 3-date block 95% interval:',np.percentile(draws[:,0]/draws[:,1],[2.5,97.5]))
    print('daily wins vs PAQI',scores[scores.group=='date'].pivot(index='label',columns='model',values='mae').apply(lambda v:v).pipe(lambda d:d.lt(d.paqi,axis=0).sum()).to_dict())
    (folder/'paqi-daily-runs.json').write_text(json.dumps(runs,indent=2))
if __name__=='__main__':
    import sys
    if '--freeze-oct31' in sys.argv:fit('2026-10-31',True)
    else:run('--oct31' in sys.argv)
