"""One-shot, resumable local mirror of the published Pakistan forecast-grid inventory."""
import csv,datetime as dt,gzip,hashlib,json,math,re,subprocess,sys,threading,time
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote,urlencode
from export_geo import ROOT,pack
PUB=ROOT/'public/full'; CACHE=ROOT/'source-full'
for folder in (PUB,PUB/'grids',PUB/'estimates',PUB/'observations',CACHE):folder.mkdir(parents=True,exist_ok=True)
API='https://hawanama.org/api/v1/'
PK=dt.timezone(dt.timedelta(hours=5))
lock=threading.Lock(); last=0
def write(p,data):
    tmp=p.with_suffix(p.suffix+'.new'); tmp.write_text(json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':')),encoding='utf8');tmp.replace(p)
def read(p):return json.loads(p.read_bytes())
def get(url):
    global last
    for attempt in range(4):
        with lock:
            time.sleep(max(0,.66-(time.monotonic()-last)));last=time.monotonic()
        r=subprocess.run(['curl.exe','-sSL','--compressed','--connect-timeout','10','--max-time','85','-w','\n%{http_code}',url],capture_output=True)
        body,_,code=r.stdout.rpartition(b'\n')
        if code==b'200' and not r.returncode:return json.loads(body)
        if code in (b'404',b'401',b'403',b'422'):raise ValueError(code.decode()+' '+url[:180])
        time.sleep(12*(attempt+1) if code==b'429' else 2*(attempt+1))
    raise RuntimeError(str(code)+' '+url[:180])
def snapshot(url,name):
    p=CACHE/(name+'.json.gz')
    if p.exists():return json.loads(gzip.decompress(p.read_bytes()))
    data=get(url);tmp=p.with_suffix('.tmp');tmp.write_bytes(gzip.compress(json.dumps(data,separators=(',',':')).encode()));tmp.replace(p);return data
def setup():
    runs=get(API+'open/forecast/grid/runs')['inits'];leads=[int(x['lead_h']) for x in get(API+'forecast-grid/latest')['leads']]
    assert runs and leads and len(runs)==len(set(runs)) and all(re.fullmatch(r'\d{8}T\d{2}',r) for r in runs)
    write(CACHE/'inventory.json',dict(runs=sorted(runs),leads=sorted(set(leads)),checked=dt.datetime.now(dt.timezone.utc).isoformat()))
def frames():
    inv=read(CACHE/'inventory.json')
    for run in inv['runs']:
        t=dt.datetime.strptime(run,'%Y%m%dT%H').replace(tzinfo=dt.timezone.utc)
        for h in inv['leads']:
            end=(t+dt.timedelta(hours=h)).astimezone(PK)
            yield dict(run=run,h=h,init=t.astimezone(PK).isoformat(),valid=end.isoformat(),day=str(end.date()),key=f'{run}-{h}')
def mirror():
    fs=list(frames()); estimates={};errors={}
    for day in sorted({f['day'] for f in fs}):
        p=PUB/'estimates'/f'{day}.json'
        try:
            if not p.exists():
                a=get(API+'open/estimation/'+day);assert a['date']==day
                write(p,dict(**pack(a,False),model=a['model'],provisional=a.get('provisional')))
            estimates[day]=True
        except Exception as e:errors[day]=str(e)
    available={}
    def index():
        ordered=sorted(available.values(),key=lambda f:(f['valid'],f['init']))
        write(PUB/'catalog.json',dict(frames=ordered,estimates=estimates,expected=len(fs),runs=len(set(f['run'] for f in fs)),errors=errors,checked=read(CACHE/'inventory.json')['checked']))
    def worker(f):
        key=f['key'];p=PUB/'grids'/f'{key}.json'
        try:
            if not p.exists():
                old=ROOT/'source-playback'/f'{key}.json'
                if key=='20261120T00-24':old=ROOT/'source-20261121/forecast.json'
                a=read(old) if old.exists() else get(API+f"open/forecast/grid/{f['run']}/{f['h']}")
                parse=dt.datetime.fromisoformat
                assert parse(a['valid_time'])==parse(f['valid']) and parse(a['init_time'])==parse(f['init']) and int(a['lead_h'])==f['h']
                write(p,dict(**pack(a,True),valid=f['valid'],issued=parse(a['generated_at']).astimezone(PK).isoformat(),status=a['status']))
            else:assert read(p)['valid']==f['valid']
            return f,None
        except Exception as e:return f,str(e) or type(e).__name__
    # Prime a previously verified day, then cover the archive in order.
    fs.sort(key=lambda f:(f['run']!='20261120T00',f['run'],f['h']))
    with ThreadPoolExecutor(max_workers=6) as pool:
        for i,(f,err) in enumerate(pool.map(worker,fs),1):
            if err:errors[f['key']]=err
            else:available[f['key']]=f
            if i in (6,24) or i%48==0 or i==len(fs):
                index();print('grids',len(available),'/',len(fs),'attempted',i,flush=True)
    index()
if __name__=='__main__':
    if 'setup' in sys.argv or not (CACHE/'inventory.json').exists():setup()
    mirror()
