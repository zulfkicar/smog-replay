"""One-time materialization of previously selected estimators, verified before writing."""
import hashlib,io,json,gzip
from urllib.parse import urlsplit,parse_qs
import joblib,sklearn,numpy as np,pandas as pd
from threadpoolctl import threadpool_limits
from carry_challenger import DEST,training,fit,pred,replay,COLS
from carry_weather import archives,CACHE,V,make_pipeline,StandardScaler,Ridge
MODEL=DEST/'frozen-v1.joblib'
def freeze():
    if MODEL.exists():raise FileExistsError(MODEL)
    t=training().reset_index(drop=True);station=fit(t,'tree');rows=[]
    for yr in sorted(t.winter.unique())[2:]:
        g=t[t.winter==yr].copy();g['station']=pred(fit(t[t.winter<yr],'tree'),g,1)
        rows.append(g)
    a=pd.concat(rows).assign(town=lambda g:g.city.str.lower()).merge(archives(),on=['day','town']).dropna(subset=V)
    weather=make_pipeline(StandardScaler(),Ridge(alpha=30)).fit(a[V],(a.y-a.station)/(20+a.carry))
    coords={}
    for path in CACHE.glob('*.json.gz'):
        r=json.loads(gzip.decompress(path.read_bytes()));q=parse_qs(urlsplit(r['url']).query)
        coords.update(zip(r['cities'],zip(map(float,q['latitude'][0].split(',')),map(float,q['longitude'][0].split(',')))))
    buf=io.BytesIO();joblib.dump(dict(station=station,weather=weather,coords=coords,sklearn=sklearn.__version__),buf,compress=3)
    buf.seek(0);frozen=joblib.load(buf)
    z=replay();record=pd.read_csv(DEST/'weather-pairs.csv.gz',parse_dates=['day'])
    z=z.merge(record[['day','site',*V,'weather']],on=['day','site'],validate='one_to_one')
    y=np.maximum(0,pred(frozen['station'],z,1)+(20+z.carry)*frozen['weather'].predict(z[V]))
    assert len(z)==5790 and np.allclose(y,z.weather,rtol=0,atol=1e-8)
    with MODEL.open('xb') as fp:fp.write(buf.getvalue())
    print('Verified',len(z),'rows; max delta',abs(y-z.weather).max(),'SHA256',hashlib.sha256(buf.getvalue()).hexdigest())
if __name__=='__main__':
    with threadpool_limits(2):freeze()
