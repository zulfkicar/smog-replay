const $=id=>document.getElementById(id), fmt=n=>n.toFixed(1), pct=n=>(n*100).toFixed(1)+'%', cap=s=>s[0].toUpperCase()+s.slice(1);
async function local(path){const r=await fetch(path);if(!r.ok)throw Error(path);return r.json()}
try {
 const [data,border,districts]=await Promise.all([local('replay.json'),local('pak.json'),local('places.json')]);
 const cities=data.cities,names=Object.keys(cities),dates=[...new Set(names.flatMap(n=>Object.keys(cities[n].days)))].sort();
 const param=new URLSearchParams(location.hash.slice(1));let city=names.includes(param.get('city'))?param.get('city'):'lahore', date=dates.includes(param.get('date'))?param.get('date'):data.episode, lead=param.get('lead')==='72'?'72':'24', revealed=false;
 for(const c of names)$('city').add(new Option(cap(c),c));
 for(const d of dates)$('date').add(new Option(d,d));
 function proj(lon,lat){return [42+(lon-60)*28,380-(lat-23)*25]}
 const districtPaths=districts.map(p=>'<path d="'+p.rings.map(r=>'M'+r.map(pt=>proj(...pt).map(v=>v.toFixed(1)).join(',')).join('L')+'Z').join('')+'" fill="none" stroke="#789398" stroke-width=".4"/>').join('');function map(){
 let grid='';for(const lon of [62,66,70,74,78]){const x=proj(lon,23)[0];grid+='<path d="M'+x+' 0v410" stroke="#c7d5c8"/><text x="'+(x+3)+'" y="400" fill="#516858" font-size="10">'+lon+'°E</text>'}
 for(const lat of [24,28,32,36]){const y=proj(60,lat)[1];grid+='<path d="M0 '+y+'h560" stroke="#c7d5c8"/>'}
 const outline=border.map(pt=>proj(...pt).join(',')).join(' ');let marks='';
 for(const c of names){const s=cities[c],[x,y]=proj(s.lon,s.lat),selected=c===city,dx=c==='peshawar'?-13:13;
 marks+='<g class="dot" role="button" aria-label="Select '+cap(c)+'" tabindex="0" data-city="'+c+'" transform="translate('+x+' '+y+')">'+(selected?'<circle r="15" fill="#89afa0" opacity=".5"/>':'')+'<circle r="7" fill="'+(selected?'#114855':'#fffef3')+'" stroke="#204e51" stroke-width="2"/><text x="'+dx+'" text-anchor="'+(dx<0?'end':'start')+'" dy="5">'+cap(c)+'</text></g>'}
 $('map').innerHTML=grid+'<polygon points="'+outline+'" fill="#c5d5bb" stroke="#839980" stroke-width="1.5"/>'+districtPaths+'<image href="relief.png" x="-14" y="-20" width="644" height="450" preserveAspectRatio="none"/><text x="56" y="372" fill="#617b75" font-family="Georgia" font-style="italic">Arabian Sea</text>'+marks;
 for(const el of $('map').querySelectorAll('.dot')){let choose=()=>{city=el.dataset.city;render();$('city').focus()};el.onclick=choose;el.onkeydown=e=>{if(['Enter',' '].includes(e.key)){e.preventDefault();choose()}}}
 }
 function render(){
 $('city').value=city;$('date').value=date;history.replaceState(null,'','#'+new URLSearchParams({city,date,lead}));map();
 for(const h of ['24','72'])$('h'+h).setAttribute('aria-pressed',String(lead===h));
 const s=cities[city],d=s.days[date],f=d?.forecasts[lead];
 $('id').textContent='OPENAQ / '+s.station;$('place').textContent=cap(city);
 $('window').textContent='Daily mean ending '+date+' at 08:00 PKT';
 $('reveal').textContent=revealed?'Hide measurements':'Reveal measurements';$('reveal').setAttribute('aria-pressed',String(revealed));$('reveal').disabled=!d;
 $('result').innerHTML=f?'<span class="stamp">'+lead+'h lead · retrospective forecast</span><div class="metric"><strong class="big">'+fmt(f.mean)+'</strong><span class="unit">µg/m³ predicted mean</span></div><p>Chance of exceeding 75 µg/m³: <b>'+pct(f.p)+'</b><br>Issue: '+f.issue+' · 08:00 PKT</p>':'<p>No '+lead+'h forecast for this station and window.</p>';
 $('measured').innerHTML=!d?'<p>No evaluated window here. <button id="near">Nearest available date</button></p>':revealed?'<div class="meas"><span class="stamp">'+(d.actual>75?'Above threshold':'At or below threshold')+'</span><div class="metric"><strong class="big">'+fmt(d.actual)+'</strong><span class="unit">µg/m³ '+(d.imputed?'study target¹':'measured mean')+'</span></div><small>'+(d.imputed?'¹ Contains gap-filled hours; not a fully measured daily mean.':'All 24 hourly slots verified against the raw monitor file.')+'</small></div>':'<div class="meas quiet">Outcome hidden. Reveal measurements to compare.</div>';
 if($('near'))$('near').onclick=()=>{date=Object.keys(s.days).sort((a,b)=>Math.abs(Date.parse(a)-Date.parse(date))-Math.abs(Date.parse(b)-Date.parse(date)))[0];render()};
 $('table').innerHTML='<table><thead><tr><th>Lead</th><th>Issue date · PKT</th><th>Predicted mean</th><th>Chance &gt; 75</th><th>Baseline chance</th><th>Forecast − target</th></tr></thead><tbody>'+['24','72'].map(h=>{const z=d?.forecasts[h];return '<tr><th>'+h+'h</th>'+(z?'<td>'+z.issue+'</td><td>'+fmt(z.mean)+'</td><td>'+pct(z.p)+'</td><td>'+pct(z.baseline)+'</td><td>'+(revealed?fmt(z.mean-d.actual):'Hidden')+'</td>':'<td colspan="5">Not available</td>')+'</tr>'}).join('')+'</tbody></table>';
 $('trace').replaceChildren();if(revealed&&d){let mx=Math.max(80,...d.hours.filter(v=>v!=null));const y=v=>94-v/mx*86;const path=d.hours.map((v,i)=>v==null?'':((!i||d.hours[i-1]==null)?'M':'L')+(15+i*24)+' '+y(v)).join(' ');
 $('trace').innerHTML='<p class="note"><b>Monitor trace</b> · hourly slots, previous day 09:00 through selected day 08:00 PKT · dashed line: 75 µg/m³</p><svg class="chart" viewBox="0 0 585 103" role="img" aria-label="Hourly PM2.5 concentrations, with values listed below"><path d="M15 '+y(75)+'h552" stroke="#95512e" stroke-dasharray="6 4"/><path d="'+path+'" fill="none" stroke="#205455" stroke-width="3"/>'+d.hours.map((v,i)=>v==null?'':'<circle cx="'+(15+i*24)+'" cy="'+y(v)+'" r="2.5" fill="#205455"/>').join('')+'</svg><details><summary>Hourly source readings</summary><p>'+d.hours.map((v,i)=>String((9+i)%24).padStart(2,'0')+':00 — '+(v==null?'missing':fmt(v))).join(' · ')+'</p></details>'}
 }
 $('city').onchange=e=>{city=e.target.value;render()};$('date').onchange=e=>{date=e.target.value;render()};for(const h of ['24','72'])$('h'+h).onclick=()=>{lead=h;render()};$('reveal').onclick=()=>{revealed=!revealed;render()};
 render();$('status').hidden=true;$('app').hidden=false;
} catch(e){$('status').textContent='The local archive could not be loaded. Start the local server and reload this page. '+e.message}
