"""Build one traceable historical probability replay; no fitting or live issuance."""
import hashlib,json
from pathlib import Path
import pandas as pd
import numpy as np

base=Path(__file__).resolve().parent
root=base.parents[2]/'Research/pm25-conformal'
def pkt(t):return t.tz_convert('Asia/Karachi').strftime('%d %b %Y, %H:%M')
def build():
    artifact=root/'artifacts/p75_operational_predictions.parquet'
    predictions=pd.read_parquet(artifact)
    g=predictions.query("sample=='multicity_replay' and city=='lahore' and horizon==24 and feedback_lag_hours==0").sort_values('time')
    g=g.loc[~g.target_window_imputed].copy()
    assert not g.time.duplicated().any() and g.p_two_stage.between(0,1).all()
    # Latest eligible warning by timestamp, independent of whether it verified.
    r=g[(g.p_two_stage>=.5)&~g.predictor_window_imputed].iloc[-1]
    t=r.time; H=pd.Timedelta(hours=1)
    path=root/'data/raw/openaq_pm25_lahore.csv'
    raw=pd.read_csv(path);raw.index=pd.to_datetime(raw.time_utc,utc=True)
    assert raw.index.is_unique
    def window(start):
        v=raw.pm25.reindex(pd.date_range(start,periods=24,freq='h'))
        assert v.notna().all() and (v>=0).all()
        return v
    past=window(t-24*H);actual=window(t+H)
    f=pd.read_parquet(root/'data/processed/features_lahore.parquet').loc[t]
    assert np.allclose([past.iloc[-1],past.mean(),actual.mean()],[f.pm_lag1,f.pm_rmean24,f.y24avg_h24])
    assert bool(actual.mean()>75)==bool(r.y_exceed)
    met=pd.read_csv(root/'data/raw/nasapower_lahore.csv')
    met.index=pd.to_datetime(met.time_utc,utc=True)
    assert np.allclose(met.loc[t-72*H,['T2M','WS10M']].astype(float),[f.met_T2M,f.met_WS10M])
    lo=min(9,int(r.p_two_stage*10))/10;hi=round(lo+.1,1)
    peers=g[(g.time+25*H<=t)&(g.p_two_stage>=lo)&((g.p_two_stage<hi)|((hi==1)&(g.p_two_stage==1)))]
    assert len(peers)>0 and not peers.time.eq(t).any()
    data=dict(city='Lahore',issued=pkt(t),fold=pkt(r.origin),probability=r.p_two_stage,
        past_start=pkt(t-24*H),past_end=pkt(t),last_label=pkt(t-H),last=past.iloc[-1],past_mean=past.mean(),
        met_time=pkt(t-72*H),solar_time=pkt(t-168*H),temperature=f.met_T2M,wind=f.met_WS10M,
        start=pkt(t+H),end=pkt(t+25*H),actual=actual.mean(),n=len(actual),threshold=75,
        band=[round(100*lo),round(100*hi)],total=len(peers),hits=int(peers.y_exceed.sum()),mean_probability=peers.p_two_stage.mean(),
        source=dict(file=artifact.name,sha256=hashlib.sha256(artifact.read_bytes()).hexdigest(),column='p_two_stage',utc=t.isoformat()))
    return data
if __name__=='__main__':
    data=build()
    (base/'public/full/alert-replay.json').write_text(json.dumps(data,indent=2,allow_nan=False))
    print(data)
