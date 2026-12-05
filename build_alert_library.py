"""Export the actual held-out two-stage predictions; no refitting or synthetic dates."""
import hashlib,json
import numpy as np,pandas as pd
from build_alert_replay import base,root

def build_library():
    source=root/'artifacts/p75_operational_predictions.parquet'
    df=pd.read_parquet(source).query('feedback_lag_hours==0')
    dest=base/'public/full/alert-library';dest.mkdir(exist_ok=True)
    catalog=dict(source=source.name,sha256=hashlib.sha256(source.read_bytes()).hexdigest(),column='p_two_stage',series=[])
    for (series,h),g in df.groupby(['city','horizon']):
        g=g.sort_values('time');t=pd.DatetimeIndex(g.time)
        assert t.is_unique and set(t.tz_convert('Asia/Karachi').hour)=={8}
        name=series.replace('islamabad_extension','islamabad_reference_extension')
        f=pd.read_parquet(root/f'data/processed/features_{name}.parquet')
        rows=f.loc[t];actual=rows[f'y24avg_h{h}'].to_numpy()
        assert np.isfinite(actual).all() and np.array_equal(actual>75,g.y_exceed.astype(bool))
        assert np.array_equal(rows[f'y24avg_imputed_h{h}'],g.target_window_imputed)
        probs=g.p_two_stage.to_numpy();assert np.all((probs>=0)&(probs<=1))
        # Verified forecast target = 24 hourly interval starts t+h-23 through t+h.
        vals=f.pm25_target
        assert np.allclose(vals.rolling(24).mean().shift(-h).loc[t],actual)
        out=[]
        for i,when in enumerate(t):
            # Fully measured peer targets only; no pooling of city, horizon or feed.
            band=np.minimum(9,np.floor(probs*10));mask=(band==band[i]) & (~g.target_window_imputed.to_numpy()) & (t+pd.Timedelta(hours=h+1)<=when)
            row=rows.iloc[i];prior=probs[mask]
            out.append(dict(date=when.tz_convert('Asia/Karachi').date().isoformat(),p=probs[i],mean=actual[i],
                estimated=bool(g.target_window_imputed.iloc[i]),input_estimated=bool(g.predictor_window_imputed.iloc[i]),
                last=row.pm_lag1,past=row.pm_rmean24,temp=row.met_T2M,wind=row.met_WS10M,
                peers=int(mask.sum()),events=int((actual[mask]>75).sum()),peer_p=float(prior.mean()) if len(prior) else None))
        file=f'{series}-{h}.json'
        (dest/file).write_text(json.dumps(out,separators=(',',':'),allow_nan=False))
        catalog['series'].append(dict(city=series.split('_')[0],series=series,horizon=int(h),file=file,n=len(g)))
    (dest/'index.json').write_text(json.dumps(catalog,indent=2))
    print('Exported',sum(r['n'] for r in catalog['series']),'forecasts;',len(catalog['series']),'feed/horizon combinations')
if __name__=='__main__':build_library()
