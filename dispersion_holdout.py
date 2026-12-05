from screen_history import *
import pandas as pd
ids=sorted(k for k,m in meta.items() if m['city']=='Karachi' and m['lat'] and len(k)==16 and not any(w in m['name'].lower() for w in ['consul','embass','airport','indoor','test']))
rows=[]
for a,b in [('2025-11-20','2025-12-01'),('2025-12-01','2026-01-01'),('2026-01-01','2026-02-01'),('2026-02-01','2026-03-01'),('2026-03-01','2026-03-02')]:
    for i in range(0,len(ids),8):
        for r in history(ids[i:i+8],a,b)['rows']:
            if valid(r):rows.append((r['station_id'],r['timestamp_utc'],r['pm25']))
d=pd.DataFrame(rows,columns=['id','utc','y']).drop_duplicates();assert not d.duplicated(['id','utc']).any()
d['day']=(pd.to_datetime(d.utc,utc=True).dt.tz_convert('Asia/Karachi')-pd.Timedelta(seconds=1)).dt.strftime('%Y-%m-%d')
out=[]
for k,g in d.groupby('id'):
    daily=g.groupby('day').y.agg(['size','mean']);assert daily['size'].max()<=24
    out.append(dict(id=k,name=meta[k]['name'],city='Karachi',days=[[t,int(n),v if n>=18 else None] for t,n,v in daily.itertuples()]))
(cache/'dispersion'/'holdout.json').write_text(json.dumps(dict(eligible=ids,stations=out),allow_nan=False));print(len(ids),len(out),'registry IDs / IDs with readings')
