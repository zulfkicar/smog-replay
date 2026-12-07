from winter_inputs import *
from datetime import datetime,timedelta
from concurrent.futures import ThreadPoolExecutor
import requests,threading,time,math
D=cache/'dispersion';D.mkdir(exist_ok=True)
from eccodes import codes_new_from_message,codes_get,codes_release,codes_grib_find_nearest
decode_lock=threading.Lock()
tls=threading.local()
def session():
    if not hasattr(tls,'s'):tls.s=requests.Session()
    return tls.s
def height(day):
    from eccodes import codes_new_from_message,codes_get,codes_release,codes_grib_find_nearest
    p=D/(day.isoformat()+'.json')
    if p.exists():return
    init=day-timedelta(days=1);stamp=init.strftime('%Y%m%d')
    u=f'https://noaa-gefs-pds.s3.amazonaws.com/gefs.{stamp}/00/atmos/pgrb2bp5/gec00.t00z.pgrb2b.0p50.f030'
    for attempt in range(3):
        try:
            idx=session().get(u+'.idx',timeout=25);idx.raise_for_status();lines=idx.text.splitlines()
            i=next(i for i,v in enumerate(lines) if ':HPBL:surface:30 hour fcst:' in v);lo=int(lines[i].split(':')[1]);hi=int(lines[i+1].split(':')[1])-1
            assert 0<hi-lo<2000000
            # Unique query prevents intermediary caches from mixing byte ranges.
            r=session().get(u+'?field=hpbl',headers={'Range':f'bytes={lo}-{hi}'},timeout=30);assert r.status_code==206 and len(r.content)==hi-lo+1
            decode_lock.acquire()
            h=codes_new_from_message(r.content)
            try:
                keys=[codes_get(h,k) for k in ['dataDate','dataTime','endStep','units','parameterCategory','parameterNumber']]
                # NCEP local-table 0/3/196 is HPBL in metres; ecCodes may report its unit as unknown.
                assert int(keys[0])==int(stamp) and int(keys[1])==0 and int(keys[2])==30 and keys[3] in ('m','unknown') and keys[4:]==[3,196] and codes_get(h,'discipline')==0 and codes_get(h,'centre')=='kwbc',keys
                cells={c:dict(codes_grib_find_nearest(h,la,lo)[0]) for c,(la,lo) in coords.items()}
            finally:
                codes_release(h);decode_lock.release()
            p.write_text(json.dumps(dict(url=u,init=stamp+'00',lead=30,units='m',index=lines[i],cells=cells)));return
        except Exception as e:
            if attempt==2:raise
            time.sleep(1+attempt)
def winds(year):
    p=D/f'wind-{year}.json.gz'
    if p.exists():return
    q=dict(latitude=','.join(str(v[0]) for v in coords.values()),longitude=','.join(str(v[1]) for v in coords.values()),start_date=f'{year}-11-01',end_date=f'{year+1}-02-'+('29' if year==2023 else '28'),models='gfs_seamless',hourly='wind_speed_10m_previous_day2',wind_speed_unit='ms',timezone='Asia/Karachi')
    u='https://previous-runs-api.open-meteo.com/v1/forecast?'+urlencode(q);rs=fetch(u);assert len(rs)==4;retain(p,dict(url=u,cities=dict(zip(coords,rs))))
if __name__=='__main__':
    years=[2022,2023,2024,2025]
    for y in years:winds(y)
    days=[date(y,12,1)+timedelta(days=i) for y in years for i in range((date(y+1,3,1)-date(y,12,1)).days)]
    if 'pilot' in sys.argv:days=days[:1]
    with ThreadPoolExecutor(max_workers=6) as pool:
        for i,_ in enumerate(pool.map(height,days)):
            if i%50==0:print('verified',i+1,flush=True)
