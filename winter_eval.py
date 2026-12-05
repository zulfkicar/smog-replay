"""Fixed residual learner, no tuning on test folds; next PKT day ground-level PM2.5."""
from winter_inputs import *
import numpy as np,pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
weather={}
for p in sorted(cache.glob('gfs-*.json.gz')):
    for c,r in json.loads(gzip.decompress(p.read_bytes()))['cities'].items():
        h=r['hourly'];s=pd.Series(h['temperature_2m_previous_day2'],index=pd.to_datetime(h['time']),dtype=float)
        d=s.resample('D').agg(['mean','min','max','count']);d=d[d['count']==24].copy();d['delta']=d['mean']-d['mean'].shift().where(d.index.to_series().diff()==pd.Timedelta(days=1));weather.setdefault(c,[]).append(d)
weather={c:pd.concat(ds) for c,ds in weather.items()}
def features(stations):
    parts=[]
    for s in stations:
        city=(s['city'] or '').lower()
        if city not in weather:continue
        y=pd.Series({pd.Timestamp(t):v for t,n,v in s['days']},dtype=float).asfreq('D');prev=y.shift()
        d=pd.DataFrame(dict(y=y,p=prev,gap=prev-y.shift(2),trend=prev-prev.rolling(7,min_periods=3).median(),week=prev.rolling(7,min_periods=3).mean(),sd=prev.rolling(7,min_periods=3).std(),season=np.cos(2*np.pi*y.index.dayofyear/365.25)))
        d=d.join(weather[city]).dropna();d['city']=city;d['site']=str(s.get('sensor') or s.get('id'));parts.append(d)
    return pd.concat(parts).sort_index()
root=base/'public/full'
data=features([s for s in json.loads((root/'long-record.json').read_bytes())['stations'] if s['sensor']!=1343270])
cols=['p','gap','trend','week','sd','season','min','max','mean','delta']
def fit(train,test):
    residual=(train.y-train.p)
    model=HistGradientBoostingRegressor(loss='absolute_error',max_iter=100,min_samples_leaf=24,max_leaf_nodes=9,l2_regularization=5,early_stopping=False,random_state=17)
    yhat=[]
    for vars in [cols,cols[:6]]:
        model.fit(train[vars],residual);yhat.append(np.maximum(0,test.p+.6*model.predict(test[vars])))
    return test.assign(model=yhat[0],no_weather=yhat[1])
def score(df):
    return dict(n=len(df),**{k:round(float((df[k]-df.y).abs().mean()),3) for k in ['p','model','no_weather']})
rows=[];ledgers=[]
ext=root/'network-history.json'
ext_sites=json.loads(ext.read_bytes()) if ext.exists() else []
for p in (base.parents[2]/'Research/pm25-conformal/data/raw').glob('ext_*.csv'):
    s=pd.read_csv(p);s.index=pd.to_datetime(s.time_utc,utc=True).dt.tz_convert('Asia/Karachi');assert s.index.is_unique
    d=s.pm25.where(np.isfinite(s.pm25)&(s.pm25>=0)).resample('D').agg(['mean','count'])
    ext_sites.append(dict(id=p.stem,city='lahore',days=[(str(t.date()),n,y if n>=18 else None) for t,y,n in d.itertuples()]))
external=features(ext_sites)
for yr in [2023,2024,2025]:
    begin=pd.Timestamp(f'{yr}-12-01');end=pd.Timestamp(f'{yr+1}-03-01')
    train=data[data.index<begin];test=data[(data.index>=begin)&(data.index<end)]
    assert train.index.max()<begin
    def save(kind,d):
        ledgers.append(d.assign(winter=yr,design=kind));
        for c,g in d.groupby('city'):rows.append(dict(year=yr,kind=kind,city=c,**score(g)))
    if len(test):save('future winter',fit(train,test))
    for c,g in test.groupby('city'):save('unseen city + winter',fit(train[train.city!=c],g))
    if external is not None:
        g=external[(external.index>=begin)&(external.index<end)]
        if len(g):save('other network + winter',fit(train,g))
(root/'winter-skill.json').write_text(json.dumps(rows),encoding='utf8')
ledger=pd.concat(ledgers);ledger.to_csv(cache/'held-out-predictions.csv',index_label='valid_day')
for kind,g in ledger.groupby('design'):
    g=g.assign(diff=(g.p-g.y).abs()-(g.model-g.y).abs())
    blocks=g.groupby(['winter',pd.Grouper(freq='7D')]).agg(s=('diff','sum'),n=('diff','size'))
    rng=np.random.default_rng(24);boot=[]
    for _ in range(1500):
        draw=pd.concat([season.iloc[rng.integers(len(season),size=len(season))] for _,season in blocks.groupby(level=0)])
        boot.append(draw.s.sum()/draw.n.sum())
    print(kind,'paired MAE improvement; descriptive week-block interval',np.round(np.percentile(boot,[2.5,97.5]),2))
for kind in sorted(set(r['kind'] for r in rows)):
    rs=[r for r in rows if r['kind']==kind];print(kind,sum(r['n'] for r in rs),{k:round(np.average([r[k] for r in rs],weights=[r['n'] for r in rs]),2) for k in ['p','model','no_weather']})
