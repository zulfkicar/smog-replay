import {currentFrame} from './replay-date.mjs';
import {attachChat} from './replay-chat.js';
import {trendView} from './place-trend.js';
import {openArchive} from './archive.js';
const $=id=>document.getElementById(id), NS='http://www.w3.org/2000/svg';
const colors=['#badcc7','#71bcb0','#ecce78','#e79a53','#c7594d','#8c3d65','#522f55'],cuts=[25,50,75,100,150,200];
function color(v){let i=cuts.findIndex(c=>v<c);return colors[i<0?6:i]}
function value(g,x,y){if(!g||!Number.isFinite(x)||!Number.isFinite(y))return null;let i=Math.round((x-g.west)/g.step),j=Math.round((y-g.south)/g.step);return i>=0&&i<g.w&&j>=0&&j<g.h?g.values[j*g.w+i]:null}
import {raster} from './surface.js';
async function get(file){let r=await fetch(file);if(!r.ok)throw Error(file);return r.json()}
try{
const [arc,outline,regionMap,osm]=await Promise.all([openArchive(),get('pak.json'),get('region.json'),get('osm-context.json')]);
const [districts,fires,kilns]=await Promise.all([get('places.json'),get('fire-context.json'),get('kilns.json')]);
const district=$('district');district.add(new Option('All Pakistan',''));for(const p of districts)district.add(new Option(p.name+' · '+p.province,p.id));
const {times,days,byTime,catalog,network}=arc;const url=new URLSearchParams(location.hash.slice(1));
window.addEventListener('hashchange',()=>location.reload());
let following=url.get('follow')==='today'||!times.includes(url.get('valid')),idx=following?currentFrame(times).idx:times.indexOf(url.get('valid'));
district.value=url.get('district')||'';
let preferred=Number(url.get('lead'))||24, timer=null,d,images,seq=0, playing=false;
let mode=['forecast','estimate','none'].includes(url.get('layer'))?url.get('layer'):'forecast',picked={name:'Pakistan'},first=true,bounds;
const stamp=v=>v.slice(5,16).replace('T',' ')+' PKT',located=s=>Number.isFinite(s.lat)&&Number.isFinite(s.lon);
const updateTrend=trendView($('placeTrend'),get,(time,h)=>{const i=times.indexOf(time);if(i>=0){stop();preferred=h;change(i)}}),cityPick=$('inspectCity'),citySites=new Map();
for(const [id,s] of Object.entries(network.meta)){if(!s.city||!located(s))continue;if(!citySites.has(s.city))citySites.set(s.city,[]);citySites.get(s.city).push({...s,id})}
cityPick.disabled=true;cityPick.add(new Option('Pakistan · all cities',''));for(const city of [...citySites.keys()].sort())cityPick.add(new Option(city,city));cityPick.value=citySites.has(url.get('city'))?url.get('city'):'';
function cityBox(city){const ss=citySites.get(city);if(!ss?.length)return null;const xs=ss.map(s=>s.lon),ys=ss.map(s=>s.lat);return [Math.min(...xs)-.08,Math.max(...xs)+.08,Math.min(...ys)-.08,Math.max(...ys)+.08]}
function chooseCity(city){cityPick.value=city;district.value='';picked={name:city||'Pakistan'};resetView();$('extent').value='all';focusBounds=cityBox(city);stationList();draw()}
cityPick.onchange=()=>chooseCity(cityPick.value);
let zoom=1,dx=0,dy=0,drag=null,skipClick=false;
$('inventory').textContent='LOCAL ARCHIVE';
$('archiveNote').textContent=catalog.frames.length+' of '+catalog.expected+' run/lead grids cached; '+days.length+' valid dates. '+network.reporting+' distinct stations reported at archived valid times. '+Object.keys(network.meta).length+' Pakistan registry IDs checked; '+network.unsupported.length+' legacy IDs cannot be queried with this hourly endpoint. Observations through '+stamp(network.observedThrough)+'. Station-history request failures: '+Object.keys(network.historyErrors).length+'. Hourly concentrations are means for the hour ending at the time shown. This is not an independent validation network.';
function stop(){playing=false;clearTimeout(timer);timer=null;$('play').textContent='Play';$('play').setAttribute('aria-pressed','false')}
function sync(i,choice){
 let valid=times[i],day=valid.slice(0,10);$('day').value=day;
 $('run').replaceChildren(...times.filter(t=>t.startsWith(day)).map(t=>new Option(t.slice(11,16),t)));$('run').value=valid;
 $('lead').replaceChildren(...byTime.get(valid).map(f=>new Option('+'+f.h+'h',f.h)));$('lead').value=choice.h;$('seek').value=i;
 $('todayNote').textContent=following?currentFrame(times).note:'Historical selection';$('frameLabel').textContent='Valid '+stamp(valid)+' · '+(i+1)+'/'+times.length;
 $('prev').disabled=i===0;$('next').disabled=i===times.length-1
}
async function change(i,follow=false){
 following=follow;
 const my=++seq;idx=Math.max(0,Math.min(times.length-1,i));const valid=times[idx],options=byTime.get(valid),f=options.find(f=>f.h===preferred)||options[0];sync(idx,f);
 $('geo').setAttribute('aria-busy','true');$('geo').classList.add('pending');
 try{
 const next=await arc.frame(f);if(seq!==my)return;d=next;cityPick.disabled=false;images={};
 if(first){first=false;const st=network.meta[url.get('station')];if(st){picked=d.stations.find(s=>s.id===url.get('station'))||{...st,id:url.get('station')};if(located(st))focusBounds=[st.lon-.7,st.lon+.7,st.lat-.55,st.lat+.55]}else if(cityPick.value){focusBounds=cityBox(cityPick.value);picked={name:cityPick.value}}else if(district.value)focusBounds=districts.find(p=>p.id===district.value)?.box}
 else if(picked.id){picked=d.stations.find(s=>s.id===picked.id)||{...picked,value:null,qc:null,time:null}}
 $('inspector').querySelector('h1').textContent=new Date(d.valid).toLocaleDateString('en-GB',{day:'numeric',month:'long',year:'numeric',timeZone:'Asia/Karachi'});
 $('stationTime').textContent=stamp(d.valid);$('forecastSrc').href=d.forecastUrl;$('estimateSrc').href=d.estimateUrl;
 $('runInfo').textContent='Initialized '+stamp(d.init)+'; generated '+stamp(d.issued)+'; valid '+stamp(d.valid)+'. Lead +'+d.h+'h. Provider status: '+d.status+'.'+(d.issued>=d.valid?' Generated at or after valid time; not evidence of a prospective forecast.':'');
 history.replaceState(null,'','#'+new URLSearchParams({valid:d.valid,lead:d.h,...(following?{follow:'today'}:{}),...(picked.id?{station:picked.id}:{}),...(district.value?{district:district.value}:{})}));
 stationList();draw();$('status').hidden=true;$('geo').classList.remove('pending');$('geo').dataset.valid=d.valid;
 }catch(err){if(seq===my){stop();$('status').hidden=false;$('status').textContent='Frame unavailable: '+err.message+'. Select another date or reload.'}}
 finally{if(seq===my)$('geo').setAttribute('aria-busy','false')}
}
$('today').onclick=()=>{stop();change(currentFrame(times).idx,true)};
for(const day of days)$('day').add(new Option(day,day));
$('day').onchange=()=>{stop();let dd=$('day').value, clock=times[idx].slice(11);let j=times.indexOf(dd+'T'+clock);change(j<0?times.findIndex(t=>t.startsWith(dd)):j)};
$('run').onchange=()=>{stop();change(times.indexOf($('run').value))};$('lead').onchange=()=>{stop();preferred=+$('lead').value;change(idx)};
$('seek').max=times.length-1;$('seek').oninput=()=>{stop();change(+$('seek').value)};
$('prev').onclick=()=>{stop();change(idx-1)};$('next').onclick=()=>{stop();change(idx+1)};
$('play').onclick=async()=>{if(playing)return stop();playing=true;$('play').textContent='Pause';$('play').setAttribute('aria-pressed','true');if(idx===times.length-1)await change(0);
 const tick=async()=>{if(!playing)return;await change(idx+1);if(idx===times.length-1)return stop();if(playing)timer=setTimeout(tick,Number($('speed').value))};if(playing)timer=setTimeout(tick,Number($('speed').value))};
document.addEventListener('visibilitychange',()=>{if(document.hidden)stop()});
let focusBounds=null;$('cells').onchange=()=>{$('field').classList.toggle('native',$('cells').checked);draw()};function resetView(){focusBounds=null;zoom=1;dx=dy=0}
function panel(name){const open=name!==null&&($('tools').hidden||$('tools').dataset.open!==name);$('tools').hidden=!open;$('tools').dataset.open=open?name:'';for(const btn of document.querySelectorAll('[data-panel]')){const on=open&&btn.dataset.panel===name;btn.setAttribute('aria-expanded',String(on));btn.setAttribute('aria-pressed',String(on));$(btn.dataset.panel).hidden=!on}if(!open&&name!==null)document.querySelector('[data-panel="'+name+'"]')?.focus()}
for(const btn of document.querySelectorAll('[data-panel]'))btn.onclick=()=>{panel(btn.dataset.panel);if(btn.dataset.panel==='chat'&&!$('tools').hidden)refreshChat()};
function dismiss(){let id=$('tools').dataset.open;panel(null);document.querySelector('[data-panel="'+id+'"]')?.focus()}
$('closeTool').onclick=dismiss;document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!$('tools').hidden)dismiss()});
$('inward').onclick=()=>{zoom=Math.min(12,zoom*1.45);draw()};$('outward').onclick=()=>{zoom=Math.max(.7,zoom/1.45);draw()};$('reset').onclick=()=>{cityPick.value='';district.value='';picked={name:'Pakistan'};stationList();$('extent').value='all';resetView();draw()};
function svg(tag,attrs,label){let n=document.createElementNS(NS,tag);for(let [k,v]of Object.entries(attrs))n.setAttribute(k,v);if(label)n.textContent=label;$('field').append(n);return n}
function xy(lon,lat){return [(lon-bounds.w)*bounds.s+bounds.x,(bounds.n-lat)*bounds.t+bounds.y]}
function selectSite(s){if(cityPick.value&&s?.city!==cityPick.value){cityPick.value=s?.id&&citySites.has(s.city)?s.city:'';stationList()}if(s?.id&&district.value&&!districts.find(p=>p.id===district.value)?.ids.includes(s.id)){district.value='';stationList()}if(!s)return;picked=s;if(s.id&&located(s)){zoom=1;dx=dy=0;focusBounds=[s.lon-.7,s.lon+.7,s.lat-.55,s.lat+.55];$('extent').value=(s.city||'').toLowerCase()==='lahore'?'east':(s.city||'').toLowerCase()==='karachi'?'south':'all'}$('place').value=s.id||'';draw()}
function draw(){if(!d)return;
 if($('tools').dataset.open==='chat')refreshChat();
 const box=osm[$('extent').value]?.bbox,region=focusBounds||($('extent').value==='all'||!box?[60,78.5,23,37.7]:[box[0],box[2],box[1],box[3]]);
 const field=$('field'),W=Math.max(300,field.clientWidth),H=Math.max(300,field.clientHeight),usable=W>680&&!$('inspector').hidden?W-(W>850?294:230):W;
 const [w,e,s,n]=region,ratio=Math.cos((n+s)/2*Math.PI/180),t=Math.min((usable-24)/((e-w)*ratio),(H-(W>680?124:42))/(n-s))*zoom,scale=t*ratio;bounds={w,n,t,s:scale,x:(usable-(e-w)*scale)/2+dx,y:(H-(n-s)*t)/2+(W>680?-15:7)+dy};
 field.setAttribute('viewBox','0 0 '+W+' '+H);field.replaceChildren();
 for(const land of regionMap){for(const ring of land.rings){svg('polygon',{points:ring.map(pt=>xy(...pt).join(',')).join(' '),fill:land.id==='PAK'?'#f1f2e8':'#eef0eb',stroke:'#bec7c5','stroke-width':1,'pointer-events':'none'})}}
 for(const [name,lon,lat]of [['IRAN',59,29],['AFGHANISTAN',65,33.2],['INDIA',76,27.8],['ARABIAN SEA',64,23.2]]){let [x,y]=xy(lon,lat);svg('text',{x,y,class:'country','text-anchor':'middle'},name)}
 if(mode!=='none'&&d[mode]){let g=d[mode],[x,y]=xy(g.west-g.step/2,g.south+(g.h-.5)*g.step);svg('image',{href:(images[mode+$('cells').checked]??=raster(g,$('cells').checked)),opacity:.84,x,y,width:g.w*g.step*scale,height:g.h*g.step*t,preserveAspectRatio:'none','data-layer':mode})}
 if($('roads').checked){const [xx,yy]=xy(58,39);svg('image',{href:'relief.png',x:xx,y:yy,width:23*scale,height:18*t,preserveAspectRatio:'none','pointer-events':'none','aria-hidden':'true'});
 const midLon=w+(usable/2-bounds.x)/scale,midLat=n-(H/2-bounds.y)/t;
 const detail=(usable/scale<3.4)&&Object.keys(osm).find(k=>{const b=osm[k].bbox;return k!=='all'&&b&&midLon>=b[0]&&midLon<=b[2]&&midLat>=b[1]&&midLat<=b[3]});
 const context=osm[detail||$('extent').value],transform='matrix('+scale+' 0 0 '+(-t)+' '+(bounds.x-w*scale)+' '+(bounds.y+n*t)+')';
 for(const [kind,stroke,sw] of [['boundary','#595b60',0.85],['river','#397d9a',1.15],['road','#936944',0.85]])if(context.paths[kind])svg('path',{d:context.paths[kind],transform,fill:'none',stroke,'stroke-width':sw,'vector-effect':'non-scaling-stroke',opacity:0.82,'stroke-dasharray':kind==='boundary'?'3 3':'none','pointer-events':'none','data-osm':kind});
 {const placed=[];for(const [name,lon,lat] of context.labels){if(['Karachi','Islamabad','Lahore','Sukkur','Quetta'].includes(name))continue;let [x,y]=xy(lon,lat);if(x<12||x>W-90||y<18||y>H-30||placed.some(p=>Math.abs(p[0]-x)<92&&Math.abs(p[1]-y)<23))continue;placed.push([x,y]);svg('text',{x,y,'pointer-events':'none'},name)}}
 }
 svg('polygon',{points:outline.map(pt=>xy(...pt).join(',')).join(' '),fill:'none',stroke:'#4b6255','stroke-width':1,'pointer-events':'none'});
 for(const [name,lon,lat]of [['Karachi',67.01,24.86],['Lahore',74.32,31.48],['Islamabad',73.1,33.72],['Quetta',66.99,30.18],['Sukkur',68.85,27.7]]){let [x,y]=xy(lon,lat);svg('text',{x:x+9,y:y-7,'pointer-events':'none'},name)}
 const active=districts.find(p=>p.id===district.value);
 const transform='matrix('+scale+' 0 0 '+(-t)+' '+(bounds.x-w*scale)+' '+(bounds.y+n*t)+')';
 for(const p of districts){p.path??=p.rings.map(r=>'M'+r.map(v=>v.join(',')).join('L')+'Z').join('');const shape=svg('path',{d:p.path,transform,fill:active===p?'#32617e':'transparent','fill-opacity':.14,'fill-rule':'evenodd',stroke:active===p?'#233747':'#68736e','stroke-width':active===p?2:.45,'vector-effect':'non-scaling-stroke','data-district':p.id});shape.onclick=e=>{e.stopPropagation();if(!skipClick)chooseDistrict(p.id)}}
 const reports=d.stations.filter(s=>Number.isFinite(s.value)),local=active?reports.filter(s=>active.ids.includes(s.id)):reports;
 const measured=reports.filter(s=>['ok','raw'].includes(String(s.qc).toLowerCase()));const avg=arr=>arr.reduce((sum,s)=>sum+s.value,0)/arr.length;
 const scope=cityPick.value?measured.filter(s=>s.city===cityPick.value):measured;const hero=document.createElement('strong');hero.textContent=scope.length?avg(scope).toFixed(0):'—';
 $('national').replaceChildren(hero,document.createTextNode('µg/m³ · '+(cityPick.value||'Pakistan')+' mean across '+scope.length+' raw/OK monitors'));
 const ranks=$('mapRanks');ranks.replaceChildren();if(!cityPick.value&&!active&&!picked.id){const groups=new Map();for(const st of measured){if(!st.city)continue;if(!groups.has(st.city))groups.set(st.city,[]);groups.get(st.city).push(st)}
 const best=[...groups.entries()].filter(([,v])=>v.length>=3).sort((a,b)=>avg(b[1])-avg(a[1])).slice(0,3);if(best.length){const h=document.createElement('b');h.textContent='Highest city means';ranks.append(h);for(const [city,ss] of best){const btn=document.createElement('button'),v=document.createElement('strong');v.textContent=avg(ss).toFixed(0);btn.append(v,document.createTextNode(city+' · '+ss.length+' monitors'));btn.onclick=()=>chooseCity(city);ranks.append(btn)}}}
 $('districtInfo').textContent=active?active.name+' · '+local.length+' reporting · '+(local.length?'range '+local.at(-1).value+'–'+local[0].value+' µg/m³':'no measured value'):'Choose a district on the map or from the list.';
 $('detail').href='districts.html?'+new URLSearchParams({district:district.value,valid:d.valid});
 $('skillLink').href='benchmark.html?'+new URLSearchParams({station:picked.id||'',city:picked.city||cityPick.value||'',lead:d.h});
 history.replaceState(null,'','#'+new URLSearchParams({valid:d.valid,lead:d.h,...(following?{follow:'today'}:{}),...(picked.id?{station:picked.id}:{}),...(mode!=='forecast'?{layer:mode}:{}),...(active?{district:active.id}:{}),...(cityPick.value?{city:cityPick.value}:{})}));
 if($('kilns').checked){let path='';for(const [,lon,lat] of kilns){const [x,y]=xy(lon,lat);if(x>=0&&x<=W&&y>=0&&y<=H)path+='M'+x.toFixed(1)+' '+y.toFixed(1)+'h1'}svg('path',{d:path,stroke:'#805518','stroke-width':3,fill:'none','pointer-events':'none','data-kilns':'1'})}
 const ff=fires[d.day];$('fires').disabled=!ff;const seen=(ff||[]).filter(f=>Date.parse(f[2])<=Date.parse(d.valid));$('fireNote').textContent=ff?seen.length+' regional detections by this hour · VIIRS / PAQI archive. Not evidence of source attribution.':'No dated fire snapshot for this day.';
 if(ff&&$('fires').checked)for(const f of seen){const [x,y]=xy(f[0],f[1]);const node=svg('circle',{cx:x,cy:y,r:2.7,fill:'#ee6b13','data-fire':'1'});const title=document.createElementNS(NS,'title');title.textContent=f[4]+' · '+f[2]+' · '+f[3]+' MW';node.append(title)}
 const markerLabels=[],detailed=usable/scale<2.5;
 if($('points').checked)for(const st of d.stations.filter(s=>s.value!=null&&located(s))){let [x,y]=xy(st.lon,st.lat);const label=detailed&&x>15&&x<usable-15&&y>15&&y<H-45&&!markerLabels.some(([xx,yy])=>Math.abs(xx-x)<35&&Math.abs(yy-y)<30);if(label)markerLabels.push([x,y]);const circle=svg('circle',{cx:x,cy:y,r:label?14:detailed?4:3.3,fill:color(st.value),stroke:'#142b2a','stroke-width':$('extent').value==='all'&&zoom<2?1.15:2,'data-site':st.id,style:'cursor:pointer'});let tip=document.createElementNS(NS,'title');tip.textContent=st.name+' · '+st.value+' µg/m³ · '+stamp(d.valid);circle.append(tip);if(label){const t=svg('text',{x,y:y+3.5,'text-anchor':'middle',class:'station-number','pointer-events':'none'},String(Math.round(st.value)));t.style.fill=st.value>=100?'white':'#172536'}circle.onclick=ev=>{ev.stopPropagation();if(!skipClick)selectSite(st)}}
 if(located(picked)){let [px,py]=xy(picked.lon,picked.lat);svg('circle',{cx:px,cy:py,r:10,fill:'none',stroke:'#142b2a','stroke-dasharray':'3 2','pointer-events':'none'});
 } let clock=d.valid.slice(11,16),avail=d.stations.filter(s=>s.value!=null).length;let note={forecast:['Forecast surface','+'+d.h+'h · valid '+clock+' PKT',d.forecast.count.toLocaleString()+' cells. Initialized '+stamp(d.init)+'. Provider status: '+d.status+'.'],estimate:['Later estimate',d.day+' · daily mean',d.estimate?d.estimate.count.toLocaleString()+' station-corrected cells. A daily estimate, not measured truth.':'No later estimate is available for this day.'],none:['No model surface','Geography only','Use the measured-points switch to isolate station readings. Select a site or any grid location to inspect values.']}[mode];
 $('title').textContent=note[0];$('badge').textContent=note[1];$('description').textContent=note[2]+' '+avail+'/'+d.stations.length+' reporting stations mapped at '+clock+' PKT.'+(d.valid>network.observedThrough?' Beyond this snapshot’s observation cutoff.':'');$('layerName').textContent=note[1];
 for(let b of document.querySelectorAll('[data-mode]'))b.setAttribute('aria-pressed',String(mode===b.dataset.mode));
 updateTrend(picked.id?picked.city:cityPick.value,picked.id||'',picked.id?picked.name:cityPick.value,d.valid,d.h);
 $('readout').hidden=!located(picked)&&!picked.id;
 const display=v=>v==null?'No value':v.toFixed(1);
 $('readout').innerHTML='<b></b><p class="note"></p><dl><dt>Forecast · '+clock+'</dt><dd>'+display(value(d.forecast,picked.lon,picked.lat))+'</dd><dt>Later estimate · day</dt><dd>'+display(value(d.estimate,picked.lon,picked.lat))+'</dd><dt>Sensor · '+clock+'</dt><dd>'+display(picked.value)+'</dd></dl><small>µg/m³ · raster values from their own containing cells</small>';
 $('readout').querySelector('b').textContent=picked.name||'Selected map location';$('readout').querySelector('p').textContent=(located(picked)?picked.lat.toFixed(3)+'°N · '+picked.lon.toFixed(3)+'°E':'Coordinates unavailable')+(picked.value!=null?' · QC: '+(picked.qc||'not provided'):'');
}
function chooseDistrict(id){cityPick.value='';district.value=id;const p=districts.find(p=>p.id===id);picked={name:p?.name||'Pakistan'};resetView();$('extent').value='all';focusBounds=p?.box||null;stationList();draw()}
$('kilns').onchange=draw;$('kilnNote').textContent=kilns.length.toLocaleString()+' records in published inventory.';
$('kiln').onchange=()=>{const k=kilns.find(k=>k[0]===$('kiln').value.trim().toUpperCase());if(!k){$('kilnNote').textContent='No matching kiln ID.';return}chooseDistrict('');picked={name:k[0]+' · '+k[3]+' · '+k[4],lat:k[2],lon:k[1]};focusBounds=[k[1]-.12,k[1]+.12,k[2]-.1,k[2]+.1];$('kilns').checked=true;$('kilnNote').textContent=picked.name+' · '+k[2]+', '+k[1];draw()};
$('summaryToggle').onclick=()=>{const pane=$('inspector');pane.hidden=!pane.hidden;$('summaryToggle').textContent=pane.hidden?'Show summary':'Hide summary';$('summaryToggle').setAttribute('aria-expanded',String(!pane.hidden));draw()};
district.onchange=()=>chooseDistrict(district.value);$('fires').onchange=draw;
const field=$('field');let panFrame=0;
field.onpointerdown=e=>{if(e.button!==0||drag)return;drag={id:e.pointerId,x:e.clientX,y:e.clientY,px:0,py:0,moved:false}};
field.onpointermove=e=>{if(!drag||drag.id!==e.pointerId)return;const x=e.clientX-drag.x,y=e.clientY-drag.y;if(!drag.moved&&Math.abs(x)+Math.abs(y)<=4)return;
if(!drag.moved){stop();field.setPointerCapture(e.pointerId);drag.moved=true;skipClick=true}drag.px=x;drag.py=y;if(!panFrame)panFrame=requestAnimationFrame(()=>{panFrame=0;if(drag)field.style.transform='translate3d('+drag.px+'px,'+drag.py+'px,0)'})};
function endPan(e){if(!drag||e.pointerId!==drag.id)return;const state=drag;drag=null;cancelAnimationFrame(panFrame);panFrame=0;field.style.transform='';if(state.moved){if(e.type==='pointerup'){dx+=e.clientX-state.x;dy+=e.clientY-state.y}draw();setTimeout(()=>skipClick=false,0)}}
field.onpointerup=field.onpointercancel=field.onlostpointercapture=endPan;window.addEventListener('pointerup',endPan);
const refreshChat=attachChat(()=>({d,picked,city:cityPick.value,district:districts.find(q=>q.id===district.value),value,busy:$('geo').getAttribute('aria-busy')==='true'||$('geo').classList.contains('pending')}),async({time,lead,site,city,area})=>{
 stop();const i=times.indexOf(time);if(i<0)return false;preferred=lead;await change(i);if(d.valid!==time||d.h!==lead||$('geo').classList.contains('pending'))return false;
 if(area)chooseDistrict(area);else chooseCity(citySites.has(city)?city:'');if(site){const st=d.stations.find(x=>x.id===site)||network.meta[site];if(st)selectSite({...st,id:site})}dismiss();return true});
$('field').onclick=ev=>{if(skipClick)return;const pt=new DOMPoint(ev.clientX,ev.clientY).matrixTransform($('field').getScreenCTM().inverse());selectSite({lon:bounds.w+(pt.x-bounds.x)/bounds.s,lat:bounds.n-(pt.y-bounds.y)/bounds.t})};
function stationList(){$('place').replaceChildren();$('rows').replaceChildren();$('place').add(new Option(cityPick.value?'All monitors · '+cityPick.value:'Selected map location',''));$('place').options[0].disabled=!cityPick.value;
$('networkCount').textContent=d.stations.length+' reporting at '+stamp(d.valid)+' · '+d.stations.filter(located).length+' located on map';for(const st of d.stations.filter(s=>(!cityPick.value||s.city===cityPick.value)&&(!district.value||districts.find(p=>p.id===district.value)?.ids.includes(s.id)))){ $('place').add(new Option(st.name,st.id));if(![st.name,st.city,st.provider].join(' ').toLowerCase().includes($('filter').value.toLowerCase().trim()))continue;let tr=$('rows').insertRow(),b=document.createElement('button');b.className='site';b.textContent=st.name;b.onclick=()=>{ $('extent').value='all';resetView();dismiss();selectSite(st)};tr.insertCell().append(b);tr.insertCell().textContent=st.value==null?'No reading':st.value.toFixed(1);let a=document.createElement('a');a.href=st.url;a.textContent=st.provider||'Record';tr.insertCell().append(a);tr.insertCell().textContent=st.qc||'unspecified'}
if(picked.id&&!d.stations.some(s=>s.id===picked.id))$('place').add(new Option(picked.name+' · no reading',picked.id));$('place').value=picked.id||'';} $('filter').oninput=stationList; $('place').onchange=()=>{if(!$('place').value&&cityPick.value)return chooseCity(cityPick.value);resetView(); $('extent').value='all';selectSite(d.stations.find(s=>s.id===$('place').value)||picked)};
for(const [key,name] of Object.entries({twin:'Islamabad–Rawalpindi',peshawar:'Peshawar',multan:'Multan',quetta:'Quetta',faisalabad:'Faisalabad'}))if(osm[key])$('extent').add(new Option(name,key));
$('extent').onchange=()=>{cityPick.value='';resetView();district.value='';picked={name:$('extent').selectedOptions[0].textContent};stationList();draw()};
$('roads').onchange=$('points').onchange=draw;for(const b of document.querySelectorAll('[data-mode]'))b.onclick=()=>{mode=b.dataset.mode;draw()};
$('legend').innerHTML=colors.map((c,i)=>'<span><i style="background:'+c+'"></i>'+['0','25','50','75','100','150','200+'][i]+'</span>').join('');
$('geo').hidden=false;$('status').hidden=true;await change(idx,following);if(new URLSearchParams(location.search).get('ask')==='1'){panel('chat');refreshChat()}new ResizeObserver(()=>draw()).observe(field);
}catch(e){$('status').hidden=false;$('status').textContent='Could not load this local episode. Reload the page after checking the snapshot. '+e.message}
