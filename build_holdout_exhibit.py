"""Portable offline scored atlas. Fixed member order and timestamps for reproducible bytes."""
import hashlib,json,zipfile
from pathlib import Path
from verify_holdouts import scores
base=Path(__file__).resolve().parent;pub=base/'public'
def build():
    cat=pub/'holdout-data/catalog.json';res=scores(cat);c=json.loads(cat.read_bytes());assert sum(r[2] for r in res)==616
    files={'verify_holdouts.py':(base/'verify_holdouts.py').read_bytes()}
    for n in ['stations.html','stations.js','station-query.mjs','stations.css','style.css','research.css','atlas-ui.css','region.json','osm-context.json']:
        files['public/'+n]=(pub/n).read_bytes()
    html=files['public/stations.html'].decode()
    import re
    html=re.sub(r'<nav aria-label="Primary">.*?</nav>','<nav aria-label="Primary"><a href="stations.html?record=holdout" aria-current="page">Historical station explorer</a></nav>',html)
    html=re.sub(r'<nav id="recordNav".*?</nav>','<nav id="recordNav"><a href="?record=holdout" data-record="holdout">Historical holdouts</a></nav>',html)
    html=html.replace('<meta charset="utf-8">','<meta charset="utf-8"><script>if(!location.search)location.replace("?record=holdout"+location.hash)</script>')
    html=re.sub(r'<a href="geography.html\?product=spatial">Explore Hawanama.*?</a>','',html)
    files['public/stations.html']=html.encode()
    files['public/index.html']=b'<meta http-equiv="refresh" content="0;url=stations.html?record=holdout"><a href="stations.html?record=holdout">Open historical explorer</a>'
    for f in ['catalog.json',*sorted(c['days'].values())]:files['public/holdout-data/'+f]=(cat.parent/f).read_bytes()
    files['README.md']=b"""# Smog Replay: historical station holdouts
Local evaluation exhibit; retrospective predictions, never claims of issuance. Requires only Python 3 and a modern browser. Run python verify_holdouts.py for the six city/winter results, then python -m http.server 8797 --bind 127.0.0.1 --directory public and open http://127.0.0.1:8797/. No authentication or data downloads required. Select city, monitor and period; the CSV contains exactly the matched pairs behind the score table.
Source: PAQI/Hawanama monitor histories (>=18 hourly observations for the target day), Open-Meteo GFS previous runs, and frozen temperature/wind/persistence predictions from Smog Replay. CAMS/seasonal forecasts are not included. City sample sizes differ; four rows on one date are not independent dates. Source ledger hashes in holdout-data/catalog.json. Basemap: OpenStreetMap contributors / OpenMapTiles / OpenFreeMap. Source-specific redistribution review required before public release; this local exhibit grants no new rights."""
    files['SHA256SUMS.txt']=''.join(hashlib.sha256(v).hexdigest()+'  '+k+'\n' for k,v in sorted(files.items())).encode()
    output=base/'station-holdouts-v1.zip';tmp=output.with_suffix('.tmp')
    with zipfile.ZipFile(tmp,'w') as z:
        for name,raw in sorted(files.items()):
            i=zipfile.ZipInfo(name);i.compress_type=zipfile.ZIP_DEFLATED;z.writestr(i,raw)
    tmp.replace(output);print(output.name,output.stat().st_size,hashlib.sha256(output.read_bytes()).hexdigest())
if __name__=='__main__':build()
