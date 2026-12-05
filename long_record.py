"""Daily monitor archive + a fixed CPU station experiment; does not touch the frozen study."""
import hashlib,json
from pathlib import Path
import pandas as pd
import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
base=Path(__file__).resolve().parent
root=base.parents[2]/'Research/pm25-conformal'
dest=base/'public/full'
manifest=pd.read_csv(root/'data/source_manifest.csv').query("source=='OpenAQ v3'").to_dict('records')
for p in (root/'data/raw').glob('openaq*.metadata.json'):
    m=json.loads(p.read_bytes())
    if all(str(m['raw_file'])!=r['raw_file'] for r in manifest):manifest.append(m)
history=[];frames=[]
for m in manifest:
    path=root/m['raw_file'];assert hashlib.sha256(path.read_bytes()).hexdigest()==m['sha256'].lower()
    s=pd.read_csv(path);s.index=pd.to_datetime(s.time_utc,utc=True).dt.tz_convert('Asia/Karachi');s=s.pm25
    assert s.index.is_unique
    s=s.where(np.isfinite(s)&(s>=0));d=s.resample('D').agg(['count','mean']);d['mean']=d['mean'].where(d['count']>=18)
    dates=d.index.strftime('%Y-%m-%d')
    history.append(dict(city=m['city'],sensor=int(m['sensor_id']),provider=m['provider'],days=[[dt,int(n),round(y,2) if np.isfinite(y) else None] for dt,n,y in zip(dates,d['count'],d['mean'])]))
    if '1343270' in path.name:continue # separate instrument; untouched for model fitting
    y=d['mean'];a=pd.DataFrame({'prev':y.shift(1),'older':y.shift(2),'week':y.shift(1).rolling(7,min_periods=3).mean(),'sin':np.sin(2*np.pi*d.index.dayofyear/365.25),'cos':np.cos(2*np.pi*d.index.dayofyear/365.25),'lat':float(m['latitude']),'y':y,'city':m['city']});frames.append(a.dropna())
a=pd.concat(frames).sort_index();train=a[a.index<'2024-01-01'];test=a[a.index>='2024-01-01'];cols=['prev','older','week','sin','cos','lat']
model=HistGradientBoostingRegressor(max_iter=90,max_leaf_nodes=12,random_state=11,early_stopping=False).fit(train[cols],train.y)
test=test.copy();test['pred']=model.predict(test[cols]);scores=[]
for city,g in [('Pooled',test),*test.groupby('city')]:
    scores.append(dict(city=city,n=len(g),mae=round((g.pred-g.y).abs().mean(),2),persistence=round((g.prev-g.y).abs().mean(),2)))
(dest/'long-record.json').write_text(json.dumps(dict(stations=history,scores=scores,training=len(train),test_start=str(test.index.min().date()),test_end=str(test.index.max().date())),separators=(',',':'),allow_nan=False),encoding='utf8')
print([(s['sensor'],s['days'][0][0],s['days'][-1][0],sum(y is not None for _,_,y in s['days'])) for s in history]);print(scores)
