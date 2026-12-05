"""Bounded download of public archive sources (never used by browser)."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from datetime import date,timedelta
from download_playback_constants import run_ids,leads
import subprocess
ROOT=Path(__file__).resolve().parent
raw=ROOT/'source-playback'
raw.mkdir(exist_ok=True)
old=ROOT/'source-20261121'
sites=[p.name.split('.')[0] for p in sorted(old.glob('*.gz'))]
def download(job):
    name,url=job
    path=raw/name
    if path.exists():return
    temp=path.with_suffix(path.suffix+'.partial')
    r=subprocess.run(['curl.exe','-fLsS','--max-time','80','--retry','1',url,'-o',str(temp)])
    if r.returncode:print('unavailable',name,flush=True);return
    temp.replace(path)
jobs=[]
api='https://hawanama.org/api/v1/open/'
for run in run_ids:
    for h in leads:
        if run=='20261120T00' and h==24:continue
        jobs.append((f'{run}-{h}.json',api+f'forecast/grid/{run}/{h}'))
for day in range(19,25):
    dt=date(2026,11,day)
    if day==21:continue
    jobs.append((f'e-{dt}.json',api+f'estimation/{dt}'))
    for site in sites:
        n=f'location-{site}-{dt:%Y%m%d}.csv.gz'
        jobs.append((n,f'https://openaq-data-archive.s3.amazonaws.com/records/csv.gz/locationid={site}/year=2026/month=11/{n}'))
with ThreadPoolExecutor(max_workers=3) as pool:list(pool.map(download,jobs))
