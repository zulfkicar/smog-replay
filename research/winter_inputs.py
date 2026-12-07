"""Bounded public-source retrieval. Keep provider records separate."""
from pathlib import Path
import gzip,json,sys,subprocess,hashlib
from urllib.parse import urlencode
from datetime import date
base=Path(__file__).resolve().parent
cache=base/'winter-cache';cache.mkdir(exist_ok=True)
coords={'lahore':(31.56,74.336),'karachi':(24.842,67.009),'islamabad':(33.724,73.118),'peshawar':(34.01,71.54)}
def fetch(url):
    return json.loads(subprocess.check_output(['curl.exe','-fsSL','--max-time','75',url]))
def retain(p,d):
    p.write_bytes(gzip.compress(json.dumps(d,separators=(',',':')).encode(),mtime=0))
if __name__=='__main__' and 'weather' in sys.argv:
    for yr in (2021,2022,2023,2024,2025):
        start=f'{yr}-11-01';end=f'{yr+1}-02-'+('29' if yr==2023 else '28')
        p=cache/f'gfs-{yr}.json.gz'
        if p.exists():continue
        q=dict(latitude=','.join(str(v[0]) for v in coords.values()),longitude=','.join(str(v[1]) for v in coords.values()),start_date=start,end_date=end,models='gfs_seamless',hourly='temperature_2m_previous_day2',timezone='Asia/Karachi')
        u='https://previous-runs-api.open-meteo.com/v1/forecast?'+urlencode(q)
        r=fetch(u);assert len(r)==4
        retain(p,dict(url=u,cities=dict(zip(coords,r))));print(yr,[sum(v is not None for v in s['hourly'][q['hourly']]) for s in r],flush=True)
if __name__=='__main__' and 'stations' in sys.argv:
    import requests
    from dotenv import dotenv_values
    key=dotenv_values(base.parents[2]/'Research/pm25-conformal/.env').get('OPENAQ_API_KEY')
    h={'X-API-Key':key}
    def api(path,**params):
        r=requests.get('https://api.openaq.org/v3/'+path,headers=h,params=params,timeout=40);r.raise_for_status();return r.json()
    co=next(c['id'] for c in api('countries',limit=1000)['results'] if c['code']=='PK')
    ls=api('locations',countries_id=co,parameters_id=2,limit=1000)['results']
    retain(cache/'openaq-pk.json.gz',ls)
    for l in ls:
        a,b=[date.fromisoformat(l[k]['utc'][:10]) for k in ['datetimeFirst','datetimeLast'] if l.get(k)] if l.get('datetimeFirst') and l.get('datetimeLast') else (None,None)
        if a and (b-a).days>=1460:print(l['id'],l['name'],a,b)
