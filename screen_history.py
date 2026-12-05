from winter_inputs import *
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import re,time,math
meta=json.loads((base/'public/full/stations.json').read_bytes())['meta']
def history(ids,a,b):
    url='https://hawanama.org/api/v1/reports/stations/history?'+urlencode(dict(station_ids=','.join(ids),start=a,end=b,parameters='pm25',include_punjab='true'))
    p=cache/('hist-'+hashlib.sha256(url.encode()).hexdigest()[:18]+'.json.gz')
    if p.exists():return json.loads(gzip.decompress(p.read_bytes()))
    r=fetch(url);assert not r['meta']['truncated'] and r['meta']['units']['pm25']=='µg/m³';retain(p,r);return r
def valid(r):return r['qc_state'].lower() in ('ok','raw') and isinstance(r['pm25'],(float,int)) and math.isfinite(r['pm25']) and r['pm25']>=0
if __name__=='__main__':
    ids=sorted(k for k in meta if re.fullmatch('[0-9a-f]{16}',k))
    def sample(i):return history(ids[i:i+25],'2021-12-15','2021-12-17')['rows']
    with ThreadPoolExecutor(max_workers=3) as pool:counts=Counter(r['station_id'] for rows in pool.map(sample,range(0,len(ids),25)) for r in rows if valid(r))
    print([(k,meta[k]['name'],n) for k,n in counts.most_common(40)],flush=True)
    (cache/'screened.json').write_text(json.dumps(counts))
