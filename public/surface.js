const anchors=[[0,186,220,199],[25,113,188,176],[50,236,206,120],[75,231,154,83],[100,199,89,77],[150,140,61,101],[200,82,47,85]];
const lut=Array.from({length:801},(_,i)=>{const v=i/4,j=Math.min(5,Math.max(0,anchors.findLastIndex(a=>a[0]<=v))),a=anchors[j],b=anchors[j+1],t=(v-a[0])/(b[0]-a[0]);return a.slice(1).map((n,k)=>Math.round(n+(b[k+1]-n)*t))});
export function raster(g,native=false){const z=native?1:4,c=document.createElement('canvas');c.width=g.w*z;c.height=g.h*z;const ctx=c.getContext('2d'),im=ctx.createImageData(c.width,c.height);
for(let y=0;y<c.height;y++)for(let x=0;x<c.width;x++){const u=(x+.5)/z-.5,v=g.h-.5-(y+.5)/z;let n=g.values[Math.round(v)*g.w+Math.round(u)];if(n==null)continue;
if(!native){let s=0,w=0;for(let j=Math.floor(v);j<=Math.ceil(v);j++)for(let i=Math.floor(u);i<=Math.ceil(u);i++){if(i<0||j<0||i>=g.w||j>=g.h)continue;let a=g.values[j*g.w+i],b=(1-Math.abs(i-u))*(1-Math.abs(j-v));if(a!=null){s+=a*b;w+=b}}if(w)n=s/w}
let off=4*(y*c.width+x);im.data.set(lut[Math.max(0,Math.min(800,Math.round(n*4)))],off);im.data[off+3]=255}
ctx.putImageData(im,0,0);return c.toDataURL()}
