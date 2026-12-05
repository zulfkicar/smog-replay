"""Refresh only the delimited, paired winter results in README.md. No training or network."""
import json
from pathlib import Path
here=Path(__file__).resolve().parent
def read(name):return json.loads((here/'public/full'/name).read_bytes())
def records():
    yield 'Karachi',read('karachi-dispersion.json')['pooled']
    yield 'Rawalpindi',read('coverage-wind.json')['pooled']
    for c in ['Multan','Faisalabad']:
        v=read(c.lower()+'-wind.json')['periods'][0]
        yield c,dict(n=v['n'],**v['mae'])
if __name__=='__main__':
    text=(here/'README.md').read_text(encoding='utf8');a,b='<!-- scores:start -->','<!-- scores:end -->'
    top,rest=text.split(a);_,bottom=rest.split(b)
    rows=['| City | Matched station-days | Yesterday | Temperature | Temperature + wind | Temperature gain vs yesterday |','|---|---:|---:|---:|---:|---:|']
    for c,r in records():
        rows.append(f"| {c} | {r['n']} | {r['p']:.2f} | {r['temp']:.2f} | {r['wind']:.2f} | {100*(1-r['temp']/r['p']):+.1f}% |")
    (here/'README.md').write_text(top+a+'\n'+'\n'.join(rows)+'\n'+b+bottom,encoding='utf8')
