"""Evaluate locked estimators; never train. Inputs and matched predictions stay local."""
from screen_history import *
import pandas as pd,numpy as np,joblib,sklearn
R=cache/'frozen-wind'; manifest=json.loads((R/'manifest.json').read_bytes());models={}
for name,m in manifest['models'].items():
    path=R/(name+'.joblib');assert hashlib.sha256(path.read_bytes()).hexdigest()==m['sha256'] and manifest['sklearn']==sklearn.__version__
    models[name]=joblib.load(path)
city='Multan' if sys.argv[1:]==['multan'] else 'Faisalabad'
lat,lon=(30.20,71.47) if city=='Multan' else (31.42,73.08)
prefix='multan-' if city=='Multan' else ''
ids=sorted(k for k,m in meta.items() if m['city']==city and m['lat'] and m['lon'] and re.fullmatch('[0-9a-f]{16}',k) and not any(w in m['name'].lower() for w in ['consul','embass','airport','indoor','test']))
for path in [cache/'held-out-predictions.csv',cache/'dispersion/karachi-ledger.csv']:
    old=pd.read_csv(path);assert set(ids).isdisjoint(old.site.astype(str))
def period(begin,end): # dates inclusive
    first=pd.Timestamp(begin);last=pd.Timestamp(end);lag=first-pd.Timedelta(days=12)
    u='https://previous-runs-api.open-meteo.com/v1/forecast?'+urlencode(dict(latitude=lat,longitude=lon,models='gfs_seamless',start_date=str(lag.date()),end_date=end,timezone='Asia/Karachi',wind_speed_unit='ms',hourly='temperature_2m_previous_day2,wind_speed_10m_previous_day2'))
    path=R/(prefix+begin+'-weather.json.gz')
    if not path.exists():retain(path,dict(url=u,data=fetch(u)))
    raw=json.loads(gzip.decompress(path.read_bytes()));assert raw['url']==u
    r=raw['data'];h=r['hourly'];assert r['utc_offset_seconds']==18000
    w=[]
    for var,unit in [('temperature_2m_previous_day2','°C'),('wind_speed_10m_previous_day2','m/s')]:
        assert r['hourly_units'][var]==unit
        s=pd.Series(h[var],index=pd.to_datetime(h['time']),dtype=float);assert s.index.is_unique
        a=s.resample('D').agg(['mean','min','max','count']);a=a.where(a['count']==24)
        if not w:a['delta']=a['mean'].diff();w.append(a[['mean','min','max','delta']])
        else:w.append(a[['mean','max']].add_prefix('wind_'))
    weather=pd.concat(w,axis=1);rows=[]
    t=lag
    stop=last+pd.Timedelta(days=1,hours=1) # include hour ending at next midnight, not a future date
    while t<stop:
        b=min(t+pd.Timedelta(days=28),stop)
        for i in range(0,len(ids),6):
            obs=history(ids[i:i+6],str(t.date()),b.tz_localize('Asia/Karachi').isoformat() if b.hour else str(b.date()))
            rows.extend((x['station_id'],x['timestamp_utc'],x['pm25']) for x in obs['rows'] if valid(x))
        t=b
    df=pd.DataFrame(rows,columns=['site','utc','y']).drop_duplicates();assert not df.duplicated(['site','utc']).any()
    df['day']=(pd.to_datetime(df.utc,utc=True).dt.tz_convert('Asia/Karachi')-pd.Timedelta(seconds=1)).dt.tz_localize(None).dt.normalize()
    groups=[]
    for site,g in df.groupby('site'):
        d=g.groupby('day').y.agg(['size','mean']);assert d['size'].max()<=24
        y=d['mean'].where(d['size']>=18).asfreq('D');p=y.shift()
        f=pd.DataFrame(dict(y=y,p=p,gap=p-y.shift(2),trend=p-p.rolling(7,min_periods=3).median(),week=p.rolling(7,min_periods=3).mean(),sd=p.rolling(7,min_periods=3).std(),season=np.cos(2*np.pi*y.index.dayofyear/365.25))).join(weather)
        groups.append(f.loc[begin:end].dropna().assign(site=site))
    z=pd.concat(groups).sort_index() if groups else pd.DataFrame()
    out=dict(begin=begin,end=end,eligible=len(ids),n=len(z),days=z.index.nunique(),stations=[],ci={})
    if z.empty:return out
    assert not z.reset_index().duplicated(['day','site']).any()
    for name,m in models.items():z[name]=np.maximum(0,z.p+.6*m.predict(z[manifest['models'][name]['cols']]))
    z.to_csv(R/(prefix+begin+'-matched.csv'),index_label='day')
    def score(x):return {k:float((x[k]-x.y).abs().mean()) for k in ['p','temp','wind']}
    out['mae']=score(z)
    for k,g in z.groupby('site'):out['stations'].append(dict(name=meta[k]['name'],n=len(g),**score(g)))
    for k in ['p','temp']:
        dif=(z[k]-z.y).abs()-(z.wind-z.y).abs()
        blocks=dif.groupby((z.index-first).days//7).agg(['sum','size']).to_numpy()
        if len(blocks)>=4:
            b=blocks[np.random.default_rng(918).integers(len(blocks),size=(5000,len(blocks)))]
            out['ci'][k]=np.percentile(b[:,:,0].sum(1)/b[:,:,1].sum(1),[2.5,97.5]).tolist()
    return out
if __name__=='__main__':
    rs=[period('2025-12-01','2026-02-28'),period('2026-12-01','2026-12-04')]
    out={'city':city,'freeze':manifest,'periods':rs}
    (base/'public/full'/ (city.lower()+'-wind.json')).write_text(json.dumps(out,allow_nan=False))
    for r in rs:print({k:v for k,v in r.items() if k!='stations'},len(r['stations']))
