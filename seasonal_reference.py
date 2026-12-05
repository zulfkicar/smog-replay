"""Freeze city/calendar-month climatology. Only complete historic daily means, before winter 2025."""
from pathlib import Path
import hashlib,json,statistics
from collections import defaultdict
root=Path(__file__).resolve().parent/'public/full'
def build():
    ids={'Lahore':'25135','Karachi':'23747','Islamabad':'25066','Rawalpindi':'5bae3de5ea11466b'}
    out={};sources={}
    for file in ['long-record.json','network-history.json']:
        source=(root/file).read_bytes();sources[file]=hashlib.sha256(source).hexdigest()
        data=json.loads(source)
        for s in data if isinstance(data,list) else data['stations']:
            city=(s.get('city') or '').title();site=str(s.get('sensor') or s.get('id'))
            if ids.get(city)!=site:continue
            vals=defaultdict(list)
            for d,n,y in s['days']:
                if d<'2025-12-01' and n>=18 and y is not None:vals[int(d[5:7])].append(y)
            out[city]={'site':site,'months':{m:{'n':len(v),'value':statistics.mean(v)} for m,v in vals.items() if len(v)>=30}}
    assert set(out)==set(ids) and all(all(m in v['months'] for m in [1,2,12]) for v in out.values())
    return json.dumps({'sources':sources,'cities':out},sort_keys=True,indent=2).encode()
if __name__=='__main__':
    raw=build();p=root/'seasonal-v1.json'
    if p.exists():assert p.read_bytes()==raw,'Frozen reference differs; do not replace it'
    else:p.write_bytes(raw)
    print(hashlib.sha256(raw).hexdigest())
