// Read local snapshots only. Bounded cache and per-frame reads keep startup independent of archive size.
export async function json(file){
 const r=await fetch(file,{cache:file.endsWith('catalog.json')?'no-store':'default'});
 if(!r.ok)throw Error(file+' ('+r.status+')');return r.json()
}
export async function openArchive(){
 const [catalog,network]=await Promise.all([json('full/catalog.json'),json('full/stations.json')]);
 const byTime=new Map(), cache=new Map();
 for(const f of catalog.frames){if(!byTime.has(f.valid))byTime.set(f.valid,[]);byTime.get(f.valid).push(f)}
 for(const choices of byTime.values())choices.sort((a,b)=>a.h-b.h);
 const times=[...byTime.keys()].sort(),days=[...new Set(times.map(t=>t.slice(0,10)))];
 if(!times.length)throw Error('No verified frames in catalogue');
 function load(path){
   if(cache.has(path)){const val=cache.get(path);cache.delete(path);cache.set(path,val);return val}
   const val=json(path).catch(e=>{cache.delete(path);throw e});cache.set(path,val);
   if(cache.size>18)cache.delete(cache.keys().next().value);return val
 }
 async function frame(f){
   const [grid,estimate,obs]=await Promise.all([load('full/grids/'+f.key+'.json'),
     catalog.estimates[f.day]?load('full/estimates/'+f.day+'.json'):null,load('full/observations/'+f.day+'.json')]);
   if(grid.valid!==f.valid||!(f.valid in obs))throw Error('Mismatched archive timestamp');
   const sourceEnd=new Date(Math.min(Date.parse(f.day+'T00:00:00+05:00')+86400000,Date.parse(network.observedThrough)+1000)).toISOString();
   const reports=Object.entries(obs[f.valid]).map(([id,[value,qc]])=>({...network.meta[id],id,value,qc,time:f.valid,
      url:'https://hawanama.org/api/v1/reports/stations/history?'+new URLSearchParams({station_ids:id,start:f.day,end:sourceEnd,parameters:'pm25'})}));
   const stations=reports.sort((a,b)=>b.value-a.value||a.id.localeCompare(b.id));
   return {...f,forecast:grid,estimate,issued:grid.issued,status:grid.status,stations,
     forecastUrl:'https://hawanama.org/api/v1/open/forecast/grid/'+f.run+'/'+f.h,
     estimateUrl:'https://hawanama.org/api/v1/open/estimation/'+f.day}
 }
 return {catalog,network,byTime,times,days,frame}
}
