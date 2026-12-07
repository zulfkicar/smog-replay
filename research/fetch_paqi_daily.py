"""Bounded, resumable download of official daily runs overlapping the local hourly archive."""
from pathlib import Path
from datetime import date,timedelta
import gzip,json,subprocess
from concurrent.futures import ThreadPoolExecutor
root=Path(__file__).resolve().parent/'winter-cache/paqi-daily'
def get(day):
    p=root/f'{day}.json.gz'
    if p.exists():return
    url=f'https://hawanama.org/api/v1/open/forecast/daily/{day}'
    r=subprocess.run(['curl.exe','-fsSL','--compressed','--max-time','75',url],capture_output=True)
    if r.returncode:print(day,'unavailable',r.returncode,flush=True);return
    if json.loads(r.stdout)['init_date']!=str(day):raise ValueError(day)
    with p.open('xb') as f:f.write(gzip.compress(r.stdout,mtime=0))
    print(day,'saved',flush=True)
if __name__=='__main__':
    root.mkdir(exist_ok=True)
    with ThreadPoolExecutor(3) as pool:list(pool.map(get,[date(2026,11,14)+timedelta(days=i) for i in range(20)]))
