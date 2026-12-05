"""Recalculate benchmark claims from the paired files; test feature causality at cutoff."""
import numpy as np,pandas as pd
from carry_challenger import inputs,DEST,out
from carry_weather import V
s=pd.Series(np.arange(240,dtype=float),index=pd.date_range('2020-01-01',periods=240,freq='h'))
i=s.index[120];a,_=inputs(s);s.loc[s.index>i]=1e5;b,_=inputs(s)
pd.testing.assert_series_equal(a.loc[i],b.loc[i])
z=pd.read_csv(DEST/'weather-pairs.csv.gz',parse_dates=['day'])
r=pd.read_csv(out/'oct31/paqi-daily-pairs.csv.gz',parse_dates=['day'])
keys=['day','site'];k=['y','carry','adaptive','paqi']
pd.testing.assert_frame_equal(z.set_index(keys)[k].sort_index(),r.set_index(keys)[k].sort_index())
assert not z.duplicated(keys).any() and len(z)==5790 and z[V+['weather']].notna().all().all()
# Even the latest target-day hour's 48-hour offset precedes each observation cutoff.
assert ((z.day+pd.Timedelta(hours=23-48))<=pd.to_datetime(z.cutoff)).all()
e=z[['carry','paqi','station','weather']].sub(z.y,axis=0).abs()
daily=e.groupby(z.day).sum();daily['n']=z.groupby('day').size()
blocks=daily.asfreq('D').rolling(3).sum().dropna().to_numpy()
draw=blocks[np.random.default_rng(81).integers(len(blocks),size=(10000,11))].sum(axis=1)
for j in (0,1):
    print(e.columns[j],np.percentile((draw[:,j]-draw[:,3])/draw[:,-1],[2.5,97.5]))
print('Matched MAE:',e.mean().round(3).to_dict())
print('City-equal MAE:',e.groupby(z.city).mean().mean().round(3).to_dict())
assert np.isclose(e.weather.mean(),30.908,atol=.001)
print('PASS keys, measurements, carry, comparator, feature cutoff and headline score')
