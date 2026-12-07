from pathlib import Path
from functools import lru_cache
import hashlib,json,numpy as np
SHA='6451e383129ae7d46d20b32db61aa25de27ef59ca2acfeca457ce9240c3ab0d5'
@lru_cache(None)
def spec():
    b=(Path(__file__).resolve().parent/'docs/research/oct31-freeze.json').read_bytes()
    if hashlib.sha256(b).hexdigest()!=SHA:raise ValueError('freeze hash mismatch')
    return json.loads(b)
def predict_delta(x):
    s=spec()
    return x[s['features']].to_numpy()@np.array(s['coef'])+s['intercept']
