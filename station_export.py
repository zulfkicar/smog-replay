"""Export only allowlisted station fields. Content-addressed shards; catalogue commits last."""
from pathlib import Path
from datetime import datetime,timedelta,timezone
from collections import defaultdict
import json,hashlib,sqlite3,tempfile,os,math
BASE=Path(__file__).resolve().parent
PK=timezone(timedelta(hours=5))
def packed(o):return json.dumps(o,allow_nan=False,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
def write(p,raw):
    if p.exists() and p.read_bytes()==raw:return
    with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as tmp:tmp.write(raw);name=tmp.name
    os.replace(name,p)
def export(ledger,cfg,dest,asof):
    dest.mkdir(parents=True,exist_ok=True);roster={}
    for city,c in cfg['cities'].items():
        for s in c['sites']:
            assert s['id'] not in roster
            roster[s['id']]=dict(city=city,**{k:s[k] for k in ('name','lat','lon')})
    con=sqlite3.connect(ledger.resolve().as_uri()+'?mode=ro',uri=True);con.row_factory=sqlite3.Row
    grouped=defaultdict(list);latest=None
    try:
        con.execute('BEGIN')
        for r in con.execute("""SELECT f.day,f.site,f.city,f.issued,f.temp,f.wind,f.p,b.season,b.cams,b.evidence AS be,t.y,t.hours,t.settled FROM fc f LEFT JOIN baselines b USING(day,site) LEFT JOIN truth t USING(day,site) ORDER BY f.day,f.site"""):
            assert roster[r['site']]['city']==r['city']
            stamp=datetime.fromisoformat(r['issued']);assert stamp.tzinfo and stamp.astimezone(PK).date()<datetime.fromisoformat(r['day']).date()
            latest=max(latest or r['issued'],r['issued']);ev=json.loads(r['be'] or '{}').get('cams') or {}
            grouped[r['day']].append({**{k:r[k] for k in ['day','site','issued','temp','wind','p','season','cams','y','hours','settled']},'camsRetrieved':ev.get('retrieved')})
    finally:con.close()
    days={}
    for day,rows in grouped.items():
        raw=packed(rows);fn=day+'-'+hashlib.sha256(raw).hexdigest()[:24]+'.json';write(dest/fn,raw);days[day]=fn
    cat=dict(version=1,asof=asof,latestIssue=latest,firstTarget='2026-12-06',lastTarget=cfg['last_target'],units='µg/m³',target='PKT calendar-day station mean, minimum 18 measured hours',models={k:m['sha256'] for k,m in cfg['frozen']['models'].items()},camsPoints={k:[c['lat'],c['lon']] for k,c in cfg['cities'].items()},stations=roster,days=days)
    write(dest/'catalog.json',packed(cat));return cat
if __name__=='__main__':
    p=BASE/'winter-cache/prospective-2026';export(p/'ledger.sqlite',json.loads((p/'protocol.json').read_bytes()),BASE/'public/station-data',datetime.now(PK).isoformat())
