"""Generate the offline UI data from frozen outputs. No training or remote requests."""
from pathlib import Path
import hashlib
import json
import pandas as pd
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2] / "Research/pm25-conformal"
PUBLIC = HERE / "public"
def export():
    policy = pd.read_parquet(ROOT / "artifacts/policy_alert_predictions.parquet")
    policy = policy.loc[policy.threshold.eq(75)].copy()
    assert not policy.duplicated(["city","time","horizon"]).any()
    manifest = pd.read_csv(ROOT / "data/source_manifest.csv")
    cities = {}
    for city, group in policy.groupby("city"):
        m = manifest.loc[(manifest.city == city) & (manifest.source == "OpenAQ v3")].iloc[0]
        rawpath = ROOT / m.raw_file
        assert hashlib.sha256(rawpath.read_bytes()).hexdigest() == m.sha256.lower()
        frame = pd.read_csv(rawpath)
        raw = frame.set_index(pd.to_datetime(frame.time_utc, utc=True)).pm25
        assert raw.index.is_unique
        days = {}
        for row in group.itertuples():
            assert row.horizon in (24,72)
            end = pd.Timestamp(row.time) + pd.Timedelta(hours=row.horizon)
            key = end.strftime("%Y-%m-%d")
            assert end.hour == 3 and end.minute == 0
            if key not in days:
                values = raw.reindex(pd.date_range(end=end, periods=24, freq="h"))
                hours = [None if pd.isna(v) else float(v) for v in values]
                days[key] = dict(hours=hours, actual=round(row.y24_mean,4), imputed=bool(row.y_imputed), forecasts={})
            day = days[key]
            assert abs(day["actual"] - row.y24_mean) < 0.0001
            assert bool(row.y_imputed) == day["imputed"]
            if not day["imputed"]:
                assert None not in day["hours"] and np.isclose(np.mean(day["hours"]),row.y24_mean)
            assert bool(row.y_exceed) == (row.y24_mean > 75)
            day["forecasts"][str(row.horizon)] = dict(mean=round(row.yhat24_mean,4), p=round(row.p_ecdf,6),
                baseline=round(row.p_climatology,6), issue=str(pd.Timestamp(row.time).date()))
        cities[city] = dict(lat=m.latitude, lon=m.longitude, sensor=int(m.sensor_id), station=int(m.location_id), days=days)
    # First complete, paired Lahore exceedance also represented in the other cities where possible.
    lahore=cities['lahore']['days']
    candidates=[d for d in sorted(lahore) if len(lahore[d]['forecasts'])==2 and not lahore[d]['imputed'] and lahore[d]['actual']>75]
    default=max(candidates,key=lambda d: sum(len(c['days'].get(d,{}).get('forecasts',{}))==2 for c in cities.values()))
    ex=lahore[default]
    # Independently trace both results to their underlying LightGBM test row.
    for h,item in ex['forecasts'].items():
        base=pd.read_parquet(ROOT/f'artifacts/alert_preds/lahore_h{h}.parquet')
        issue=pd.Timestamp(item['issue']+'T03:00Z')
        t=base[(base.part=='test') & (pd.to_datetime(base.time,utc=True)==issue)].sort_values('origin').iloc[0]
        assert np.isclose(t.yhat,item['mean'],atol=.0001) and np.isclose(t.y,np.mean(ex['hours']))
    audit={'city':'lahore','windowEndPKT':default+' 08:00','verifiedRawHours':len(ex['hours']),
           'rawMean':float(np.mean(ex['hours'])),'forecasts':ex['forecasts'],
           'counts':{c:{h:sum(h in d['forecasts'] for d in v['days'].values()) for h in ['24','72']} for c,v in cities.items()}}
    PUBLIC.mkdir(exist_ok=True)
    (PUBLIC/'replay.json').write_text(json.dumps(dict(episode=default,cities=cities),allow_nan=False,separators=(',',':')),encoding='utf8')
    print(json.dumps(audit,indent=2))
if __name__=='__main__': export()
