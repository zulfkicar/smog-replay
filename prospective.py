"""Local winter benchmark. Real-clock entry point; no historical issuance or training."""
from winter_enroll import enroll,P,PK
from winter_inputs import base,cache,fetch,hashlib,json,gzip,urlencode
from pathlib import Path
from datetime import datetime,time,timedelta,date
import sqlite3,math,sys,os
import numpy as np,pandas as pd,joblib,sklearn
END=date(2027,2,28);START=date(2026,12,5)
def now():return datetime.now(PK)
def midnight(day):return datetime.combine(day,time(),PK)
def db(path):
    con=sqlite3.connect(path);con.row_factory=sqlite3.Row
    con.executescript("""PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS fc(day TEXT,site TEXT,city TEXT,issued TEXT,p REAL,temp REAL,wind REAL,evidence TEXT,PRIMARY KEY(day,site));
CREATE TABLE IF NOT EXISTS truth(day TEXT,site TEXT,settled TEXT,y REAL,hours INTEGER,evidence TEXT,PRIMARY KEY(day,site),FOREIGN KEY(day,site) REFERENCES fc(day,site));""")
    con.execute("""CREATE TABLE IF NOT EXISTS baselines(day TEXT,site TEXT,season REAL,cams REAL,evidence TEXT,PRIMARY KEY(day,site),FOREIGN KEY(day,site) REFERENCES fc(day,site))""")
    for table in ['fc','truth','baselines']:
        for op in ['UPDATE','DELETE']:
            con.execute(f"CREATE TRIGGER IF NOT EXISTS immutable_{table}_{op} BEFORE {op} ON {table} BEGIN SELECT RAISE(ABORT,'immutable record'); END")
    return con
def save(url):
    raw=fetch(url);content=json.dumps(raw,separators=(',',':')).encode();key=hashlib.sha256(content).hexdigest()
    folder=P/'source';folder.mkdir(exist_ok=True);p=folder/(key+'.json.gz')
    if not p.exists():p.write_bytes(gzip.compress(content,mtime=0))
    return raw,dict(url=url,sha256=key,retrieved=now().isoformat())
def observations(sites,start,end,with_slots=False):
    q=dict(station_ids=','.join(sites),start=start.isoformat(),end=end.isoformat(),parameters='pm25',include_punjab='true')
    r,ref=save('https://hawanama.org/api/v1/reports/stations/history?'+urlencode(q))
    assert not r['meta']['truncated'] and r['meta']['units']['pm25']=='µg/m³'
    buckets={}
    for row in r['rows']:
        k=row['station_id'];v=row['pm25'];t=datetime.fromisoformat(row['timestamp_utc'].replace('Z','+00:00')).astimezone(PK)
        if k not in sites or not start<t<=end or row['qc_state'] not in ('OK','ok','raw') or not isinstance(v,(int,float)) or not math.isfinite(v) or v<0:continue
        if t.minute or t.second or t.microsecond:continue
        day=(t-timedelta(seconds=1)).date();slots=buckets.setdefault((k,day),{});assert t not in slots or slots[t]==v;slots[t]=v
    daily={k:(float(np.mean(list(vals.values()))),len(vals)) for k,vals in buckets.items() if len(vals)>=18}
    return (daily,ref,buckets) if with_slots else (daily,ref)
def met(city,target):
    q=dict(latitude=city['lat'],longitude=city['lon'],models='gfs_seamless',hourly='temperature_2m_previous_day2,wind_speed_10m_previous_day2',wind_speed_unit='ms',timezone='Asia/Karachi',start_date=str(target-timedelta(days=1)),end_date=str(target))
    r,ref=save('https://previous-runs-api.open-meteo.com/v1/forecast?'+urlencode(q));h=r['hourly'];a,b=q['hourly'].split(',')
    assert r['utc_offset_seconds']==18000 and r['hourly_units'][a]=='°C' and r['hourly_units'][b]=='m/s'
    ix=pd.date_range(str(target-timedelta(days=1)),periods=48,freq='h')
    assert pd.to_datetime(h['time']).equals(ix)
    v=np.array(h[a],dtype=float);w=np.array(h[b],dtype=float)[24:];assert np.isfinite(v).all() and np.isfinite(w).all()
    return dict(mean=v[24:].mean(),min=v[24:].min(),max=v[24:].max(),delta=v[24:].mean()-v[:24].mean(),wind_mean=w.mean(),wind_max=w.max()),ref
SEASON_SHA='01c7c8125c078d7c7bc835c34fb0c8f1a2feb4d63c53a2b82e28835aa44bf67a'
def seasonal(city,target):
    raw=(Path(__file__).resolve().parent/'public/full/seasonal-v1.json').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=SEASON_SHA:raise ValueError('seasonal reference mismatch')
    return json.loads(raw)['cities'][city]['months'][str(target.month)]['value']
def cams(c,target):
    u='https://air-quality-api.open-meteo.com/v1/air-quality?'+urlencode(dict(latitude=c['lat'],longitude=c['lon'],domains='cams_global',hourly='pm2_5',timezone='Asia/Karachi',start_date=str(target),end_date=str(target)))
    r,ref=save(u);h=r['hourly']
    if r['utc_offset_seconds']!=18000 or r['hourly_units']['pm2_5'] not in ('μg/m³','µg/m³') or h['time']!=[f'{target}T{i:02d}:00' for i in range(24)]:raise ValueError('invalid CAMS time axis or units')
    vals=h['pm2_5']
    if len(vals)!=24 or not all(isinstance(x,(float,int)) and math.isfinite(x) and x>=0 for x in vals):raise ValueError('incomplete CAMS day')
    if datetime.fromisoformat(ref['retrieved'])>=midnight(target):raise ValueError('late CAMS retrieval')
    return float(np.mean(vals)),ref
def model_inputs(obs,k,target,weather):
    d=[obs.get((k,target-timedelta(days=i)),(None,0))[0] for i in range(1,8)];v=[x for x in d if x is not None]
    if d[0] is None or d[1] is None or len(v)<3:return None
    return dict(p=d[0],gap=d[0]-d[1],trend=d[0]-np.median(v),week=np.mean(v),sd=np.std(v,ddof=1),season=np.cos(2*np.pi*target.timetuple().tm_yday/365.25),**weather)
def window(t):return START<=t.date()<END and t.hour>=22
def issue(con,target,k,city,x,models,freeze,refs,comparison):
    preds={}
    for n in ['temp','wind']:
        cols=freeze['models'][n]['cols'];preds[n]=max(0,x['p']+.6*models[n].predict(pd.DataFrame([x])[cols])[0])
    stamp=now()
    if not window(stamp) or target!=stamp.date()+timedelta(days=1):return
    with con:
        row=con.execute('INSERT OR IGNORE INTO fc VALUES(?,?,?,?,?,?,?,?)',(str(target),k,city,stamp.isoformat(),x['p'],preds['temp'],preds['wind'],json.dumps(dict(refs=refs,features=x,model_hashes={n:m['sha256'] for n,m in freeze['models'].items()}))))
        if row.rowcount:
            con.execute('INSERT INTO baselines VALUES(?,?,?,?,?)',(str(target),k,comparison[0],comparison[1],json.dumps(comparison[2])))
def run():
    t=now();cfg=enroll();freeze=cfg['frozen'];models={};issues=[];con=db(P/'ledger.sqlite')
    for n,m in freeze['models'].items():
        path=cache/'frozen-wind'/(n+'.joblib');assert sklearn.__version__==freeze['sklearn'] and hashlib.sha256(path.read_bytes()).hexdigest()==m['sha256'];models[n]=joblib.load(path)
    target=t.date()+timedelta(days=1)
    for city,c in cfg['cities'].items():
        ids=[s['id'] for s in c['sites']]
        if window(t):
            try:
                weather,source=met(c,target);obs,ref=observations(ids,midnight(target-timedelta(days=7)),t)
                clim=seasonal(city,target)
                try:air,airref=cams(c,target)
                except Exception as e:air,airref=None,None;issues.append(city+' CAMS unavailable: '+repr(e))
                for k in ids:
                    x=model_inputs(obs,k,target,weather)
                    if x:issue(con,target,k,city,x,models,freeze,[source,ref],(clim,air,dict(cams=airref,season_sha256=SEASON_SHA)))
            except Exception as e:issues.append(city+' issue: '+repr(e))
        pending=con.execute('SELECT DISTINCT f.day FROM fc f LEFT JOIN truth t USING(day,site) WHERE f.city=? AND t.site IS NULL AND f.day<? ORDER BY f.day',(city,str(t.date()))).fetchall()
        for (day,) in pending:
            date0=date.fromisoformat(day)
            if t.date()>END+timedelta(days=3):continue
            try:
                # A full day must have ended; first qualifying retrieved truth is locked.
                stop=midnight(date0+timedelta(days=1));obs,ref=observations(ids,midnight(date0),min(now(),stop+timedelta(seconds=1)))
                with con:
                    for k in ids:
                        if (k,date0) in obs and con.execute('SELECT 1 FROM fc WHERE site=? AND day=?',(k,day)).fetchone():
                            y,n=obs[k,date0];con.execute('INSERT OR IGNORE INTO truth VALUES(?,?,?,?,?,?)',(day,k,now().isoformat(),y,n,json.dumps(ref)))
            except Exception as e:issues.append(city+' settlement '+day+': '+repr(e))
    def stats(city=None):
        clause=' WHERE f.city=?' if city else '';args=(city,) if city else ()
        n=con.execute('SELECT count(*) FROM fc f'+clause,args).fetchone()[0]
        row=con.execute('SELECT count(*) scored,count(distinct day) days, avg(abs(temp-y)) temp, avg(abs(wind-y)) wind, avg(abs(p-y)) p FROM fc f JOIN truth USING(day,site)'+clause,args).fetchone()
        parts=['temp','wind','p','season','cams']
        z=con.execute('SELECT '+','.join(parts)+',y FROM fc f JOIN baselines USING(day,site) JOIN truth USING(day,site) WHERE cams IS NOT NULL AND season IS NOT NULL'+(' AND f.city=?' if city else ''),args).fetchall()
        matched={k:dict(mae=float(np.mean([abs(v[k]-v['y']) for v in z])),rmse=float(np.sqrt(np.mean([(v[k]-v['y'])**2 for v in z])))) for k in parts} if z else {}
        for a in matched.values():a['skill_vs_p']=1-a['mae']/matched['p']['mae'] if matched['p']['mae'] else None
        return dict(common_n=len(z),common=matched,issued=n,pending=n-row['scored'],**dict(row))
    from evening_live import setup,settle_events,summary
    setup(con)
    settle_events(con,t,observations,issues)
    report=dict(evening=summary(con),asof=now().isoformat(),coverage=cfg['coverage'],ranking=cfg['ranking'],cities={c:dict(sites=len(v['sites']),**stats(c)) for c,v in cfg['cities'].items()},pooled=stats(),issues=issues,hashes={n:m['sha256'] for n,m in freeze['models'].items()})
    from station_receipts import audit
    report['evidence_audit']=audit(P,models,freeze)
    p=base/'public/full/prospective.json';tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(report,allow_nan=False));os.replace(tmp,p)
    from station_export import export
    export(P/'ledger.sqlite',cfg,base/'public/station-data',report['asof'])
    from station_release import reconcile,package
    verified=reconcile(base/'public',report)
    from score_early import settle
    settle(P,base/'public')
    package(base/'public',base/'station-exhibit-first-settled.zip',verified)
    print(report);con.close()
    if issues:raise SystemExit(1)
if __name__=='__main__':
    try:run()
    finally:
        # Independent append-only trial. Never alter the frozen temperature ledger.
        if START<=now().date()<=END+timedelta(days=3) and now().hour>=22:
            import subprocess
            try:subprocess.run([sys.executable,str(base/'oct31_live.py'),'evening'],check=True)
            finally:subprocess.run([sys.executable,str(base/'weather_trial.py'),'evening'],check=True)
