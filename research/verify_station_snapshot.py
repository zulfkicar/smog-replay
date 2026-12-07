"""Standard-library, read-only reproduction. Usage: python verify_station_snapshot.py [catalog.json]"""
import hashlib,json,sys,math
from pathlib import Path
from datetime import datetime,timedelta,timezone
def verify(path):
    c=json.loads(path.read_bytes());assert c['version']==1;seen=set();rows=[];pk=timezone(timedelta(hours=5))
    for day,f in sorted(c['days'].items()):
        assert Path(f).name==f
        raw=(path.parent/f).read_bytes();assert f==day+'-'+hashlib.sha256(raw).hexdigest()[:24]+'.json'
        for r in json.loads(raw):
            key=(day,r['site']);assert key not in seen and r['day']==day and r['site'] in c['stations'];seen.add(key)
            assert datetime.fromisoformat(r['issued']).astimezone(pk).date().isoformat()<day
            if r['y'] is not None:
                assert 18<=r['hours']<=24 and datetime.fromisoformat(r['settled']).astimezone(pk).date().isoformat()>day
            rows.append(r)
    def scores(z,keys):return {k:sum(abs(r[k]-r['y']) for r in z)/len(z) for k in keys} if z else {}
    keys=['temp','p','wind','season','cams'];settled=[r for r in rows if r['y'] is not None];common=[r for r in settled if all(r[k] is not None for k in keys)]
    return dict(issued=len(rows),scored=len(settled),dates=len({r['day'] for r in settled}),common_n=len(common),pair=scores(settled,['temp','p','wind']),common=scores(common,keys))
if __name__=='__main__':
    f=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parent/'public/station-data/catalog.json';r=verify(f)
    print('Issued: {issued}; settled: {scored}; five-way matched: {common_n}'.format(**r))
    print('| Model | Five-way MAE (µg/m³) |\n|---|---:|')
    for k,v in r['common'].items():print(f'| {k} | {v:.2f} |')
    if not r['common']:print('No settled five-way comparison yet.')
