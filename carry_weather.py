"""Archived forecast weather add-on; missing complete days keep station-only prediction."""
import gzip,json,subprocess,sys
from urllib.parse import urlencode
import numpy as np,pandas as pd
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from threadpoolctl import threadpool_limits
from carry_challenger import base,out,DEST,training,fit,pred
T='temperature_2m_previous_day2';W='wind_speed_10m_previous_day2'
V=['wind','wind_change','temp_change']
CACHE=base/'winter-cache/carry-weather-v1'
def fetch():
    CACHE.mkdir(exist_ok=True)
    z=pd.read_csv(out/'oct31/paqi-daily-pairs.csv.gz',usecols=['site','city']).drop_duplicates()
    meta=json.loads((base/'public/full/stations.json').read_bytes())['meta']
    coords=z.assign(lat=z.site.map(lambda s:meta.get(s,{}).get('lat')),lon=z.site.map(lambda s:meta.get(s,{}).get('lon'))).groupby('city')[['lat','lon']].median().dropna()
    for i in range(0,len(coords),6):
        g=coords.iloc[i:i+6];p=CACHE/f'{i}.json.gz'
        if p.exists():continue
        q=dict(latitude=','.join(map(str,g.lat)),longitude=','.join(map(str,g.lon)),models='gfs_seamless',start_date='2026-10-30',end_date='2026-12-04',timezone='Asia/Karachi',wind_speed_unit='ms',hourly=T+','+W)
        url='https://previous-runs-api.open-meteo.com/v1/forecast?'+urlencode(q)
        raw=json.loads(subprocess.check_output(['curl.exe','-fsSL','--compressed','--max-time','60',url]))
        if isinstance(raw,dict):raw=[raw]
        assert len(raw)==len(g)
        with p.open('xb') as f:f.write(gzip.compress(json.dumps(dict(url=url,cities=dict(zip(g.index,raw)))).encode(),mtime=0))
def archives():
    tables={}
    files=[*(base/'winter-cache').glob('gfs-*.json.gz'),*(base/'winter-cache/dispersion').glob('wind-*.json.gz'),*CACHE.glob('*.json.gz')]
    for f in files:
        for city,r in json.loads(gzip.decompress(f.read_bytes()))['cities'].items():
            assert r['utc_offset_seconds']==18000
            for var,unit in [(T,'°C'),(W,'m/s')]:
                if var not in r['hourly']:continue
                assert r['hourly_units'][var]==unit
                h=pd.Series(r['hourly'][var],index=pd.to_datetime(r['hourly']['time']),dtype=float)
                assert h.index.is_unique
                a=h.resample('D');tables.setdefault((city.lower(),var),[]).append(a.mean().where(a.count()==24))
    outrows=[]
    for city in sorted({c for c,_ in tables}):
        if (city,T) not in tables or (city,W) not in tables:continue
        temp,wind=[pd.concat(tables[city,k]).sort_index().dropna() for k in [T,W]]
        def changes(s):return s.diff().where(s.index.to_series().diff()==pd.Timedelta(days=1))
        d=pd.DataFrame(dict(wind=wind,wind_change=changes(wind),temp_change=changes(temp))).dropna()
        outrows.append(d.rename_axis('day').reset_index().assign(town=city))
    a=pd.concat(outrows);assert not a.duplicated(['day','town']).any()
    return a
def correction(train,test):
    ok=test[V].notna().all(axis=1)
    m=make_pipeline(StandardScaler(),Ridge(alpha=30))
    m.fit(train[V],(train.y-train.station)/(20+train.carry))
    v=pd.Series(0.,index=test.index)
    if ok.any():v.loc[ok]=(20+test.loc[ok,'carry'])*m.predict(test.loc[ok,V])
    return v
def run():
    wx=archives()
    t=training().reset_index(drop=True);oof=[]
    for yr in sorted(t.winter.unique())[2:]:
        g=t[t.winter==yr].copy();g['station']=pred(fit(t[t.winter<yr],'tree'),g,1)
        oof.append(g)
    a=pd.concat(oof).assign(town=lambda g:g.city.str.lower()).merge(wx,on=['day','town'],how='left')
    errors=[]
    for yr in sorted(a.winter.unique()):
        tr=a[a.winter<yr].dropna(subset=V);g=a[a.winter==yr]
        if len(tr)<50 or not g[V].notna().all(axis=1).any():continue
        v=correction(tr,g)
        for w in [0,.25,.5,1.]:
            errors.append((yr,w,(np.maximum(0,g.station+w*v)-g.y).abs().mean()))
    cv=pd.DataFrame(errors,columns=['winter','weight','mae'])
    if cv.empty:raise ValueError('no qualifying weather validation fold')
    w=cv.groupby('weight').mae.mean().idxmin();cv.to_csv(DEST/'weather-cv.csv',index=False)
    z=pd.read_csv(DEST/'pairs.csv.gz',parse_dates=['day']).rename(columns={'new':'station'})
    z=z.assign(town=z.city.str.lower()).merge(wx,on=['day','town'],how='left',validate='many_to_one')
    tr=a.dropna(subset=V);v=correction(tr,z)
    z['weather']=np.maximum(0,z.station+w*v)
    z.to_csv(DEST/'weather-pairs.csv.gz',index=False,compression={'method':'gzip','mtime':0})
    print('weather correction fit',len(tr),'validation winters',cv.winter.unique(),'weight',w,'coverage',z[V].notna().all(axis=1).sum(),len(z))
    for name,g in [('all',z),('nov',z[z.day.dt.month==11]),('dec',z[z.day.dt.month==12]),('strict',z[z.day>='2026-11-15'])]:
        print(name,g[['carry','station','weather']].sub(g.y,axis=0).abs().mean().round(3).to_dict())
if __name__=='__main__':
    with threadpool_limits(2):
        if '--fetch' in sys.argv:fetch()
        else:run()
