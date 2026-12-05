"""Recompute historical model scores from the distributed archive alone (stdlib)."""
import hashlib,json,math,sys
from pathlib import Path
def scores(catalog):
    c=json.loads(catalog.read_bytes());assert c['kind']=='retrospective'
    groups={};seen=set()
    for day,f in sorted(c['days'].items()):
        assert Path(f).name==f
        raw=(catalog.parent/f).read_bytes();assert f==day+'-'+hashlib.sha256(raw).hexdigest()[:24]+'.json'
        for r in json.loads(raw):
            k=(r['site'],r['day']);assert k not in seen and r['day']==day;seen.add(k)
            assert r['kind']=='retrospective' and all(r[a] is None for a in ['issued','settled','cams','season'])
            assert all(math.isfinite(r[a]) for a in ['y','p','temp','wind'])
            g=groups.setdefault((c['stations'][k[0]]['city'],day[:4] if day[5:7]=='12' else str(int(day[:4])-1)),[])
            g.append(r)
    return [(city,yr,len(g),len({r['day'] for r in g}),*[sum(abs(r[k]-r['y']) for r in g)/len(g) for k in ['p','temp','wind']]) for (city,yr),g in sorted(groups.items())]
if __name__=='__main__':
    p=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parent/'public/holdout-data/catalog.json'
    print('| City | Winter starts | Station-days | Dates | Persistence | Temperature | Wind |\n|---|---:|---:|---:|---:|---:|---:|')
    for c,y,n,d,a,b,w in scores(p):print(f'| {c} | {y} | {n} | {d} | {a:.2f} | {b:.2f} | {w:.2f} |')
