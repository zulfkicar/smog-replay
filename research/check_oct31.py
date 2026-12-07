"""Verify the real replay and isolated prospective receipt ordering."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from datetime import datetime
import sqlite3
import pandas as pd,numpy as np
import oct31_live as live
from oct31_core import spec,predict_delta
from paqi_head_to_head import out

z=pd.read_csv(out/'oct31/paqi-daily-pairs.csv.gz',parse_dates=['day'])
assert spec()['last_training_target']<=spec()['cutoff']<'2026-11-01'
assert not z.duplicated(['day','site']).any()
assert np.allclose(z.station_model,np.maximum(0,z.carry+predict_delta(z)))
for k,g in z.groupby('site'):
    errors={}
    for r in g.sort_values('day').itertuples():
        past=[v for d,v in errors.items() if 2<=(r.day-d).days<=8]
        assert abs(r.adaptive-max(0,r.station_model+sum(past)/(3+len(past))))<1e-8
        errors[r.day]=r.y-r.station_model
with TemporaryDirectory() as td, patch.object(live,'DIR',Path(td)):
    c=live.init();day='2026-12-06'
    for k,hour in [('on_time','12'),('late','17')]:
        live.insert(c,'ours',(day,k,f'2026-12-05T{hour}:00:00+05:00','test',30,35,40,'{}'))
    r=dict(init_date='2026-12-05',data_quality={'provenance':{'issue_time_utc':'2026-12-05T10:00:00Z'}},
       forecasts=[dict(station_id=k,lead_days=1,target_date=day,member_station_ids=[k],pm25_forecast=45) for k in ['late','on_time']])
    with patch.object(live.p,'now',return_value=datetime(2026,12,5,23,15,tzinfo=live.p.PK)),patch.object(live.p,'save',return_value=(r,{'sha256':'test'})):
        live.evening(c);live.evening(c)
    assert live.report(c)['matched_before_target']==1 and live.report(c)['scored']==0
    live.insert(c,'truth',(day,'on_time','later','test',50,22))
    assert live.report(c)['adaptive_mae']==15 and live.report(c)['paqi_mae']==5
    try:c.execute('update ours set pred=0')
    except sqlite3.IntegrityError:c.rollback()
    else:raise AssertionError('mutable')
    c.close()
print('PASS freeze, all chronological residuals, immutable issue, no late pair, settlement and MAE')
