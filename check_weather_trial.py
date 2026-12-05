"""Read-only check of real sealed predictions plus isolated paired-event tests."""
import gzip,json,hashlib,sqlite3,tempfile
from pathlib import Path
from weather_trial import p,pd,np,load,pred,V,COLS,SHA,report,ledger
m=load();path=p.P/'weather-live-v1/trial.sqlite'
c=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)
for stamp,base,y,carry,data in c.execute('select receipt,base,pred,carry,features from ours'):
    r=json.loads(data);assert r['model']==SHA
    for ref in [r['station_ref'],r['weather_ref']]:
        digest=ref['sha256'];raw=gzip.decompress((p.P/'source'/(digest+'.json.gz')).read_bytes())
        assert hashlib.sha256(raw).hexdigest()==digest and pd.Timestamp(ref['retrieved'])<=pd.Timestamp(stamp)
    x=pd.DataFrame([r['station_features']],columns=COLS,dtype=float).assign(carry=carry)
    assert np.isclose(pred(m['station'],x,1).iloc[0],base,rtol=0,atol=1e-7)
    wx=r['weather'];adj=(20+carry)*m['weather'].predict(pd.DataFrame([wx])[V])[0] if wx else 0
    assert np.isclose(y,max(0,base+adj))
c.close()
with tempfile.TemporaryDirectory() as d:
    c=ledger.init(Path(d))
    for k,forecast,actual in [('rise',125,125),('fall',75,75),('wrong',125,75),('unpaired',999,500)]:
        ledger.insert(c,'ours',('D',k,'fixture','test',100,forecast,100,'{"weather":{}}'))
        ledger.insert(c,'truth',('D',k,'fixture','test',actual,22))
        if k!='unpaired':ledger.insert(c,'paqi',('D',k,'fixture','test',100,'fixture'))
    s=report(c);a=s['models']['station_weather']
    assert s['settled']==3 and a['rise']==dict(hits=1,misses=0,false_alarms=1)
    assert a['fall']==dict(hits=1,misses=1,false_alarms=0) and a['mae']==50/3
    assert s['models']['carry']['fall']['misses']==2
    c.close()
print('PASS sealed predictions, input receipts, same-station-day events, thresholds and false alarms')
