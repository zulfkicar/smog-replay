"""Exercise the actual run path in a temporary directory. Never insert test data into the live ledger."""
import tempfile,contextlib,io
from unittest.mock import patch
import prospective as p
from pathlib import Path
from datetime import datetime,timedelta,timezone
cfg=p.enroll();c=next(iter(cfg['cities']));site=cfg['cities'][c]['sites'][0];k=site['id']
cfg={**cfg,'cities':{c:{**cfg['cities'][c],'sites':[site]}}}
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp);(root/'public/full').mkdir(parents=True)
    clock=[datetime(2026,12,5,23,15,tzinfo=p.PK)]
    def fixture(url):
        from urllib.parse import urlsplit,parse_qs
        q=parse_qs(urlsplit(url).query)
        if 'station_ids' in q:
            start=datetime.fromisoformat(q['start'][0]);end=datetime.fromisoformat(q['end'][0]);t=start.replace(minute=0,second=0,microsecond=0)+timedelta(hours=1);rows=[]
            while t<=end:
                rows.append(dict(station_id=k,pm25=42.,qc_state='raw',timestamp_utc=t.astimezone(timezone.utc).isoformat()));t+=timedelta(hours=1)
            return dict(meta={'truncated':False,'units':{'pm25':'µg/m³'}},rows=rows)
        start=datetime.fromisoformat(q['start_date'][0]);end=datetime.fromisoformat(q['end_date'][0]);times=[(start+timedelta(hours=i)).strftime('%Y-%m-%dT%H:00') for i in range(((end-start).days+1)*24)]
        vals={'pm2_5':(39.,'μg/m³'),'temperature_2m_previous_day2':(15.,'°C'),'wind_speed_10m_previous_day2':(3.,'m/s')};keys=q['hourly'][0].split(',')
        return dict(utc_offset_seconds=18000,hourly_units={n:vals[n][1] for n in keys},hourly={'time':times,**{n:[vals[n][0]]*len(times) for n in keys}})
    with patch.object(p,'P',root),patch.object(p,'base',root),patch.object(p,'enroll',return_value=cfg),patch.object(p,'now',side_effect=lambda:clock[0]),patch.object(p,'fetch',side_effect=fixture),contextlib.redirect_stdout(io.StringIO()):
        p.run();p.run();con=p.db(root/'ledger.sqlite');assert con.execute('select count(*) from fc').fetchone()[0]==1 and con.execute('select count(*) from truth').fetchone()[0]==0
        before=tuple(con.execute('select * from fc').fetchone())
        first_proof=next((root/'audit-receipts').glob('*.json'));assert p.json.loads(first_proof.read_bytes())['captured_before_settlement']
        clock[0]=datetime(2026,12,7,3,tzinfo=p.PK);p.run();p.run()
        after=tuple(con.execute('select * from fc').fetchone());assert before==after and con.execute('select count(*) from truth').fetchone()[0]==1
        rep=p.json.loads((root/'public/full/prospective.json').read_bytes());assert rep['pooled']['scored']==1 and rep['pooled']['p']==0 and rep['pooled']['issued']==1
        assert rep['pooled']['common_n']==1 and rep['pooled']['common']['cams']['mae']==3 and rep['pooled']['common']['p']['rmse']==0
        try:con.execute('update fc set temp=0')
        except p.sqlite3.IntegrityError:con.rollback()
        else:raise AssertionError('forecast could be overwritten')
        # New target: failure of CAMS must leave a three-model issue, never invent a matched CAMS row.
        clock[0]=datetime(2026,12,7,23,15,tzinfo=p.PK)
        with patch.object(p,'cams',side_effect=ValueError('missing hourly CAMS')):
            try:p.run()
            except SystemExit as e:assert e.code==1
            else:raise AssertionError('source failure not reported')
        assert con.execute("select cams from baselines where day='2026-12-08'").fetchone()[0] is None
        clock[0]=datetime(2026,12,9,3,tzinfo=p.PK);p.run()
        rep=p.json.loads((root/'public/full/prospective.json').read_bytes());assert rep['pooled']['scored']==2 and rep['pooled']['common_n']==1
        import json,zipfile,subprocess,sys
        from station_export import export
        catalog=root/'public/station-data/catalog.json';before=catalog.read_bytes();parsed=json.loads(before)
        export(root/'ledger.sqlite',cfg,catalog.parent,parsed['asof']);assert before==catalog.read_bytes() and 'evidence' not in before.decode()
        bundle=root/'station-exhibit-first-settled.zip';assert bundle.is_file()
        with zipfile.ZipFile(bundle) as archive:
            assert not any(n.endswith(('.sqlite','.joblib','.gz')) for n in archive.namelist())
            archive.extractall(root/'isolated-demo')
        result=subprocess.check_output([sys.executable,'verify_station_snapshot.py'],cwd=root/'isolated-demo',text=True);assert 'settled: 2; five-way matched: 1' in result
        # Editing an issued payload must fail even if the scores still reconcile.
        from station_receipts import audit
        import gzip
        models={n:p.joblib.load(p.cache/'frozen-wind'/(n+'.joblib')) for n in cfg['frozen']['models']}
        assert audit(root,models,cfg['frozen'],full=True)['verified_settlements']==2
        ref=p.json.loads(con.execute('select evidence from truth limit 1').fetchone()[0])
        blob=root/'source'/(ref['sha256']+'.json.gz');original=blob.read_bytes();blob.write_bytes(gzip.compress(b'{}'))
        try:audit(root,models,cfg['frozen'],full=True)
        except ValueError as err:assert 'hash' in str(err)
        else:raise AssertionError('altered raw data was accepted')
        blob.write_bytes(original);con.close()
print('PASS isolated issue, retry, no backfill, delayed settlement, immutable predictions, paired scores')
