"""Isolated real capture/settlement path; never exercises the live store."""
from datetime import datetime,timedelta
from pathlib import Path
from unittest.mock import patch
import tempfile,sqlite3
import evening_live as e
p=e.p
cfg=p.enroll();city,c=next(iter(cfg['cities'].items()));k=c['sites'][0]['id']
cfg={**cfg,'cities':{city:{**c,'sites':[c['sites'][0]]}}}
clock=[datetime(2026,12,5,23,10,tzinfo=p.PK)];target=clock[0].date()+timedelta(days=1)
ref={'retrieved':clock[0].isoformat(),'sha256':'fixture'}
obs={(k,target-timedelta(days=i)):(50.,23) for i in range(1,8)}
slots={(k,clock[0].date()):{clock[0].replace(hour=h,minute=0):80. for h in range(19,24)}}
wx=dict(mean=15.,min=10.,max=20.,delta=0.,wind_mean=1.,wind_max=2.)
with tempfile.TemporaryDirectory() as folder,patch.object(p,'P',Path(folder)),patch.object(p,'enroll',return_value=cfg),patch.object(p,'now',side_effect=lambda:clock[0]),patch.object(p,'met',return_value=(wx,ref)),patch.object(p,'observations',return_value=(obs,ref,slots)):
    e.capture();e.capture()
    con=p.db(Path(folder)/'ledger.sqlite');row=con.execute('select * from evening_fc').fetchone()
    assert e.summary(con)['issued']==1 and e.summary(con)['scored']==0
    ref['retrieved']=clock[0].replace(minute=16).isoformat()
    with patch.object(p,'now',return_value=clock[0].replace(minute=16)):
        try:e.capture()
        except SystemExit:pass
        else:raise AssertionError('late issuance')
    try:con.execute('update evening_fc set evening=0')
    except sqlite3.IntegrityError:con.rollback()
    else:raise AssertionError('mutable')
    def outcome(*args):return {(k,target):(85.,24),(k,target-timedelta(days=1)):(55.,24)},ref
    issues=[];e.settle_events(con,clock[0],outcome,issues);assert e.summary(con)['pending']==1
    e.settle_events(con,clock[0]+timedelta(days=2),outcome,issues);e.settle_events(con,clock[0]+timedelta(days=2),outcome,issues)
    s=e.summary(con);assert not issues and s['scored']==1 and s['models']['p']['rise']==dict(hits=0,misses=1,false_alarms=0)
    # False rise and missed fall on the same pair are distinct counts.
    with con:
        con.execute("insert into evening_fc values('2026-12-08','fixture','X','fixture',70,70,100,'{}')")
        con.execute("insert into evening_truth values('2026-12-08','fixture',75,50,'{}')")
    m=e.summary(con)['models']['evening'];assert m['fall']['misses']==1 and m['rise']['false_alarms']==1
    con.close()
print('PASS evening freeze, paired issuance, cutoff, immutability, settlement and directional counts')
