export const models={temp:'Smog Replay · temperature',p:'Yesterday · persistence',cams:'CAMS Global',wind:'Smog Replay · wind',season:'Monthly climatology'};
export const pktDay=(ms=Date.now())=>new Date(ms+5*3600000).toISOString().slice(0,10);
export function stationDay(cat,rows,site,day){const row=rows.find(r=>r.site===site&&r.day===day);if(cat.kind==='retrospective')return {row,status:row?'Held-out prediction · retrospective':'No matched historical record'};let status=row?(row.y==null?'Awaiting measurement':'Settled'):day<cat.firstTarget?'Before prospective coverage':day>cat.lastTarget?'Outside benchmark':day>pktDay(Date.parse(cat.asof))?'Not yet issued':'No issue recorded in this snapshot';return {row,status}}
export function compare(cat,rows,{city='',from,to,keys=['temp','p']}){
 const pairs=rows.filter(r=>r.day>=from&&r.day<=to&&(!city||cat.stations[r.site]?.city===city)&&Number.isFinite(r.y)&&keys.every(k=>Number.isFinite(r[k]))).sort((a,b)=>a.day.localeCompare(b.day)||a.site.localeCompare(b.site));
 const groups=new Map();for(const r of pairs){const g=groups.get(r.site)||{site:r.site,n:0,wins:0,ties:0,sum:0};g.n++;const delta=Math.abs(r[keys[1]]-r.y)-Math.abs(r[keys[0]]-r.y);g.sum+=delta;if(delta>0)g.wins++;if(delta===0)g.ties++;groups.set(r.site,g)}
 const sites=[...groups.values()].map(g=>({...g,gain:g.sum/g.n})).sort((a,b)=>b.gain-a.gain||a.site.localeCompare(b.site));return {pairs,sites,mae:Object.fromEntries(keys.map(k=>[k,pairs.length?pairs.reduce((v,r)=>v+Math.abs(r[k]-r.y),0)/pairs.length:null]))}
}
export function largestMisses(pairs,model){return [...pairs].sort((a,b)=>Math.abs(b[model]-b.y)-Math.abs(a[model]-a.y)||a.site.localeCompare(b.site))}
export function csv(pairs){const keys=['kind','day','site','issued','temp','wind','p','season','cams','y','hours','settled','camsRetrieved'];return [keys.join(','),...pairs.map(r=>keys.map(k=>JSON.stringify(r[k]??(k==='kind'?'prospective':''))).join(','))].join('\n')}
