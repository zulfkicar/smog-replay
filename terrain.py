"""Local equirectangular relief underlay derived from public Terrarium elevation tiles."""
from pathlib import Path
from io import BytesIO
import math,subprocess
import numpy as np
from PIL import Image
base=Path(__file__).resolve().parent
cache=base/'source-playback'/'terrain';cache.mkdir(exist_ok=True)
w,e,s,n=58,81,21,39
lon,lat=np.meshgrid(np.linspace(w,e,1100),np.linspace(n,s,900))
size=8192;x=((lon+180)/360*size).astype(int);y=((1-np.arcsinh(np.tan(np.radians(lat)))/np.pi)/2*size).astype(int)
z=np.zeros(lat.shape)
for tx in np.unique(x//256):
    for ty in np.unique(y//256):
        p=cache/f'5-{tx}-{ty}.png'
        if not p.exists():
            raw=subprocess.check_output(['curl.exe','-fsSL','--max-time','25',f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/5/{tx}/{ty}.png'])
            Image.open(BytesIO(raw)).verify();p.write_bytes(raw)
        rgb=np.asarray(Image.open(p)).astype(float);mask=(x//256==tx)&(y//256==ty);c=rgb[y[mask]%256,x[mask]%256]
        z[mask]=c[:,0]*256+c[:,1]+c[:,2]/256-32768
dy,dx=np.gradient(z);ink=np.clip((dy-dx)/8,-26,36)
rgba=np.zeros((*z.shape,4),dtype=np.uint8);rgba[:,:,:3]=[52,68,78];rgba[:,:,3]=np.clip(ink*2,0,75).astype('uint8');Image.fromarray(rgba).save(base/'public'/'relief.png')
