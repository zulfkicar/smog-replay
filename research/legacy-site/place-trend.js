// Read only matched, previously issued forecast rows. Never interpolate observations.
export function trendView(root,load,onTime){
 const index=()=>load('full/series/index.json');let catalog=null,cache=new Map(),last='',sequence=0;
 const node=(tag,text)=>Object.assign(document.createElement(tag),{textContent:text});
 return async function update(city,id,name,valid,lead){
 const key=JSON.stringify([city,id,valid,lead]);if(key===last)return;last=key;const ver=++sequence;
 root.replaceChildren();root.hidden=!city;if(!city)return;
 root.append(node('h3',name||city),node('p','Loading paired readings…'));
 try{const files=await(catalog??=index());if(ver!==sequence)return;
 let records={};if(Object.hasOwn(files,city)){if(!cache.has(city)){if(cache.size>=4)cache.delete(cache.keys().next().value);cache.set(city,load('full/series/'+files[city]))}records=await cache.get(city)}
 if(ver!==sequence)return;
 const stop=Date.parse(valid),start=stop-48*3600000,groups=new Map();
 for(const [station,rs] of Object.entries(records)){if(id&&id!==station)continue;for(const [time,h,x,y] of rs){const t=Date.parse(time);if(h!==lead||t<start||t>stop)continue;const g=groups.get(t)||{t,time,x:0,y:0,n:0};g.x+=x;g.y+=y;g.n++;groups.set(t,g)}}
 const points=[...groups.values()].sort((a,b)=>a.t-b.t).map(g=>({...g,x:g.x/g.n,y:g.y/g.n}));root.replaceChildren(node('h3',name||city),node('p','48 hours through '+valid.slice(5,16).replace('T',' ')+' PKT · +'+lead+'h grid forecast'));
 if(!points.length){root.append(node('p','No matched forecast and monitor readings in this window.'));return}
 const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg');svg.setAttribute('viewBox','0 0 260 94');svg.setAttribute('role','img');svg.setAttribute('aria-label','Forecast and measured PM2.5; exact values in the table below.');
 const mx=Math.max(1,...points.flatMap(g=>[g.x,g.y])),xx=t=>8+244*(t-start)/(stop-start),yy=v=>84-66*v/mx;
 function mark(tag,attrs){const el=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))el.setAttribute(k,v);svg.append(el);return el}
 mark('text',{x:5,y:12,'font-size':10}).textContent=Math.ceil(mx)+' µg/m³';mark('line',{x1:8,x2:252,y1:84,y2:84,stroke:'#d2d8dc'});
 for(const [k,col] of [['x','#18776d'],['y','#1c2636']]){const path=points.map((g,i)=>(i&&g.t-points[i-1].t<=3*3600000?'L':'M')+xx(g.t)+','+yy(g[k])).join(' ');mark('path',{d:path,fill:'none',stroke:col,'stroke-width':2});for(const g of points)mark('circle',{cx:xx(g.t),cy:yy(g[k]),r:2,fill:col})}
 root.append(svg,node('small','Teal: forecast · Black: measured. Means use the same monitors at each hour; monitor counts can change.'));
 const detail=node('details',''),summary=node('summary','View '+points.length+' matched hours'),table=node('table','');detail.append(summary,table);const head=table.createTHead().insertRow();for(const v of ['PKT','Forecast','Measured','Sites'])head.append(node('th',v));const body=table.createTBody();for(const g of points.slice().reverse()){const tr=body.insertRow();const go=node('button',g.time.slice(5,16).replace('T',' '));go.title='Replay this matched hour';go.onclick=()=>onTime(g.time,lead);tr.insertCell().append(go);for(const v of [g.x.toFixed(1),g.y.toFixed(1),g.n])tr.insertCell().textContent=v}root.append(detail)
 }catch(e){if(ver===sequence){catalog=null;cache.delete(city);last='';root.replaceChildren(node('p','Trend unavailable: '+e.message));const b=node('button','Retry trend');b.onclick=()=>update(city,id,name,valid,lead);root.append(b)}}}
}
