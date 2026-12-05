"""Python 3 standard library only. Run with --scores for reproducible Markdown."""
from pathlib import Path
from statistics import mean
from math import sqrt
import json,sys,hashlib
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from functools import partial
here=Path(__file__).resolve().parent
def scores():
    data=json.loads((here/'episode.json').read_bytes());out=['| Lead | Matched days | MAE | RMSE |','|---|---:|---:|---:|']
    for h in ['24','72']:
        errors=[]
        for key,row in sorted(data['days'].items()):
            assert len(row['hours'])==24 and not row['imputed']
            actual=mean(row['hours']);assert abs(actual-row['actual'])<.0001
            errors.append(row['forecasts'][h]['mean']-actual)
        out.append(f'| +{h}h | {len(errors)} | {mean(map(abs,errors)):.2f} | {sqrt(mean(e*e for e in errors)):.2f} |')
    return '\n'.join(out)
if __name__=='__main__':
    manifest=json.loads((here/'manifest.json').read_bytes());assert hashlib.sha256((here/'episode.json').read_bytes()).hexdigest()==manifest['sha256']
    if '--scores' in sys.argv:print(scores())
    else:
        s=ThreadingHTTPServer(('127.0.0.1',8797),partial(SimpleHTTPRequestHandler,directory=str(here)))
        print('Open http://127.0.0.1:8797/ · Ctrl+C to stop',flush=True);s.serve_forever()
