"""Run locked Karachi holdout and publish only its aggregate evaluation."""
from winter_inputs import *
import pandas as pd,numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
D=cache/'dispersion';root=base/'public/full';W={}
def hourly(f,c,var):
    r=json.loads(gzip.decompress(f.read_bytes()))['cities'][c]
    assert r['utc_offset_seconds']==18000 and r['hourly_units'][var]==('m/s' if var.startswith('wind') else '°C')
    h=r['hourly'];s=pd.Series(h[var],index=pd.to_datetime(h['time']),dtype=float)
    assert s.index.is_unique
    d=s.resample('D').agg(['mean','min','max','count'])
    return d[d['count']==24].drop(columns='count')
heights={}
for f in D.glob('20??-??-??.json'):
    r=json.loads(f.read_bytes());day=pd.Timestamp(f.stem)
    assert pd.to_datetime(r['init'],format='%Y%m%d%H',utc=True)+pd.Timedelta(hours=r['lead'])==day.tz_localize('Asia/Karachi')+pd.Timedelta(hours=11)
    heights[day]={c:r['cells'][c]['value'] for c in coords}
assert len(heights)==361,'archive incomplete'
hp=pd.DataFrame.from_dict(heights,orient='index')
for c in coords:
    groups=[]
    for yr in [2022,2023,2024,2025]:
        t=hourly(cache/f'gfs-{yr}.json.gz',c,'temperature_2m_previous_day2');t['delta']=t['mean'].diff().where(t.index.to_series().diff()==pd.Timedelta(days=1))
        wind=hourly(D/f'wind-{yr}.json.gz',c,'wind_speed_10m_previous_day2')
        groups.append(t.join(wind[['mean','max']].add_prefix('wind_')).join(hp[c].rename('height')))
    W[c]=pd.concat(groups).dropna()
def frames(stations):
    out=[]
    for s in stations:
        c=s['city'].lower()
        y=pd.Series({pd.Timestamp(t):v for t,n,v in s['days']},dtype=float).asfreq('D');p=y.shift()
        d=pd.DataFrame(dict(y=y,p=p,gap=p-y.shift(2),trend=p-p.rolling(7,min_periods=3).median(),week=p.rolling(7,min_periods=3).mean(),sd=p.rolling(7,min_periods=3).std(),season=np.cos(2*np.pi*y.index.dayofyear/365.25))).join(W[c]).dropna()
        out.append(d.assign(site=str(s.get('sensor') or s.get('id')),city=c,name=s.get('name',c)))
    return pd.concat(out).sort_index()
raw=json.loads((D/'holdout.json').read_bytes());cut=pd.Timestamp('2025-12-01')
train=frames([s for s in json.loads((root/'long-record.json').read_bytes())['stations'] if s['sensor']!=1343270]);train=train[train.index<cut]
test=frames(raw['stations']);test=test[(test.index>=cut)&(test.index<'2026-03-01')].copy()
assert train.index.max()<test.index.min() and set(train.site).isdisjoint(test.site) and not test.reset_index().duplicated(['site','index']).any()
cols=['p','gap','trend','week','sd','season','mean','min','max','delta'];wind=['wind_mean','wind_max'];height=['height']
names=['p','temp','wind','height_model','both']
for k,extra in zip(names[1:],[[],wind,height,wind+height]):
    m=HistGradientBoostingRegressor(loss='absolute_error',max_iter=100,min_samples_leaf=24,max_leaf_nodes=9,l2_regularization=5,early_stopping=False,random_state=17)
    m.fit(train[cols+extra],train.y-train.p);test[k]=np.maximum(0,test.p+.6*m.predict(test[cols+extra]))
def score(g):
    return dict(n=len(g),**{k:round(float((g[k]-g.y).abs().mean()),3) for k in names})
def interval(a,b):
    diff=(test[a]-test.y).abs()-(test[b]-test.y).abs()
    week=((test.index-cut).days//7);blocks=diff.groupby(week).agg(['sum','size']).to_numpy()
    sample=blocks[np.random.default_rng(918).integers(len(blocks),size=(5000,len(blocks)))]
    return np.round(np.percentile(sample[:,:,0].sum(1)/sample[:,:,1].sum(1),[2.5,97.5]),3).tolist()
out=dict(pooled=score(test),eligible=len(raw['eligible']),reporting=len(raw['stations']),days=test.index.nunique(),train=len(train),stations=[dict(name=n,**score(g)) for n,g in test.groupby('name')],ci={a+'-'+b:interval(a,b) for a,b in [('p','both'),('temp','both'),('temp','wind'),('temp','height_model')]})
test.to_csv(D/'karachi-ledger.csv',index_label='target_pkt_date')
(root/'karachi-dispersion.json').write_text(json.dumps(out,allow_nan=False),encoding='utf8')
print(out)
