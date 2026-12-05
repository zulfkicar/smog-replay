// One decision, then the cases behind it. All classifications use unrounded values.
const panel=document.createElement('article');
Object.assign(panel,{className:'historyCard',id:'alert-replay',hidden:location.hash!=='#alert-replay'});
document.querySelector('main').append(panel);
panel.innerHTML=`<div class="eyebrow">Past forecasts · Pakistan</div><h1>When would you warn?</h1>
<p>Explore past days with high air pollution. A lower cutoff sends more warnings; a higher one lets more days pass without a warning.</p>
<div class="alert-controls"><label>City<select id="arCity"></select></label><label>Look ahead<select id="arLead"><option value="24">One day</option><option value="72">Three days</option></select></label></div>
<div class="ar-rule"><label for="arCut">Warn when the chance reaches <output id="arValue">50%</output></label><input id="arCut" type="range" min="0" max="100" step="1" value="50" aria-valuetext="50 percent"><div><span>More warnings</span><span>Fewer warnings</span></div></div>
<p id="arCount" role="status"></p><div id="arCounts" aria-label="Replay forecasts by outcome"></div>
<button id="arAll" type="button" hidden>Browse all dates →</button>
<section id="arCases" hidden><h2 tabindex="-1" id="arHeading"></h2><label>Forecast date · Pakistan time<select id="arDate"></select></label><div id="arResult"></div></section>
<details id="arMethod"><summary>About these warnings</summary><p>This is a historical simulation, not a live advisory. A high-pollution event is a 24-hour average PM2.5 above 75 µg/m³ at the monitor. The slider changes when a warning would be sent, not the probability or the pollution limit.</p><label><input id="arFilled" type="checkbox"> Include days with missing readings filled in by the study</label></details>`;
const el=id=>panel.querySelector('#'+id),city=el('arCity'),lead=el('arLead'),cut=el('arCut'),day=el('arDate'),filled=el('arFilled');
const labels=['Events caught','Events missed','False alarms','No warning needed'];
const names=['Warning matched the event','Event without a warning','Warning without an event','No warning and no event'];
const cache=new Map(),folder='full/alert-library/';
let manifest,rows=[],cases=[],selected=null,wanted='2025-02-17',request=0;
const fmt=n=>(100*n).toFixed(1)+'%';
const group=r=>r.mean>75?(r.p>=cut.valueAsNumber/100?0:1):(r.p>=cut.valueAsNumber/100?2:3);
const sentence=(parent,tag,msg)=>{const n=document.createElement(tag);n.textContent=msg;parent.append(n);return n};
async function get(file){if(!cache.has(file)){const res=await fetch(folder+file);if(!res.ok)throw Error();cache.set(file,await res.json())}return cache.get(file)}
function local(date,h){return new Date(Date.parse(date+'T08:00:00Z')+h*3600000).toISOString().slice(0,16).replace('T',' ')}
function show(){
  const box=el('arResult');box.replaceChildren();
  const r=cases.find(x=>x.date===day.value);if(!r)return;
  wanted=r.date;const i=group(r),h=+lead.value;
  sentence(box,'h3',names[i]);
  sentence(box,'p','At 08:00 the forecast gave a '+fmt(r.p)+' chance of high pollution. At your '+cut.value+'% cutoff, '+([0,2].includes(i)?'a warning would be sent.':'no warning would be sent.'));
  sentence(box,'p','The '+(r.estimated?'gap-filled':'measured')+' 24-hour average was '+r.mean.toFixed(1)+' µg/m³, '+(r.mean>75?'above':'at or below')+' the limit of 75.');
  const more=sentence(box,'details','');sentence(more,'summary','Forecast evidence');
  sentence(more,'p','Target window: '+local(r.date,h-23)+' to '+local(r.date,h+1)+' PKT. Prior 24-hour average: '+r.past.toFixed(1)+' µg/m³; last hourly input: '+r.last.toFixed(1)+' µg/m³. '+(r.input_estimated?'The predictor window includes gap-filled readings.':'The pollution predictor window had no filled gaps.'));
  sentence(more,'p','Weather inputs were delayed 72 hours ('+r.temp.toFixed(1)+' °C, wind '+r.wind.toFixed(2)+' m/s); solar inputs were delayed seven days. These are replay assumptions, not delivery receipts.');
  const lo=Math.min(9,Math.floor(r.p*10))*10;
  sentence(more,'p',r.peers?r.events+' of '+r.peers+' earlier forecasts in the '+lo+'–'+(lo+10)+'% band were followed by high pollution. Average probability in that band: '+fmt(r.peer_p)+'.':'No earlier, fully measured cases in this probability band for this city, forecast window and feed.');
  if(r.series==='islamabad_extension')sentence(more,'p','This date uses the later Islamabad reference monitor; earlier comparisons use the same feed.');
  const a=sentence(more,'a','View archived values');a.href=folder+r.file;
}
function render(){
  el('arValue').textContent=cut.value+'%';cut.setAttribute('aria-valuetext',cut.value+' percent');
  const pool=rows.filter(r=>filled.checked||!r.estimated),n=[0,0,0,0];pool.forEach(r=>n[group(r)]++);
  el('arCount').textContent=pool.length+' archived forecasts · '+(n[0]+n[1])+' high-pollution events. Select a count to see its dates.';
  const wrap=el('arCounts');wrap.replaceChildren();
  labels.slice(0,3).forEach((label,i)=>{
    const b=document.createElement('button');b.type='button';b.dataset.group=i;b.setAttribute('aria-pressed',String(selected===i));b.disabled=!n[i];
    sentence(b,'strong',n[i]);sentence(b,'span',label+' →');wrap.append(b);
    b.onclick=()=>open(i);
  });
  el('arAll').hidden=false;el('arCases').hidden=selected===null;
  if(selected===null)return;
  cases=selected===-1?pool:pool.filter(r=>group(r)===selected);
  el('arHeading').textContent=selected===-1?'All forecast dates':labels[selected];
  day.replaceChildren(...cases.map(r=>new Option(r.date,r.date)));day.disabled=!cases.length;
  if(cases.some(r=>r.date===wanted))day.value=wanted;
  show();if(!cases.length)el('arResult').textContent='No cases at this cutoff. Choose another count or browse all dates.';
}
function open(i){selected=i;render();el('arHeading').focus()}
function fail(fn){el('arCount').textContent='Could not load these forecasts. ';const b=sentence(el('arCount'),'button','Try again');b.onclick=fn}
async function load(){
  const id=++request;selected=null;rows=[];cut.disabled=true;filled.disabled=true;el('arCases').hidden=true;el('arCounts').replaceChildren();el('arAll').hidden=true;el('arCount').textContent='Loading forecasts…';
  try{const parts=manifest.series.filter(s=>s.city===city.value&&s.horizon===+lead.value);
    const lists=await Promise.all(parts.map(async s=>(await get(s.file)).map(r=>({...r,series:s.series,file:s.file}))));
    if(id!==request)return;rows=lists.flat().sort((a,b)=>b.date.localeCompare(a.date));cut.disabled=filled.disabled=false;render();
  }catch{if(id===request)fail(load)}
}
async function start(){try{manifest=await get('index.json');city.replaceChildren(...[...new Set(manifest.series.map(s=>s.city))].map(c=>new Option(c[0].toUpperCase()+c.slice(1),c)));city.value='lahore';await load()}catch{fail(start)}}
city.onchange=lead.onchange=load;cut.oninput=filled.onchange=render;el('arAll').onclick=()=>open(-1);day.onchange=show;start();
