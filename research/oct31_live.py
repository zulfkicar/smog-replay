"""Independent daytime forecast; evening PAQI receipt; first qualifying measured truth. No backfills."""
from pathlib import Path
import json,hashlib,gzip,sys,sqlite3,math
from datetime import timedelta,date
import pandas as pd
import prospective as p
from oct31_core import spec,predict_delta,SHA
from paqi_head_to_head import features
DIR=p.P/'oct31-live'
def init(directory=None):
    directory=directory or DIR
    directory.mkdir(exist_ok=True)
    c=sqlite3.connect(directory/'trial.sqlite')
    for name,cols in [('ours','base real,pred real,carry real,features text'),('paqi','pred real,issue text'),('truth','y real,hours integer')]:
        c.execute(f'create table if not exists {name}(day text,site text,receipt text,source text,{cols},primary key(day,site))')
        for op in ['update','delete']:
            c.execute(f"create trigger if not exists lock_{name}_{op} before {op} on {name} begin select raise(abort,'immutable');end")
    return c
def insert(c,name,values):
    with c:c.execute(f"insert or ignore into {name} values({','.join('?' for v in values)})",values)
def issue(c,cfg):
    t=p.now();d=t.date();target=d+timedelta(days=1)
    if not (p.START<=d<p.END and 8<=t.hour<=12):raise ValueError('outside daytime issue window')
    cutoff=t.replace(minute=0,second=0,microsecond=0)-timedelta(hours=2)
    for city,v in cfg['cities'].items():
        ids=[s['id'] for s in v['sites']]
        _,ref,b=p.observations(ids,cutoff-timedelta(hours=74),cutoff,True)
        for k in ids:
            vals={pd.Timestamp(h).tz_localize(None):val for (s,day),hours in b.items() if s==k for h,val in hours.items()}
            if not vals:continue
            h=pd.Series(vals,dtype=float).sort_index().reindex(pd.date_range(min(vals),cutoff.replace(tzinfo=None),freq='h'))
            x,_=features(h);x=x.iloc[[-1]]
            if x.isna().any().any():continue
            carry=float(x.carry.iloc[0]);raw=max(0,carry+float(predict_delta(x)[0]))
            stamp=p.now()
            if stamp.date()!=d or stamp.hour>12:raise ValueError('late issue')
            errors=c.execute('select t.y-o.base from ours o join truth t using(day,site) where o.site=? and o.day between ? and ? and t.receipt<=?',(k,str(target-timedelta(days=8)),str(target-timedelta(days=2)),stamp.isoformat())).fetchall()
            correction=sum(v for v, in errors)/(3+len(errors))
            insert(c,'ours',(str(target),k,stamp.isoformat(),ref['sha256'],raw,max(0,raw+correction),carry,json.dumps(dict(freeze=SHA,cutoff=cutoff.isoformat(),ref=ref,features=x.iloc[0].to_dict(),correction=correction))))
def evening(c):
    t=p.now();day=t.date();target=day+timedelta(days=1)
    if not (p.START<=day<=p.END+timedelta(days=3) and t.hour>=22):raise ValueError('outside evening verification window')
    # Settle prior days even when today's provider capture fails.
    settle_ready(c,day)
    if target<=p.END and c.execute('select count(*) from ours where day=?',(str(target),)).fetchone()[0]:
        r,ref=p.save('https://hawanama.org/api/v1/open/forecast/daily/'+str(day))
        at=pd.Timestamp(r['data_quality']['provenance']['issue_time_utc'])
        if at.tz is None or r['init_date']!=str(day):raise ValueError('unverified issue')
        for f in r['forecasts']:
            k=f['station_id'];val=f['pm25_forecast'];stamp=p.now()
            if stamp.date()!=day or at>stamp or f['lead_days']!=1 or f['target_date']!=str(target) or f.get('member_station_ids')!=[k] or val is None or not math.isfinite(val):continue
            rec=c.execute('select receipt from ours where day=? and site=?',(str(target),k)).fetchone()
            if rec and pd.Timestamp(rec[0])<=at:insert(c,'paqi',(str(target),k,stamp.isoformat(),ref['sha256'],val,at.isoformat()))
def settle_ready(c,day):
    for d,sites in c.execute('select o.day,group_concat(o.site) from ours o left join truth t using(day,site) where t.day is null and o.day<? group by o.day',(str(day),)).fetchall():
        dt=date.fromisoformat(d);ids=sites.split(',')
        for j in range(0,len(ids),12):
            chunk=ids[j:j+12];obs,ref=p.observations(chunk,p.midnight(dt),p.midnight(dt+timedelta(days=1)))
            for k in chunk:
                if (k,dt) in obs:insert(c,'truth',(d,k,p.now().isoformat(),ref['sha256'],*obs[k,dt]))
def report(c):
    rows=c.execute('select count(*),avg(abs(o.pred-t.y)),avg(abs(q.pred-t.y)),avg(abs(o.carry-t.y)) from ours o join paqi q using(day,site) join truth t using(day,site)').fetchone()
    return dict(freeze=SHA,issued=c.execute('select count(*) from ours').fetchone()[0],matched_before_target=c.execute('select count(*) from paqi').fetchone()[0],scored=rows[0],adaptive_mae=rows[1],paqi_mae=rows[2],carry_mae=rows[3])
if __name__=='__main__':
    spec();c=init()
    try:
        if sys.argv[1]=='issue':issue(c,p.enroll())
        elif sys.argv[1]=='evening':evening(c)
        elif sys.argv[1]!='report':raise ValueError('unknown mode')
    finally:
        data=report(c);print(data);folder=p.base/'public/full';tmp=folder/'oct31-trial.tmp';tmp.write_text(json.dumps(data));tmp.replace(folder/'oct31-trial.json');c.close()
