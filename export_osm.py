# uv run --with mapbox-vector-tile==2.2.0 export_osm.py
"""Small offline OSM-derived context overlay; no standard raster tile prefetch."""
import gzip,json,math,subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import mapbox_vector_tile
ROOT=Path(__file__).resolve().parent
SOURCE='https://tiles.openfreemap.org/planet/20261122_124456_pt'
cache=ROOT/'source-playback/osm-vectors';cache.mkdir(exist_ok=True)
def index(z,lon,lat):
    return int((lon+180)/360*2**z),int((1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2*2**z)
def build(z,b):
    x0,y0=index(z,b[0],b[3]);x1,y1=index(z,b[2],b[1])
    paths={k:[] for k in ['river','road','boundary']}; labels=[]
    def tile(xy):
        x,y=xy;p=cache/f'{z}-{x}-{y}.pbf'
        if not p.exists():subprocess.run(['curl.exe','-fsSL','--compressed','--retry','2','--max-time','25',f'{SOURCE}/{z}/{x}/{y}.pbf','-o',str(p)],check=True)
        data=p.read_bytes()
        if data.startswith(b'\x1f\x8b'):data=gzip.decompress(data)
        return x,y,mapbox_vector_tile.decode(data,default_options={'y_coord_down':True})
    with ThreadPoolExecutor(max_workers=3) as pool:
        for x,y,ls in pool.map(tile,[(x,y) for x in range(x0,x1+1) for y in range(y0,y1+1)]):
            for layer,k in [('waterway','river'),('transportation','road'),('boundary','boundary'),('place','place')]:
                l=ls.get(layer,{});ext=l.get('extent',4096)
                def ll(pt):
                    a,c=pt;return [round((x+a/ext)/2**z*360-180,4),round(math.degrees(math.atan(math.sinh(math.pi*(1-2*(y+c/ext)/2**z)))),4)]
                for f in l.get('features',[]):
                    t=f['properties'];g=f['geometry'];klass=t.get('class')
                    if k=='place':
                        if g['type']=='Point' and klass in ('city','town') and 0<=g['coordinates'][0]<ext and 0<=g['coordinates'][1]<ext:
                            name=t.get('name:en') or t.get('name'); 
                            if name:labels.append([name,*ll(g['coordinates']),t.get('rank',99)])
                        continue
                    if k=='boundary' and str(t.get('admin_level'))!='4':continue
                    if k=='road' and klass not in (['motorway','trunk'] if z<=6 else ['motorway','trunk','primary','secondary']):continue
                    if k=='river' and klass not in ['river','canal']:continue
                    for line in ([g['coordinates']] if g['type']=='LineString' else g['coordinates'] if g['type']=='MultiLineString' else []):
                        if len(line)>1:paths[k].append('M'+'L'.join(','.join(map(str,ll(pt))) for pt in line))
    return dict(paths={k:''.join(v) for k,v in paths.items()},labels=sorted(labels,key=lambda r:r[3]))
areas=[('all',6,(60.5,23.3,77.9,37.3)),('south',9,(66.7,24.6,67.4,25.1)),('east',9,(73.6,30.8,74.9,32)),('twin',9,(72.75,33.45,73.35,33.86)),('peshawar',9,(71.32,33.78,71.82,34.21)),('multan',9,(71.23,29.98,71.76,30.43)),('quetta',9,(66.76,29.98,67.22,30.43)),('faisalabad',9,(72.83,31.23,73.34,31.64))]
o={k:{**build(z,b),'bbox':b} for k,z,b in areas}
(ROOT/'public/osm-context.json').write_text(json.dumps(o,separators=(',',':')),encoding='utf8')
print({k:{p:len(v) for p,v in l['paths'].items()} for k,l in o.items()})
