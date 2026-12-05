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
import joblib,sklearn
R=cache/'frozen-wind';R.mkdir(exist_ok=True)
def freeze():
    if (R/'manifest.json').exists():raise SystemExit('Already frozen; do not overwrite.')
    cut=pd.Timestamp('2025-12-01')
    train=frames([s for s in json.loads((root/'long-record.json').read_bytes())['stations'] if s['sensor']!=1343270]);train=train[train.index<cut]
    old=pd.read_csv(D/'karachi-ledger.csv');manifest={'training_n':len(train),'last_training_date':str(train.index.max().date()),'sklearn':sklearn.__version__,'models':{}}
    for name in ['temp','wind']:
        cols=['p','gap','trend','week','sd','season','mean','min','max','delta']+(['wind_mean','wind_max'] if name=='wind' else [])
        m=HistGradientBoostingRegressor(loss='absolute_error',max_iter=100,min_samples_leaf=24,max_leaf_nodes=9,l2_regularization=5,early_stopping=False,random_state=17)
        m.fit(train[cols],train.y-train.p)
        assert np.allclose(np.maximum(0,old.p+.6*m.predict(old[cols])),old[name],rtol=0,atol=1e-9)
        p=R/(name+'.joblib');joblib.dump(m,p);manifest['models'][name]=dict(cols=cols,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
    (R/'manifest.json').write_text(json.dumps(manifest,indent=2));print(manifest)
if __name__=='__main__':freeze()
