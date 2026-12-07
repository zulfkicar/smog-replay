"""Copy the experimental live smog-day chance from the research repo into the site.

Source: Research/pm25-conformal/live/chance-latest.json (written by live/live_inference.py).
Run after each daily live run:  python sync_live_chance.py
"""
import json
import shutil
from pathlib import Path

base = Path(__file__).resolve().parent
src = base.parents[2] / 'Research/pm25-conformal/live/chance-latest.json'
dest = base / 'public/full/chance-latest.json'

data = json.loads(src.read_text(encoding='utf-8'))
assert data.get('status') == 'experimental' and isinstance(data.get('entries'), list), 'unexpected format'
for e in data['entries']:
    assert 0 <= e['probability'] <= 1 and e['horizon_hours'] in (24, 72), e
shutil.copyfile(src, dest)
print(f"Copied {len(data['entries'])} entries issued {data['issued_pkt']} -> {dest}")
