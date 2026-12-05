from coverage_gate import *
import joblib,sklearn
R=cache/'frozen-wind';manifest=json.loads((R/'manifest.json').read_bytes())
lock=json.loads((G/'lock.json').read_bytes());city=lock['city'];assert city
z=pd.read_csv(G/(city+'-features.csv'),parse_dates=['day']).set_index('day');q=quality(z)
assert q['passes'] and q['n']==lock['coverage'][0]['n'] and not z.reset_index().duplicated(['site','day']).any()
for name in ['temp','wind']:
    m=manifest['models'][name];p=R/(name+'.joblib');assert sklearn.__version__==manifest['sklearn'] and m['sha256']==hashlib.sha256(p.read_bytes()).hexdigest()
    z[name]=np.maximum(0,z.p+.6*joblib.load(p).predict(z[m['cols']]))
z.to_csv(G/'paired.csv',index_label='day')
def score(g):return dict(n=len(g),**{k:float((g[k]-g.y).abs().mean()) for k in ['p','temp','wind']})
ci={}
for k in ['p','temp']:
    delta=(z[k]-z.y).abs()-(z.wind-z.y).abs();blocks=delta.groupby((z.index-start).days//7).agg(['sum','size']).to_numpy()
    bs=blocks[np.random.default_rng(918).integers(len(blocks),size=(5000,len(blocks)))]
    ci[k]=np.percentile(bs[:,:,0].sum(1)/bs[:,:,1].sum(1),[2.5,97.5]).tolist()
out={**lock,'pooled':score(z),'ci':ci,'stations':[dict(name=meta[k]['name'],**score(g)) for k,g in z.groupby('site')],'freeze':manifest}
(root/'coverage-wind.json').write_text(json.dumps(out,allow_nan=False))
print(city,out['pooled'],ci,out['stations'])
