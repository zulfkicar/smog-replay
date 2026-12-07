"""Validate preserved PAQI/OpenAQ sources and build a deterministic offline map."""
import csv, gzip, hashlib, json, math
from datetime import datetime, timedelta
from pathlib import Path

ROOT=Path(__file__).resolve().parent
RAW=ROOT/'source-20261121'
F='https://hawanama.org/api/v1/open/forecast/grid/20261120T00/24'
E='https://hawanama.org/api/v1/open/estimation/2026-11-21'

def pack(a,flat):
    h,w=a['grid']['shape']; v=a['pm25'] if flat else sum(a['pm25'],[])
    x=a['lons'][:w] if flat else a['lons']; y=a['lats'][::w] if flat else a['lats']
    assert len(x)==w and len(y)==h and len(v)==h*w
    assert all(abs(q-p-0.1)<1e-5 for seq in (x,y) for p,q in zip(seq,seq[1:]))
    if flat:
        assert all((a['lons'][i],a['lats'][i])==(x[i%w],y[i//w]) for i in range(len(v)))
    u=[n for n in v if n is not None]
    assert len(u)==a['stats']['n_valid'] and all(math.isfinite(n) and n>=0 for n in u)
    return dict(w=w,h=h,west=x[0],south=y[0],step=.1,values=v,count=len(u))

def main():
    f,e=[json.loads((RAW/(k+'.json')).read_bytes()) for k in ['forecast','estimate']]
    init,issued,valid=[datetime.fromisoformat(f[k]) for k in ['init_time','generated_at','valid_time']]
    assert init <= issued < valid and valid-init==timedelta(hours=f['lead_h'])
    assert valid==datetime.fromisoformat('2026-11-21T05:00:00+05:00') and e['date']==f['date']==str(valid.date())
    assert f['model']=='forecast_grid_beta' and e['model']=='support_aware' and not e['provisional']
    stations=[]
    for p in sorted(RAW.glob('*.csv.gz')):
        with gzip.open(p,'rt',encoding='utf-8-sig') as s: rows=list(csv.DictReader(s))
        rs=[r for r in rows if r['parameter']=='pm25' and datetime.fromisoformat(r['datetime'])==valid]
        assert len(rs)==1
        r=rs[0]; assert r['location_id']==p.name.split('.')[0] and r['units'] in ('µg/m³','μg/m³','ug/m3')
        stations.append(dict(id=r['location_id'],sensor=r['sensors_id'],name=r['location'].rsplit('-',1)[0],
            lat=float(r['lat']),lon=float(r['lon']),value=float(r['value']),time=r['datetime'],
            url=f"https://openaq-data-archive.s3.amazonaws.com/records/csv.gz/locationid={r['location_id']}/year=2026/month=11/location-{r['location_id']}-20261121.csv.gz"))
    assert len(stations)==7 and len(set(s['sensor'] for s in stations))==7
    doc=dict(forecast=pack(f,True),estimate=pack(e,False),stations=stations,init=f['init_time'],
        issued=f['generated_at'],valid=f['valid_time'],day=e['date'],model=f['model_tag'],status=f['status'],
        forecastUrl=F,estimateUrl=E,sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(RAW.iterdir()) if p.is_file()})
    (ROOT/'public/geo-episode.json').write_text(json.dumps(doc,separators=(',',':'),allow_nan=False),encoding='utf8')
    print(doc['valid'],doc['forecast']['count'],doc['estimate']['count'],len(stations))
if __name__=='__main__': main()
