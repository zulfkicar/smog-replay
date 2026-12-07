"""One-time offline fit. OpenAQ timestamps mark interval starts; 23:00-start hour is unfinished."""
import hashlib,json
from pathlib import Path
import numpy as np,pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

base=Path(__file__).resolve().parent
dest=base/'docs/research/evening-2315-v1.json'
def fit():
    blocks=[];sources={}
    for city in ('lahore','karachi','islamabad','peshawar'):
        f=base.parents[2]/f'Research/pm25-conformal/data/raw/openaq_pm25_{city}.csv'
        sources[f.name]=hashlib.sha256(f.read_bytes()).hexdigest()
        h=pd.read_csv(f);h.index=pd.to_datetime(h.time_utc,utc=True).dt.tz_convert('Asia/Karachi')
        assert h.index.is_unique
        v=h.pm25.where(np.isfinite(h.pm25)&(h.pm25>=0))
        def mean(s,n):
            r=s.resample('D');return r.mean().where(r.count()>=n)
        y=mean(v,18);p=mean(v.where(v.index.hour<23),18).shift()
        tail=mean(v.where((v.index.hour>=18)&(v.index.hour<23)),3).shift()
        d=pd.DataFrame(dict(y=y,p=p,gap=p-y.shift(2),tilt=tail-p)).dropna()
        blocks.append(d[(d.index<'2025-12-01')&d.index.month.isin([12,1,2])])
    d=pd.concat(blocks);cols=['p','gap','tilt']
    m=make_pipeline(StandardScaler(),Ridge(alpha=10)).fit(d[cols],d.y-d.p)
    scale,ridge=m.steps[0][1],m.steps[1][1];coef=ridge.coef_/scale.scale_
    intercept=float(ridge.intercept_-coef@scale.mean_)
    assert np.allclose(d[cols]@coef+intercept,m.predict(d[cols]))
    with dest.open('x') as f:json.dump(dict(version='evening-2315-v1',cols=cols,coef=coef.tolist(),intercept=intercept,
        rows=len(d),last_train=str(d.index.max().date()),sha256_inputs=sources),f,indent=2)
    print(hashlib.sha256(dest.read_bytes()).hexdigest(),len(d))
if __name__=='__main__':fit()
