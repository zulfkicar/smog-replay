"""Read already settled evidence. Never substitute or alter an issued forecast."""
import json,sqlite3,hashlib
from station_export import packed,write
def settle(store,root):
    public=root/'full/early-outlook.json';receipt=store/'early-outlooks/2026-12-06.json'
    if not receipt.exists():return
    forecast=json.loads(receipt.read_bytes());day=forecast['day'];scores={}
    con=sqlite3.connect((store/'ledger.sqlite').resolve().as_uri()+'?mode=ro',uri=True)
    try:truth={s:(y,n,t) for s,y,n,t in con.execute('select site,y,hours,settled from truth where day=?',(day,))}
    finally:con.close()
    for city,c in forecast['cities'].items():
        for site in c['sites']:
            if site['id'] not in truth or site['forecast'] is None:continue
            y,n,t=truth[site['id']]
            scores[site['id']]=dict(y=y,hours=n,settled=t,carry_error=abs(site['forecast']-y),cams_error=abs(c['cams']-y),season_error=abs(c['seasonal']-y))
    write(root/'full/early-outlook-score.json',packed(dict(day=day,issue=forecast['issued'],receipt_sha256=hashlib.sha256(receipt.read_bytes()).hexdigest(),sites=scores)))
