from screen_history import *
import numpy as np,pandas as pd
from collections import defaultdict
from pathlib import Path
G=cache/'coverage-gate';G.mkdir(exist_ok=True)
root=base/'public/full';start=pd.Timestamp('2025-12-01');end=pd.Timestamp('2026-02-28')
def quality(z):
    if z.empty:return dict(n=0,days=0,multi=0,stable=0,months=0,passes=False)
    a=z.groupby('site').size();b=z.groupby(level=0).size()
    q=dict(n=len(z),days=len(b),multi=int((b>=2).sum()),stable=int((a>=30).sum()),months=len(set(b.index.month)))
    q['passes']=q['multi']>=30 and q['stable']>=3 and q['days']>=60 and q['months']==3
    return q
def weather(city,ids):
    path=G/(city+'-weather.json.gz');la=np.median([meta[k]['lat'] for k in ids]);lo=np.median([meta[k]['lon'] for k in ids])
    u='https://previous-runs-api.open-meteo.com/v1/forecast?'+urlencode(dict(latitude=round(la,4),longitude=round(lo,4),models='gfs_seamless',start_date='2025-11-19',end_date='2026-02-28',timezone='Asia/Karachi',wind_speed_unit='ms',hourly='temperature_2m_previous_day2,wind_speed_10m_previous_day2'))
    if not path.exists():retain(path,dict(url=u,data=fetch(u)))
    raw=json.loads(gzip.decompress(path.read_bytes()));assert raw['url']==u
    r=raw['data'];assert r['utc_offset_seconds']==18000
    ds=[]
    for v,unit in [('temperature_2m_previous_day2','°C'),('wind_speed_10m_previous_day2','m/s')]:
        assert r['hourly_units'][v]==unit
        h=r['hourly'];s=pd.Series(h[v],index=pd.to_datetime(h['time']),dtype=float);assert s.index.is_unique
        a=s.resample('D').agg(['mean','min','max','count']);a=a.where(a['count']==24)
        if not ds:a['delta']=a['mean'].diff();ds.append(a[['mean','min','max','delta']])
        else:ds.append(a[['mean','max']].add_prefix('wind_'))
    return pd.concat(ds,axis=1)
def screen():
    assert not (G/'lock.json').exists(),'Lock exists; do not rescreen'
    prior=set()
    for p in [cache/'held-out-predictions.csv',cache/'dispersion/karachi-ledger.csv',*(cache/'frozen-wind').glob('*matched.csv')]:prior.update(pd.read_csv(p,usecols=['site']).site.astype(str))
    cities=defaultdict(list)
    for k,m in meta.items():
        c=m['city']
        if c and c not in ['Lahore','Islamabad','Peshawar','Karachi','Multan','Faisalabad','Malir Cantonment','Raiwind','Kahna Nau'] and k not in prior and m['lat'] and m['lon'] and re.fullmatch('[0-9a-f]{16}',k) and not any(w in m['name'].lower() for w in ['consul','embass','airport','indoor','test']):cities[c].append(k)
    cities={c:sorted(v) for c,v in cities.items() if len(v)>=3}
    ids=sorted(k for v in cities.values() for k in v)
    def read(task):
        batch,a,b=task;r=history(batch,a,b)
        return [(x['station_id'],x['timestamp_utc'],x['pm25']) for x in r['rows'] if valid(x) and x['station_id'] in batch]
    jobs=[(ids[i:i+10],a,b) for i in range(0,len(ids),10) for a,b in [('2025-11-19','2025-12-01'),('2025-12-01','2026-01-01'),('2026-01-01','2026-02-01'),('2026-02-01','2026-03-01T01:00:00+05:00')]]
    with ThreadPoolExecutor(max_workers=3) as pool:rows=[x for group in pool.map(read,jobs) for x in group]
    df=pd.DataFrame(rows,columns=['site','utc','y']).drop_duplicates();assert not df.duplicated(['site','utc']).any()
    df['day']=(pd.to_datetime(df.utc,utc=True).dt.tz_convert('Asia/Karachi')-pd.Timedelta(seconds=1)).dt.tz_localize(None).dt.normalize()
    result=[]
    for city,sites in cities.items():
        parts=[]
        for k,g in df[df.site.isin(sites)].groupby('site'):
            a=g.groupby('day').y.agg(['size','mean']);assert a['size'].max()<=24
            y=a['mean'].where(a['size']>=18).asfreq('D');p=y.shift()
            z=pd.DataFrame(dict(site=k,y=y,p=p,gap=p-y.shift(2),trend=p-p.rolling(7,min_periods=3).median(),week=p.rolling(7,min_periods=3).mean(),sd=p.rolling(7,min_periods=3).std(),season=np.cos(2*np.pi*y.index.dayofyear/365.25))).dropna().loc[start:end]
            parts.append(z)
        z=pd.concat(parts) if parts else pd.DataFrame();q=quality(z)
        if q['passes']:
            z=z.join(weather(city,sites)).dropna();q=quality(z)
            if q['passes']:z.to_csv(G/(city+'-features.csv'),index_label='day')
        result.append(dict(city=city,eligible=len(sites),**q))
    result.sort(key=lambda r:(not r['passes'],-r['multi'],-r['n'],r['city']))
    chosen=next((r['city'] for r in result if r['passes']),None)
    lock=dict(city=chosen,coverage=result);(G/'lock.json').write_text(json.dumps(lock,indent=2));print(result[:8],flush=True)
if __name__=='__main__':screen()
