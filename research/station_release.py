"""Produce the first genuine multi-day station exhibit, locally only."""
import json,hashlib,zipfile,os,re
from pathlib import Path
from verify_station_snapshot import verify
def reconcile(root,report):
    stats=verify(root/'station-data/catalog.json');s=report['pooled']
    for k in ('issued','common_n'):assert stats[k]==s[k]
    assert stats['scored']==s['scored']
    for k,v in stats['pair'].items():assert abs(v-s[k])<1e-8
    for k,v in stats['common'].items():assert abs(v-s['common'][k]['mae'])<1e-8
    return stats
def package(root,output,stats):
    if output.exists() or stats['dates']<2 or not stats['common_n']:return False
    p=root/'station-data/catalog.json';c=json.loads(p.read_bytes());tmp=output.with_suffix('.tmp')
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
        for f in [p,*[p.parent/f for f in c['days'].values()]]:z.write(f,'public/station-data/'+f.name)
        for f in ['stations.html','stations.js','station-query.mjs','stations.css','style.css','research.css','atlas-ui.css','region.json','osm-context.json']:
            path=Path(__file__).resolve().parent/'public'/f
            if f!='stations.html':z.write(path,'public/'+f);continue
            html=path.read_text(encoding='utf8')
            html=re.sub(r'<nav aria-label="Primary">.*?</nav>','<nav aria-label="Primary"><a href="index.html">Issued station exhibit</a></nav>',html)
            html=re.sub(r'<nav id="recordNav".*?</nav>','<nav id="recordNav"><a href="index.html" data-record="prospective">Issued station snapshot</a></nav>',html)
            html=re.sub(r'<a href="geography.html\\?product=spatial">Explore Hawanama.*?</a>','',html)
            z.writestr('public/'+f,html)
        settled=[day for day,f in sorted(c['days'].items()) if any(r['y'] is not None for r in json.loads((p.parent/f).read_bytes()))]
        anchor='stations.html#product=station&day='+settled[-1]+'&from='+settled[0]+'&to='+settled[-1]
        z.writestr('public/index.html','<meta http-equiv="refresh" content="0;url='+anchor+'"><a href="'+anchor+'">Open issued station snapshot</a>')
        folder=Path(__file__).resolve().parent
        z.write(folder/'verify_station_snapshot.py','verify_station_snapshot.py')
        z.writestr('README.md','Local station-day exhibit. Run python verify_station_snapshot.py to verify checksums and reproduce matched scores. Run python -m http.server 8797 --bind 127.0.0.1 --directory public and open /stations.html. Select an issued day in the catalogue; today may be outside this snapshot. Other product routes belong to the full atlas. Station measurements from PAQI/Hawanama, CAMS Global via Open-Meteo, forecasts by Smog Replay. OpenStreetMap-derived context, OpenFreeMap/OpenMapTiles; attribution and redistribution terms must be reviewed before any external release. This local exhibit grants no additional rights.')
    os.replace(tmp,output);return True
