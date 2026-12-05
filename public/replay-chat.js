// A small query interface, not a general-purpose LLM. Every answer keeps its original frame.
export function answer(question,{d,picked,city,district,value,busy}){
 if(!d||busy)return 'The frame is changing or unavailable. Try again when the map is ready.';
 const q=question.trim().toLowerCase().replace(/[?!.]/g,'').replace(/^please +/,'').trim();
 const scope=picked.id?picked.name:city||district?.name||'Pakistan';
 const rows=d.stations.filter(s=>Number.isFinite(s.value)&&['raw','ok'].includes(String(s.qc).toLowerCase())&&(picked.id?s.id===picked.id:city?s.city===city:district?district.ids.includes(s.id):true));
 const mean=a=>(a.reduce((x,y)=>x+y,0)/a.length),fmt=v=>v.toFixed(1);
 if(/^(how many (monitors|stations)( reported| are reporting| are there| reported here)?|coverage|station count)$/.test(q))return scope+': '+rows.length+' monitors reported a raw/OK hourly PM2.5 reading. Missing readings are not zero.';
 if(/^(measured mean|what did monitors measure|average pm2?\s?5|what was measured|what (is|was) the (average|mean)( pm25| reading)?( here)?)$/.test(q))return rows.length?scope+': '+fmt(mean(rows.map(s=>s.value)))+' µg/m³ across '+rows.length+' reporting monitors (unweighted, not population exposure).':scope+': no qualifying measurements.';
 if(/^(how far off was the forecast|how accurate was the forecast|did the forecast overpredict|forecast error|compare forecast (with|to) (observations|measurements)|forecast vs actual)$/.test(q)){
 if(Date.parse(d.issued)>=Date.parse(d.valid))return 'This grid was generated at or after the selected hour. It cannot be scored as an as-issued forecast.';
 const pairs=rows.map(s=>[value(d.forecast,s.lon,s.lat),s.value]).filter(([x])=>Number.isFinite(x));if(!pairs.length)return scope+': no matched grid cells and monitor readings.';
 return scope+' · +'+d.h+'h grid, '+pairs.length+' matched monitors. Forecast mean '+fmt(mean(pairs.map(([x])=>x)))+', measured mean '+fmt(mean(pairs.map(([,y])=>y)))+', mean absolute error '+fmt(mean(pairs.map(([x,y])=>Math.abs(x-y))))+' µg/m³. Signed bias '+fmt(mean(pairs.map(([x,y])=>x-y)))+' µg/m³ (forecast minus measured). This is one hour, not winter model performance.'}
 if(/^(highest readings|which monitors (were highest|had the highest readings)|top stations)$/.test(q))return rows.length?scope+' · highest hourly readings: '+[...rows].sort((a,b)=>b.value-a.value).slice(0,3).map(s=>s.name+' ('+fmt(s.value)+' µg/m³)').join('; ')+'.':scope+': no qualifying measurements.';
 return 'I can answer the suggested questions for the place selected on the map. I cannot infer pollution causes or answer unrestricted questions.'}
const scopeName=c=>c.picked.id?c.picked.name:c.city||c.district?.name||'Pakistan';
const validRows=c=>c.d.stations.filter(s=>Number.isFinite(s.value)&&['raw','ok'].includes(String(s.qc).toLowerCase()));
function ranked(q,c){
 const key=q.toLowerCase().trim().replace(/[?!.]/g,'');
 if(/^(which (cities|city) (had|has|have) the highest (mean|readings)|most polluted cities|highest city means|rank cities)$/.test(key)){
 const groups=new Map();for(const s of validRows(c)){if(!s.city)continue;let g=groups.get(s.city)||[];g.push(s);groups.set(s.city,g)}
 return {intro:'Highest measured city means across Pakistan, counting cities with at least three reporting monitors.',items:[...groups].filter(([,v])=>v.length>=3).map(([city,ss])=>({city,name:city,note:ss.length+' monitors',v:ss.reduce((a,s)=>a+s.value,0)/ss.length})).sort((a,b)=>b.v-a.v).slice(0,5)}
 }
 if(/^(biggest forecast miss|where did the forecast miss most|which station had the largest (error|miss))$/.test(key)){
 if(Date.parse(c.d.issued)>=Date.parse(c.d.valid))return {intro:'This grid was issued too late to score as a forecast.',items:[]};
 const ss=validRows(c).filter(s=>c.picked.id?s.id===c.picked.id:c.city?s.city===c.city:c.district?c.district.ids.includes(s.id):true);
 return {intro:'Largest absolute misses in '+scopeName(c)+' at this hour. Both values are PM2.5 in µg/m³.',items:ss.map(s=>({s,x:c.value(c.d.forecast,s.lon,s.lat)})).filter(r=>Number.isFinite(r.x)).map(({s,x})=>({site:s.id,city:s.city,name:s.name,note:'Forecast '+x.toFixed(1)+' · measured '+s.value.toFixed(1),v:Math.abs(x-s.value)})).sort((a,b)=>b.v-a.v).slice(0,3)}
 }return null}
export function attachChat(context,inspect){
 const $=id=>document.getElementById(id),make=(tag,text,cls)=>Object.assign(document.createElement(tag),{textContent:text,className:cls||''});
 const input=$('question'),log=$('thread'),scroller=$('chatScroll'),send=$('askForm').querySelector('button');let last='';
 const actions=['Highest city means','Biggest forecast miss','Measured mean','Forecast error','How many monitors reported?','Highest readings'];
 function refresh(){const c=context();$('chatContext').textContent=c.d?'About '+scopeName(c)+' · '+c.d.valid.slice(5,16).replace('T',' ')+' PKT · +'+c.d.h+'h':'Loading replay…'}
 function prompts(){const host=$('suggest');host.replaceChildren();for(const q of actions.filter(x=>x!==last)){const b=make('button',q);b.onclick=()=>ask(q);host.append(b)}}
 function ask(q){const c=context(),snapshot=c.d&&!c.busy?{time:c.d.valid,lead:c.d.h,city:c.city,area:c.district?.id,site:c.picked.id}:null;
 const box=make('article',''),bubble=make('div',q,'chatBubble'),reply=make('div','','chatReply'),mark=make('small',snapshot?scopeName(c)+' · '+snapshot.time.slice(5,16).replace('T',' ')+' PKT · +'+snapshot.lead+'h':'Archive','chatStamp');
 box.append(bubble,mark,reply);const result=snapshot&&ranked(q,c);reply.append(make('p',result?result.intro:answer(q,c)));
 const textParts=[reply.textContent];function mapButton(label,dest,host){const b=make('button',label,'chatMap');b.onclick=async()=>{if(!(await inspect(dest)))b.textContent='Frame unavailable'};host.append(b)}
 if(result){const list=make('ol','','chatResults');for(const item of result.items){const li=make('li','');li.append(make('b',item.name),make('strong',item.v.toFixed(1)),make('small',item.note));mapButton('Show on map',{...snapshot,area:null,city:item.city,site:item.site},li);list.append(li);textParts.push(item.name+': '+item.v.toFixed(1)+' · '+item.note)}reply.append(list);if(!result.items.length)reply.append(make('p','No qualifying matched records.'))}
 const tools=make('div','','chatActions');if(snapshot){if(!result)mapButton('View this frame',snapshot,tools);const frame=new URL(location.href),qs=new URLSearchParams(frame.hash.slice(1));qs.delete('follow');qs.set('valid',snapshot.time);qs.set('lead',snapshot.lead);frame.searchParams.delete('ask');frame.hash=qs;const ref=make('a','Frame link');ref.href=frame.href;tools.append(ref);const copy=make('button','Copy answer');copy.onclick=async()=>{try{await navigator.clipboard.writeText(mark.textContent+'\n'+textParts.join('\n')+'\n'+frame.href);copy.textContent='Copied'}catch{copy.textContent='Select text to copy'}};tools.append(copy)}reply.append(tools);
 $('chatWelcome').hidden=true;$('chatPrompt').textContent='Ask next';log.append(box);if(log.children.length>20)log.firstChild.remove();last=q;prompts();refresh();scroller.scrollTop+=box.getBoundingClientRect().top-scroller.getBoundingClientRect().top-10;
 }
 input.oninput=()=>send.disabled=!input.value.trim();$('askForm').onsubmit=e=>{e.preventDefault();const q=input.value.trim();if(!q)return;ask(q);input.value='';send.disabled=true;input.focus()};prompts();refresh();return refresh}
