"""Offline persistence-residual challenger, rolling winter selection; no operational writes."""
import gzip,json,hashlib
from pathlib import Path
import numpy as np,pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import HuberRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits
from paqi_head_to_head import base,out,features

COLS=['level','tilt','shift6','shift12','shift24','slow','phase','phase2']
DEST=out/'carry-residual-v1'

def inputs(h):
    f,y=features(h)
    s=h.reindex(f.index).where(lambda s:np.isfinite(s)&(s>=0))
    scale=20+f.carry
    f['level']=np.log1p(f.carry)
    f['tilt']=f.late/scale
    # Difference from the SAME local hours yesterday, not the previous night/day.
    for width,minimum in [(6,3),(12,8),(24,18)]:
        diff=s-s.shift(24)
        f['shift'+str(width)]=diff.rolling(width,min_periods=minimum).mean()/scale
    f['slow']=f.background/scale
    return f,y

def training():
    rows=[]
    for city in ['lahore','karachi','islamabad','peshawar']:
        r=pd.read_csv(base.parents[2]/f'Research/pm25-conformal/data/raw/openaq_pm25_{city}.csv')
        r.index=pd.to_datetime(r.time_utc,utc=True).dt.tz_convert('Asia/Karachi').dt.tz_localize(None)+pd.Timedelta(hours=1)
        x,y=inputs(r.pm25);target=x.index.normalize()+pd.Timedelta(days=1)
        x=x.assign(day=target,y=y.reindex(target).to_numpy(),city=city)
        # One issue per station-target, approximating the provider's afternoon issue minus ingest lag.
        rows.append(x[(x.index.hour==13)&target.month.isin([11,12,1,2])&(target<='2026-10-31')].dropna(subset=['y','carry']))
    t=pd.concat(rows);t['winter']=t.day.dt.year-(t.day.dt.month<=2).astype(int)
    return t

def fit(t,family):
    a=t.dropna(subset=COLS)
    m=(make_pipeline(StandardScaler(),HuberRegressor(max_iter=600)) if family=='linear' else
       HistGradientBoostingRegressor(loss='absolute_error',max_iter=80,max_leaf_nodes=7,min_samples_leaf=35,l2_regularization=5,early_stopping=False,random_state=8))
    return m.fit(a[COLS],(a.y-a.carry)/(20+a.carry),**({'huberregressor__sample_weight':(20+a.carry)/(20+a.carry).mean()} if family=='linear' else {'sample_weight':(20+a.carry)/(20+a.carry).mean()}))

def pred(m,x,w):
    z=x.carry.copy();ok=x[COLS].notna().all(axis=1)
    if ok.any():z.loc[ok]=np.maximum(0,x.loc[ok,'carry']+w*(20+x.loc[ok,'carry'])*m.predict(x.loc[ok,COLS]))
    return z

def select(t):
    results=[]
    for yr in sorted(t.winter.unique())[2:]:
        a=t[t.winter<yr];b=t[t.winter==yr]
        assert a.day.max()<b.day.min()
        for family in ['linear','tree']:
            m=fit(a,family)
            for w in [0,.25,.5,1.]:
                err=(pred(m,b,w)-b.y).abs()
                results.append(dict(winter=yr,family=family,w=w,mae=err.mean(),n=len(b)))
    cv=pd.DataFrame(results);cv.to_csv(DEST/'cv.csv',index=False)
    return cv.groupby(['family','w']).mae.mean().idxmin()

def replay():
    chunks=[]
    for pat in ['source-full','winter-cache/october-replay']:
        for f in (base/pat).glob('hist-*.json.gz'):
            r=pd.DataFrame(json.loads(gzip.decompress(f.read_bytes()))['rows'])
            if len(r):chunks.append(r.loc[r.qc_state.str.lower().isin(['raw','ok']),['station_id','timestamp_utc','pm25']])
    a=pd.concat(chunks).dropna().drop_duplicates()
    a=a[~a.duplicated(['station_id','timestamp_utc'],keep=False)]
    a.index=pd.to_datetime(a.timestamp_utc,utc=True).dt.tz_convert('Asia/Karachi').dt.tz_localize(None)
    z=pd.read_csv(out/'oct31/paqi-daily-pairs.csv.gz',parse_dates=['day','cutoff'])
    frames=[]
    for site,g in z.groupby('site'):
        f,_=inputs(a.loc[a.station_id==site,'pm25'])
        b=f.reindex(g.cutoff);assert np.allclose(b.carry,g.carry)
        frames.append(g.assign(**{k:b[k].to_numpy() for k in COLS}))
    return pd.concat(frames,ignore_index=True)

def run():
    DEST.mkdir(exist_ok=True);t=training();family,w=select(t);m=fit(t,family)
    # No November/December data loaded until selection and final fitting complete.
    z=replay();z['new']=pred(m,z,w)
    z[['day','site','city','cutoff','y','carry','adaptive','paqi','new']].to_csv(DEST/'pairs.csv.gz',index=False,compression={'method':'gzip','mtime':0})
    groups=[('all',z),('November',z[z.day.dt.month==11]),('December',z[z.day.dt.month==12]),('strict',z[~z.legacy_clock]),('rise',z[z.y-z.carry>=25]),('fall',z[z.y-z.carry<=-25])]
    for label,g in groups:
        print(label,len(g),g[['carry','adaptive','paqi','new']].sub(g.y,axis=0).abs().mean().round(2).to_dict())
    delta=(z.carry-z.y).abs()-(z.new-z.y).abs()
    daily=delta.groupby(z.day).agg(['sum','count'])
    # Calendar-adjacent three-day blocks only; do not bridge the missing target.
    grid=daily.asfreq('D');blocks=grid.rolling(3).sum().dropna().to_numpy()
    rng=np.random.default_rng(81);sim=blocks[rng.integers(len(blocks),size=(10000,11))].sum(axis=1)
    print('family/weight',family,w,'training/complete',len(t),len(t.dropna(subset=COLS)),'fallback',sum(z[COLS].isna().any(axis=1)),'daily wins',sum(daily['sum']>0),'CI',np.percentile(sim[:,0]/sim[:,1],[2.5,97.5]))
if __name__=='__main__':
    with threadpool_limits(2):run()
