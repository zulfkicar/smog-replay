from pathlib import Path
from datetime import datetime,timedelta
import gzip,json,hashlib,statistics,math,sqlite3,tempfile
from score_early import settle
root=Path(__file__).resolve().parent;store=root/'winter-cache/prospective-2026'
path=store/'early-outlooks/2026-12-06.json';f=json.loads(path.read_bytes());t=datetime.fromisoformat(f['cutoff'])
def raw(ref):
    assert datetime.fromisoformat(ref['retrieved'])<=datetime.fromisoformat(f['issued'])
    b=gzip.decompress((store/'source'/(ref['sha256']+'.json.gz')).read_bytes());assert hashlib.sha256(b).hexdigest()==ref['sha256'];return json.loads(b)
count=0
for c in f['cities'].values():
    air=raw(c['cams_ref']);assert len(air['hourly']['pm2_5'])==24 and math.isclose(statistics.mean(air['hourly']['pm2_5']),c['cams'])
    readings=raw(c['obs_ref'])['rows']
    for s in c['sites']:
        vals={}
        for r in readings:
            dt=datetime.fromisoformat(r['timestamp_utc'].replace('Z','+00:00'));v=r['pm25']
            if r['station_id']==s['id'] and r['qc_state'] in ('raw','ok','OK') and isinstance(v,(int,float)) and math.isfinite(v) and v>=0 and dt.minute==dt.second==dt.microsecond==0 and t-timedelta(days=1)<dt<=t:vals[dt]=v
        assert len(vals)==s['hours']
        if len(vals)>=18:assert math.isclose(s['forecast'],statistics.mean(vals.values()));count+=1
        else:assert s['forecast'] is None
with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp);(p/'early-outlooks').mkdir();(p/'full').mkdir();(p/'early-outlooks'/path.name).write_bytes(path.read_bytes())
    c=next(iter(f['cities'].values()));s=next(s for s in c['sites'] if s['forecast'] is not None);db=sqlite3.connect(p/'ledger.sqlite');db.execute('create table truth(day,site,y,hours,settled)');db.execute('insert into truth values(?,?,?,?,?)',(f['day'],s['id'],0,24,'fixture'));db.commit();db.close()
    settle(p,p);z=json.loads((p/'full/early-outlook-score.json').read_bytes());assert list(z['sites'])==[s['id']] and z['sites'][s['id']]['carry_error']==s['forecast']
print('Verified',count,'station forecasts, four CAMS means, retained source hashes and isolated later-score join')
