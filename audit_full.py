"""Check every cached grid and every exact-time observation index without contacting a provider."""
from full_archive import PUB,CACHE,read,dt,Counter,frames,PK
import gzip,json,math
def audit():
    cat=read(PUB/'catalog.json');net=read(PUB/'stations.json')
    expected={f['key']:f for f in frames()}; fs=cat['frames'];actual={f['key'] for f in fs}
    assert len(actual)==len(fs) and all(expected[f['key']]==f for f in fs)
    assert not (set(expected)-actual-set(cat['errors'])), 'incomplete harvest'
    times=set();gaps=0;late=0
    for f in fs:
        g=read(PUB/'grids'/(f['key']+'.json'));assert f['valid']==g['valid']
        assert sum(x is not None for x in g['values'])==g['count'] and g['w']*g['h']==len(g['values'])
        late+=dt.datetime.fromisoformat(g['issued'])>=dt.datetime.fromisoformat(g['valid'])
        times.add(f['valid'])
    stations=set();n=0;qc=Counter()
    for day in sorted({t[:10] for t in times}):
        obs=read(PUB/'observations'/f'{day}.json')
        for t in sorted(t for t in times if t.startswith(day)):
            assert t in obs
            if not obs[t]:gaps+=1
            for k,(v,flag) in obs[t].items():
                assert v>=0 and k in net['meta'];stations.add(k);n+=1;qc[flag]+=1
    # Independent source-to-display audit: match every exact UTC label, value and QC flag.
    original={t:{} for t in times}
    for p in CACHE.glob('hist-*.json.gz'):
        with gzip.open(p,'rt',encoding='utf8') as stream:source=json.load(stream)
        for row in source['rows']:
            t=dt.datetime.fromisoformat(row['timestamp_utc']).astimezone(PK).isoformat();v=row['pm25']
            if t in times and isinstance(v,(int,float)) and math.isfinite(v) and v>=0:
                original[t][row['station_id']]=[v,row.get('qc_state')]
    for day in sorted({t[:10] for t in times}):
        obs=read(PUB/'observations'/f'{day}.json')
        assert all(obs[t]==original[t] for t in times if t.startswith(day))
    for day in cat['estimates']:
        e=read(PUB/'estimates'/f'{day}.json');assert len(e['values'])==e['h']*e['w']
    assert n==net['matched'] and len(stations)==net['reporting']
    print('runs',cat['runs'],'verified grids',len(fs),'/',len(expected),'valid hours',len(times),'from',min(times),'to',max(times))
    print('estimates',len(cat['estimates']),'empty observation times',gaps,'reported sites',len(stations),'station-hours',n,'QC',dict(qc),'late-generated grids',late,'errors',cat['errors'])
if __name__=='__main__':audit()
