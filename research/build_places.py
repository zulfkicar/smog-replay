"""Rebuild local district joins and dated fire context from retained source snapshots."""
from pathlib import Path
import json, math
from datetime import datetime, timedelta, timezone
base=Path(__file__).resolve().parent
pub=base/'public'
def read(p):return json.loads(p.read_bytes())
def write(p,obj):p.write_text(json.dumps(obj,separators=(',',':')),encoding='utf8')
def inside(x,y,ring):
    hit=False
    for (a,b),(c,d) in zip(ring,ring[1:]):
        if (b>y)!=(d>y) and x<(c-a)*(y-b)/(d-b)+a:hit=not hit
    return hit
meta=read(pub/'full/stations.json')['meta']; districts=[]
for f in read(pub/'districts-source.geojson')['features']:
    p=f['properties'];g=f['geometry'];polys=g['coordinates'] if g['type']=='MultiPolygon' else [g['coordinates']]
    pts=[v for poly in polys for v in poly[0]]; xs,ys=zip(*pts); box=[min(xs),max(xs),min(ys),max(ys)]
    ids=[]
    for k,m in meta.items():
        x,y=m['lon'],m['lat']
        if x is None or y is None or not(box[0]<=x<=box[1] and box[2]<=y<=box[3]):continue
        if any(inside(x,y,poly[0]) and not any(inside(x,y,r) for r in poly[1:]) for poly in polys):ids.append(k)
    rings=[[[round(x,3),round(y,3)] for x,y in r] for poly in polys for r in poly]
    districts.append(dict(id=str(p['dsid']),name=p['shapeName'],province=p['province'],box=box,ids=ids,rings=rings))
assert len({d['id'] for d in districts})==len(districts)
write(pub/'places.json',sorted(districts,key=lambda d:d['name']))
f=read(base/'source-20261121/fires.json');day=f['requested_date'];rows=[]
for feat in f['features']:
    p=feat['properties'];t=p['acq_datetime_utc']
    if datetime.fromisoformat(t.replace('Z','+00:00')).astimezone(timezone(timedelta(hours=5))).date().isoformat()==day:rows.append([*feat['geometry']['coordinates'],t,p['frp'],p['satellite']])
write(pub/'fire-context.json',{day:rows})
print(len(districts),'districts;',len(set(k for d in districts for k in d['ids'])),'located registry IDs;',len(rows),'regional detections')
import csv, hashlib
source=base/'source-20261121/kiln-inventory.csv'
assert hashlib.md5(source.read_bytes()).hexdigest()=='be569bbc6f30e5e3028e189538671ee5'
kilns=[[r['id'],float(r['lon']),float(r['lat']),r['type'],r['state']] for r in csv.DictReader(source.read_text(encoding='utf-8-sig').splitlines()) if r['country'].lower()=='pakistan']
write(pub/'kilns.json',kilns)
print(len(kilns),'inventory records, Zenodo 17897579')
