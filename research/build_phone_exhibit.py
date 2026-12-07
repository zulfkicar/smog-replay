"""Bundle the actual historical UI for a private real-device session, no listener or uploads."""
from pathlib import Path
import json,re,hashlib,gzip,base64
from verify_holdouts import scores
base=Path(__file__).resolve().parent
pub=base/'public'
def build():
    c=json.loads((pub/'holdout-data/catalog.json').read_bytes());assert sum(r[2] for r in scores(pub/'holdout-data/catalog.json'))==616
    data={}
    for p in [pub/'region.json',pub/'osm-context.json',pub/'holdout-data/catalog.json',*[pub/'holdout-data'/v for v in c['days'].values()]]:
        data[str(p.relative_to(pub)).replace('\\','/')]=json.loads(p.read_bytes())
    # No private directories, accounts, browser storage, external calls or response collection.
    html=(pub/'stations.html').read_text(encoding='utf8')
    html=re.sub(r'<nav aria-label="Primary">.*?</nav>','<span>Private device test · historical archive</span>',html)
    html=re.sub(r'<nav id="recordNav".*?</nav>','<nav id="recordNav"><a data-record="holdout" href="#product=station">Historical holdouts</a></nav>',html)
    html=re.sub(r'<a href="geography.html\?product=spatial">Explore Hawanama.*?</a>','',html)
    html=re.sub(r'<link rel="stylesheet" href="([^"]+)">',lambda m:'<style>'+ (pub/m[1]).read_text(encoding='utf8')+'</style>',html)
    packed=json.dumps(data,separators=(',',':'),ensure_ascii=False).replace('<','\\u003c')
    js=(pub/'stations.js').read_text(encoding='utf8');js=js[js.index('\n')+1:]
    js=js.replace("new URLSearchParams(location.search).get('record')==='holdout'","true")
    js=re.sub(r'async function get\(path\)\{.*?\}\n',"async function get(path){if(!Object.hasOwn(payload,path))throw Error('Not in snapshot');return payload[path]}\n",js,count=1)
    js=js.replace("history[push?'pushState':'replaceState'](null,'','#'+p)","try{history[push?'pushState':'replaceState'](null,'','#'+p)}catch{location.hash=p.toString()}")
    script=(pub/'station-query.mjs').read_text(encoding='utf8').replace('export ','')+'\nconst payload=JSON.parse(document.querySelector("#bundle").textContent);\n'+js
    # Native files can run inline classic scripts without ES module fetches.
    html=html.replace('<script type="module" src="stations.js"></script>','<script id="bundle" type="application/json">'+packed+'</script><script>(async()=>{'+script+'})()</script>')
    p=base/'station-explorer-offline.html';p.write_text(html,encoding='utf8')
    print(p.name,p.stat().st_size,hashlib.sha256(p.read_bytes()).hexdigest())
if __name__=='__main__':build()
