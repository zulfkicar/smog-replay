"""Private, independent lineage checks. Refuse to certify an absent or changed source."""
from datetime import datetime,timedelta,timezone
from functools import lru_cache
from pathlib import Path
from statistics import mean,median,stdev
from urllib.parse import urlsplit,parse_qs
import json,gzip,hashlib,math,sqlite3
PK=timezone(timedelta(hours=5))
def ts(s):return datetime.fromisoformat(s.replace('Z','+00:00'))
def digest(b):return hashlib.sha256(b).hexdigest()
def close(a,b):
    if not math.isclose(a,b,abs_tol=1e-7,rel_tol=1e-10):raise ValueError('value differs from retained evidence')
def audit(store,models,freeze,full=False):
    proofs=store/'audit-receipts';proofs.mkdir(exist_ok=True)
    @lru_cache(maxsize=48)
    def payload(sha):
        if len(sha)!=64 or any(c not in '0123456789abcdef' for c in sha):raise ValueError('invalid digest')
        data=gzip.decompress((store/'source'/(sha+'.json.gz')).read_bytes())
        if digest(data)!=sha:raise ValueError('source hash mismatch')
        return json.loads(data)
    con=sqlite3.connect((store/'ledger.sqlite').resolve().as_uri()+'?mode=ro',uri=True);con.row_factory=sqlite3.Row
    import pandas as pd
    issued=settled=0
    try:
        for r in con.execute("""SELECT f.*,b.cams,b.season,b.evidence be,t.y,t.hours,t.settled,t.evidence te FROM fc f JOIN baselines b USING(day,site) LEFT JOIN truth t USING(day,site) ORDER BY day,site"""):
            stamp=ts(r['issued']);target=datetime.fromisoformat(r['day']).replace(tzinfo=PK)
            if not target-timedelta(days=1)<=stamp<target:raise ValueError('issue outside previous day')
            key=digest((r['day']+' '+r['site']).encode());path=proofs/(key+'.json')
            fixed={k:r[k] for k in ('day','site','city','issued','p','temp','wind','evidence','season','cams','be')}
            signature=digest(json.dumps(fixed,sort_keys=True).encode());existing=json.loads(path.read_bytes()) if path.exists() else None
            if existing and existing['signature']!=signature:raise ValueError('issued record changed')
            truth_signature=digest(json.dumps([r['y'],r['hours'],r['settled'],r['te']]).encode()) if r['settled'] else None
            if existing and existing['truth'] and existing['truth']!=truth_signature:raise ValueError('settlement changed')
            issued+=1;settled+=int(r['settled'] is not None)
            if not full and existing and existing['truth']==truth_signature:continue
            e=json.loads(r['evidence']);bl=json.loads(r['be'])
            for ref in e['refs']+([bl['cams']] if bl.get('cams') else []):
                if not ts(ref['retrieved'])<=stamp:raise ValueError('input retrieved after issuance')
                payload(ref['sha256'])
            close(e['features']['p'],r['p'])
            for m in ('temp','wind'):
                if freeze['models'][m]['sha256']!=e['model_hashes'][m]:raise ValueError('wrong frozen model')
                pred=models[m].predict(pd.DataFrame([e['features']])[freeze['models'][m]['cols']])[0]
                close(max(0,r['p']+.6*pred),r[m])
            if r['cams'] is not None:close(mean(payload(bl['cams']['sha256'])['hourly']['pm2_5']),r['cams'])
            def hours(ref,day):
                raw=payload(ref['sha256']);q=parse_qs(urlsplit(ref['url']).query);lo,hi=ts(q['start'][0]),ts(q['end'][0])
                if raw['meta']['truncated'] or raw['meta']['units']['pm25']!='µg/m³':raise ValueError('invalid observations')
                vals={}
                for x in raw['rows']:
                    if x['station_id']!=r['site'] or x['qc_state'] not in ('ok','OK','raw'):continue
                    v=x['pm25'];t=ts(x['timestamp_utc']).astimezone(PK)
                    if not isinstance(v,(float,int)) or not math.isfinite(v) or v<0 or t.minute or t.second or t.microsecond or not lo<t<=hi or (t-timedelta(seconds=1)).date()!=day:continue
                    if t in vals and vals[t]!=v:raise ValueError('conflicting observation')
                    vals[t]=v
                if len(vals)>24:raise ValueError('too many observed hours')
                return len(vals),mean(vals.values()) if len(vals)>=18 else None
            lags=[hours(e['refs'][1],(target-timedelta(days=i)).date())[1] for i in range(1,8)]
            good=[v for v in lags if v is not None]
            if len(good)<3 or None in lags[:2]:raise ValueError('invalid lag support')
            p=lags[0];close(p,r['p'])
            independent=dict(p=p,gap=p-lags[1],trend=p-median(good),week=mean(good),sd=stdev(good),season=math.cos(2*math.pi*target.timetuple().tm_yday/365.25))
            raw=payload(e['refs'][0]['sha256']);h=raw['hourly'];wx=h['temperature_2m_previous_day2'];wind=h['wind_speed_10m_previous_day2']
            expected=[(target-timedelta(days=1)+timedelta(hours=i)).strftime('%Y-%m-%dT%H:00') for i in range(48)]
            if h['time']!=expected or len(wx)!=48 or len(wind)!=48:raise ValueError('weather axis mismatch')
            independent.update(mean=mean(wx[24:]),min=min(wx[24:]),max=max(wx[24:]),delta=mean(wx[24:])-mean(wx[:24]),wind_mean=mean(wind[24:]),wind_max=max(wind[24:]))
            for key,v in independent.items():close(v,e['features'][key])
            seasonal_ref=Path(__file__).resolve().parent/'public/full/seasonal-v1.json';sr=seasonal_ref.read_bytes()
            if digest(sr)!=bl['season_sha256']:raise ValueError('seasonal reference mismatch')
            close(json.loads(sr)['cities'][r['city']]['months'][str(target.month)]['value'],r['season'])
            if truth_signature:
                ref=json.loads(r['te'])
                if not target+timedelta(days=1)<=ts(ref['retrieved'])<=ts(r['settled']):raise ValueError('invalid settlement chronology')
                n,y=hours(ref,target.date());assert y is not None and n==r['hours'];close(y,r['y'])
            proof=dict(signature=signature,truth=truth_signature,captured_before_settlement=existing['captured_before_settlement'] if existing else not bool(truth_signature))
            tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(proof));tmp.replace(path)
    finally:con.close()
    return dict(verified_issues=issued,verified_settlements=settled)
if __name__=='__main__':
    import joblib,sklearn
    folder=Path(__file__).resolve().parent/'winter-cache';store=folder/'prospective-2026'
    frozen=json.loads((store/'protocol.json').read_bytes())['frozen'];models={}
    if sklearn.__version__!=frozen['sklearn']:raise ValueError('model environment mismatch')
    for k,info in frozen['models'].items():
        p=folder/'frozen-wind'/(k+'.joblib')
        if digest(p.read_bytes())!=info['sha256']:raise ValueError('model file mismatch')
        models[k]=joblib.load(p)
    print(audit(store,models,frozen,full=True))
