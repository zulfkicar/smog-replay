"""Score archived geographic forecast cells, never the later daily estimates."""
import json, math
from collections import defaultdict
from pathlib import Path
root=Path(__file__).parent/'public/full'
def load(p):return json.loads(p.read_bytes())
catalog=load(root/'catalog.json'); meta=load(root/'stations.json')['meta'];obs={}
for p in (root/'observations').glob('*.json'):obs.update(load(p))
stats=defaultdict(lambda:[0,0.,0.,0.,0.,0.,0,0,0])
series=defaultdict(list)
for f in catalog['frames']:
    g=load(root/'grids'/(f['key']+'.json'))
    if g['issued']>=f['valid']:continue
    for k,(y,qc) in obs[f['valid']].items():
        m=meta[k]
        if qc not in ('OK','ok','raw') or m['lat'] is None or m['lon'] is None:continue
        i=math.floor((m['lon']-g['west'])/g['step']+.5);j=math.floor((m['lat']-g['south'])/g['step']+.5)
        if not(0<=i<g['w'] and 0<=j<g['h']):continue
        x=g['values'][j*g['w']+i]
        if x is None:continue
        prior=obs.get(f['init'],{}).get(k)
        lag=prior[0] if prior and prior[1] in ('raw','ok','OK') and f['init']<=g['issued'] else None
        series[k].append([f['valid'],f['h'],x,y,lag])
        a=stats[k,f['h']];e=x-y
        for n,v in enumerate([1,abs(e),e,e*e,x,y,int(x>=150 and y>=150),int(x>=150 and y<150),int(x<150 and y>=150)]):a[n]+=v
out=dict(start=catalog['frames'][0]['day'],end=catalog['frames'][-1]['day'],stations={k:{'name':meta[k]['name'],'city':meta[k]['city'] or 'Unknown','scores':{h:a for (s,h),a in stats.items() if s==k}} for k in sorted({k for k,h in stats})})
(root/'skill.json').write_text(json.dumps(out,separators=(',',':')),encoding='utf8')
directory=root/'series';directory.mkdir(exist_ok=True)
cities=defaultdict(dict)
for k,rows in series.items():cities[out['stations'][k]['city']][k]=rows
index={}
for i,(city,records) in enumerate(sorted(cities.items())):
    index[city]=str(i)+'.json'
    (directory/index[city]).write_text(json.dumps(records,separators=(',',':')),encoding='utf8')
(directory/'index.json').write_text(json.dumps(index),encoding='utf8')
print(len(out['stations']),sum(a[0] for a in stats.values()),'matched forecast-observation pairs')
