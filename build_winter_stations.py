"""Provider-ID-specific daily series. Hour-ending timestamps belong to preceding interval."""
from screen_history import *
import pandas as pd
from datetime import timedelta
ids=['1024c906582e42cc','2216975f45524fde','6a53bbe36400484c','eea288b3c4d7418e','1e48c2bc3d5d4b77','8461c694542143c5','b1855e24e6bb49d0','fc116f1068f643b3','23f4ac47431744ec','52e7c00fed5b4653','5bae3de5ea11466b','e0decb7284e949f2']
def monthly(t):
    end=t+pd.offsets.MonthBegin(1)
    r=history(ids,t.date().isoformat(),end.date().isoformat())
    return [(v['station_id'],v['timestamp_utc'],v['pm25']) for v in r['rows'] if valid(v)]
if __name__=='__main__':
    with ThreadPoolExecutor(max_workers=3) as pool:
        groups=list(pool.map(monthly,pd.date_range('2018-01-01','2026-11-01',freq='MS')))
    df=pd.DataFrame([r for g in groups for r in g],columns=['id','time','v']);df=df.drop_duplicates()
    if df.duplicated(['id','time']).any():raise ValueError('conflicting readings')
    df['day']=(pd.to_datetime(df.time,utc=True).dt.tz_convert('Asia/Karachi')-pd.Timedelta(seconds=1)).dt.strftime('%Y-%m-%d')
    out=[];labels={v['station_id']:v['display_name'].rsplit(', ',3)[-3] for v in json.loads(gzip.decompress((base/'source-full/metastations.json.gz').read_bytes())) if v['display_name'].count(', ')>=3}
    for k,g in df.groupby('id'):
        d=g.groupby('day').v.agg(['size','mean']);assert d['size'].max()<=24
        days=[[t,int(n),round(y,2) if n>=18 else None] for t,n,y in d.itertuples()]
        good=d[d['size']>=18];print(meta[k]['name'],len(good),good.index.min(),good.index.max())
        out.append(dict(id=k,name=meta[k]['name'],city=meta[k]['city'] or labels.get(k),days=days))
    (base/'public/full/network-history.json').write_text(json.dumps(out,separators=(',',':')),encoding='utf8')
