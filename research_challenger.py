"""Exploratory; writes research figures/scores only. Run in the pm25-conformal environment."""
from freeze_wind import frames,cache,base,root,R,D,hourly
from pathlib import Path
import hashlib,json
import pandas as pd,numpy as np
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import HuberRegressor,Ridge
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import r2_score
out=base/'docs/research';out.mkdir(exist_ok=True)
stations=[s for s in json.loads((root/'long-record.json').read_bytes())['stations'] if s['sensor']!=1343270]
cut=pd.Timestamp('2025-12-01');short=frames(stations).loc[lambda d:d.index<cut];assert len(short)==360
cols=json.loads((R/'manifest.json').read_bytes())['models']['temp']['cols']
def expanded(s):
    c=s['city'].lower();wx=[]
    for f in sorted(cache.glob('gfs-*.json.gz')):
        t=hourly(f,c,'temperature_2m_previous_day2');t['delta']=t['mean'].diff().where(t.index.to_series().diff()==pd.Timedelta(days=1));wx.append(t)
    y=pd.Series({pd.Timestamp(d):v for d,_,v in s['days']},dtype=float).asfreq('D');p=y.shift()
    d=pd.DataFrame(dict(y=y,p=p,gap=p-y.shift(2),trend=p-p.rolling(7,min_periods=3).median(),week=p.rolling(7,min_periods=3).mean(),sd=p.rolling(7,min_periods=3).std(),season=np.cos(2*np.pi*y.index.dayofyear/365.25))).join(pd.concat(wx)).dropna()
    return d[(d.index<cut)&d.index.month.isin([12,1,2])].assign(site=str(s['sensor']))
long=pd.concat([expanded(s) for s in stations]).sort_index()
a,b=[d.reset_index(names='date').set_index(['site','date']).sort_index() for d in [short,long]];assert a.index.isin(b.index).all() and np.allclose(a[cols+['y']],b.loc[a.index,cols+['y']])
files=[D/'karachi-ledger.csv',cache/'coverage-gate/paired.csv',*sorted(R.glob('*-matched.csv'))]
ls=[]
meta=json.loads((root/'stations.json').read_bytes())['meta']
for f in files:
    z=pd.read_csv(f).rename(columns={'target_pkt_date':'day'});z['city']=[meta[k]['city'] for k in z.site];ls.append(z)
z=pd.concat(ls,ignore_index=True);assert len(z)==616 and not z.duplicated(['day','site']).any() and long.index.max()<pd.Timestamp(z.day.min())
for key,tr,model in [('ridge',short,make_pipeline(StandardScaler(),Ridge(alpha=1))),('forest',short,RandomForestRegressor(n_estimators=200,min_samples_leaf=5,random_state=17,n_jobs=2)),('robust_short',short,make_pipeline(StandardScaler(),HuberRegressor(max_iter=1000))),('robust_long',long,make_pipeline(StandardScaler(),HuberRegressor(max_iter=1000)))]:
    model.fit(tr[cols],tr.y-tr.p);z[key]=np.maximum(0,z.p+.6*model.predict(z[cols]))
z['winter']=pd.to_datetime(z.day).dt.year-(pd.to_datetime(z.day).dt.month<=2).astype(int)
keys=['p','temp','wind','ridge','forest','robust_short','robust_long'];metrics=[]
for name,g in [('Pooled',z),*[(f'{c} {y}',g) for (c,y),g in z.groupby(['city','winter'])]]:
    for k in keys:
        err=g[k]-g.y;metrics.append(dict(sample=name,model=k,n=len(g),days=g.day.nunique(),mae=abs(err).mean(),rmse=np.sqrt(np.mean(err**2)),r2=r2_score(g.y,g[k])))
m=pd.DataFrame(metrics);m.to_csv(out/'model-scores.csv',index=False,float_format='%.6f')
z[['city','site','day','winter','y',*keys]].sort_values(['day','site']).to_csv(out/'challenger-pairs.csv',index=False,float_format='%.8f')
def interval(candidate):
    rng=np.random.default_rng(8);ws=[]
    for yr,g in z.groupby('winter'):
        diff=(g.temp-g.y).abs()-(g[candidate]-g.y).abs();blocks=diff.groupby(((pd.to_datetime(g.day)-pd.Timestamp(f'{yr}-12-01')).dt.days//7)).agg(['sum','count']).to_numpy()
        ws.append(blocks[rng.integers(len(blocks),size=(10000,len(blocks)))].sum(axis=1))
    w=sum(ws);return np.percentile(w[:,0]/w[:,1],[2.5,97.5]).tolist()
summary=dict(short_train=len(short),expanded_train=len(long),train_start=str(long.index.min().date()),train_end=str(long.index.max().date()),paired_temp_minus_candidate_ci={k:interval(k) for k in ["robust_short","robust_long"]},source_hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in files})
(out/'experiment.json').write_text(json.dumps(summary,indent=2))
print(summary);print(m.pivot(index='sample',columns='model',values='mae').round(2));print(m[(m['sample']=='Pooled')].round(3))
