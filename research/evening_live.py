"""Prospective, receipt-gated arm. No backfill and no model fitting."""
import json,hashlib,sqlite3
from datetime import datetime,time,timedelta,date
from pathlib import Path
import numpy as np,pandas as pd,joblib,sklearn
import prospective as p

SHA='4a5873f8785b0cfd1e0ff135461d6b0ba81749e52c808a2f46fbebc7f77556a0'
def setup(c):
    c.executescript("""CREATE TABLE IF NOT EXISTS evening_fc(day TEXT, site TEXT, city TEXT, issued TEXT,
        p REAL NOT NULL,temp REAL NOT NULL,evening REAL NOT NULL,evidence TEXT,PRIMARY KEY(day,site));
    CREATE TABLE IF NOT EXISTS evening_truth(day TEXT,site TEXT,prior REAL,y REAL,evidence TEXT,
        PRIMARY KEY(day,site),FOREIGN KEY(day,site) REFERENCES evening_fc(day,site));""")
    for table in ('evening_fc','evening_truth'):
        for op in ('UPDATE','DELETE'):
            c.execute(f"CREATE TRIGGER IF NOT EXISTS immutable_{table}_{op} BEFORE {op} ON {table} BEGIN SELECT RAISE(ABORT,'immutable'); END")

def cutoff(day):return datetime.combine(day,time(23,15),p.PK)
def eligible(t):return p.START<=t.date()<p.END and cutoff(t.date())-timedelta(minutes=10)<=t<=cutoff(t.date())

def insert(c,k,city,target,x,slots,refs,frozen,temp,temp_hash):
    d=target-timedelta(days=1);deadline=cutoff(d)
    tail=[v for t,v in slots.items() if t.date()==d and 19<=t.hour<=23 and t<=deadline]
    if len(tail)<3:return False
    tilt=float(np.mean(tail)-x['p'])
    feats=[x['p'],x['gap'],tilt]
    e=max(0,x['p']+frozen['intercept']+float(np.dot(frozen['coef'],feats)))
    issued=p.now()
    if issued.date()!=d or not eligible(issued) or not all(
            cutoff(d)-timedelta(minutes=10)<=datetime.fromisoformat(r['retrieved'])<=issued for r in refs):return False
    proof=dict(refs=refs,features=feats,temperature_features=x,evening_hours=len(tail),
               evening_hash=SHA,temperature_hash=temp_hash,cutoff=deadline.isoformat())
    with c:
        return bool(c.execute('INSERT OR IGNORE INTO evening_fc VALUES(?,?,?,?,?,?,?,?)',
            (str(target),k,city,issued.isoformat(),x['p'],temp,e,json.dumps(proof))).rowcount)

def capture():
    start=p.now()
    if not eligible(start):raise SystemExit('Outside the real 23:05–23:15 PKT capture window; no issuance.')
    path=Path(__file__).resolve().parent/'docs/research/evening-2315-v1.json'
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=SHA:raise ValueError('evening freeze mismatch')
    frozen=json.loads(raw);cfg=p.enroll();info=cfg['frozen']['models']['temp']
    path=p.cache/'frozen-wind/temp.joblib'
    if hashlib.sha256(path.read_bytes()).hexdigest()!=info['sha256'] or sklearn.__version__!=cfg['frozen']['sklearn']:raise ValueError('temperature freeze mismatch')
    model=joblib.load(path);target=start.date()+timedelta(days=1)
    c=p.db(p.P/'ledger.sqlite');setup(c);issues=[]
    for city,sites in cfg['cities'].items():
        try:
            ids=[s['id'] for s in sites['sites']]
            if not eligible(p.now()):raise ValueError('missed cutoff')
            wx,wr=p.met(sites,target)
            obs,ref,slots=p.observations(ids,p.midnight(target-timedelta(days=7)),p.now(),True)
            for k in ids:
                x=p.model_inputs(obs,k,target,wx)
                if x:
                    temp=max(0,x['p']+.6*model.predict(pd.DataFrame([x])[info['cols']])[0])
                    insert(c,k,city,target,x,slots[k,start.date()],[wr,ref],frozen,temp,info['sha256'])
        except Exception as err:issues.append((city,repr(err)))
    count=c.execute('select count(*) from evening_fc where day=?',(str(target),)).fetchone()[0];c.close()
    print('Evening matched triplets:',count,'of',sum(len(v['sites']) for v in cfg['cities'].values()),'target',target,issues)
    if issues or not count:raise SystemExit(1)

def settle_events(c,now,observations,issues):
    if now.date()>p.END+timedelta(days=3):return
    pending=c.execute('select f.day,f.city,group_concat(f.site) from evening_fc f left join evening_truth t using(day,site) where t.site is null and f.day<? group by f.day,f.city',(str(now.date()),)).fetchall()
    for day,city,ids in pending:
        try:
            d=date.fromisoformat(day);prior=d-timedelta(days=1)
            obs,ref=observations(ids.split(','),p.midnight(prior),p.midnight(d+timedelta(days=1)))
            with c:
                for k in ids.split(','):
                    if (k,d) not in obs or (k,prior) not in obs:continue
                    a,n=obs[k,prior];b,m=obs[k,d]
                    c.execute('insert or ignore into evening_truth values(?,?,?,?,?)',(day,k,a,b,json.dumps(dict(ref=ref,hours=[n,m]))))
        except Exception as err:issues.append(city+' evening settlement: '+repr(err))

def summary(c):
    issued=c.execute('select count(*) from evening_fc').fetchone()[0]
    rows=c.execute('select f.p,f.temp,f.evening,t.prior,t.y from evening_fc f join evening_truth t using(day,site)').fetchall()
    out={}
    for i,name in enumerate(('p','temp','evening')):
        m=dict(mae=sum(abs(r[i]-r[4]) for r in rows)/len(rows) if rows else None)
        for sign,k in [(1,'rise'),(-1,'fall')]:
            flags=[(sign*(r[i]-r[0])>=25,sign*(r[4]-r[3])>=25) for r in rows]
            m[k]=dict(hits=sum(a and b for a,b in flags),misses=sum(b and not a for a,b in flags),false_alarms=sum(a and not b for a,b in flags))
        out[name]=m
    return dict(issued=issued,scored=len(rows),pending=issued-len(rows),models=out,sha256=SHA)

if __name__=='__main__':capture()
