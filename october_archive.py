"""Bounded early replay acquisition; writes new snapshots only."""
from datetime import date,timedelta
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode
from pathlib import Path
import json,gzip,hashlib,subprocess,re
from fetch_paqi_daily import get,root
extra=root.parent/'october-replay'
def acquire():
    with ThreadPoolExecutor(3) as pool:list(pool.map(get,[date(2026,10,31)+timedelta(days=i) for i in range(14)]))
    ids=set()
    for f in sorted(root.glob('*.gz')):
        if f.name[:10]>'2026-11-13':continue
        for r in json.loads(gzip.decompress(f.read_bytes()))['forecasts']:
            k=r['station_id']
            if r['lead_days']==1 and re.fullmatch('[0-9a-f]{16}',k) and r.get('member_station_ids',[k])==[k]:ids.add(k)
    ids=sorted(ids);extra.mkdir(exist_ok=True)
    def download(url):
        path=extra/('hist-'+hashlib.sha256(url.encode()).hexdigest()[:20]+'.json.gz')
        if path.exists():return
        body=subprocess.check_output(['curl.exe','-sSL','--compressed','--max-time','60','--retry','1','-w','\n%{http_code}',url])
        data,_,code=body.rpartition(b'\n')
        if code==b'404':
            print('no archive:',url,flush=True);return
        if code!=b'200':raise RuntimeError(code)
        obj=json.loads(data);assert not obj['meta']['truncated']
        with path.open('xb') as f:f.write(gzip.compress(data,mtime=0))
    urls=['https://hawanama.org/api/v1/reports/stations/history?'+urlencode(dict(station_ids=','.join(ids[i:i+16]),start=start,end=end,parameters='pm25',include_punjab='true')) for start,end in [('2026-10-28','2026-11-04'),('2026-11-04','2026-11-11'),('2026-11-11','2026-11-15')] for i in range(0,len(ids),16)]
    with ThreadPoolExecutor(3) as pool:list(pool.map(download,urls))
    print(len(ids),len(urls),'sites/batches')
if __name__=='__main__':acquire()
