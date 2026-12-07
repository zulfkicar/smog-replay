const panel=document.createElement('section');panel.className='historyCard';panel.id='prospective';document.querySelector('.intro').after(panel);
try{const r=await fetch('full/prospective.json',{cache:'no-store'});if(!r.ok)throw Error(r.status);const d=await r.json(),s=d.pooled;
panel.innerHTML='<div class="eyebrow">PROSPECTIVE · WINTER 2026–27</div><h2>Temperature is the default. Can wind improve it?</h2><p class="counts"></p><div style="overflow:auto"><table><thead><tr><th>City</th><th>Enrolled</th><th>Issued</th><th>Scored</th><th>Temperature · default</th><th>Wind · challenger</th><th>Persistence</th></tr></thead><tbody></tbody></table></div><p class="note"></p><details><summary>Protocol and coverage</summary><p class="coverage"></p><p>Same station-days for all models. MAE in µg/m³; lower is better. Persistence and both models use the same partial prior-day mean available at issuance (at least 18 measured hours). Once the target day ends, its first qualifying archived mean is locked. A dash means no scores, never zero error. No retrospective rows are included.</p></details>';
panel.querySelector('.counts').textContent=s.issued+' forecasts issued · '+s.pending+' awaiting readings · '+s.scored+' scored across '+s.days+' dates.';
const open=document.createElement('a');open.href='stations.html';open.textContent='Inspect forecasts by station →';panel.querySelector('.counts').after(open);const row=(name,v,n)=>{const tr=panel.querySelector('tbody').insertRow();for(const k of [name,n,v.issued,v.scored,...['temp','wind','p'].map(k=>v[k]==null?'—':v[k].toFixed(2))])tr.insertCell().textContent=k};
for(const [c,v] of Object.entries(d.cities))row(c,v,v.sites);row('All cities',s,Object.values(d.cities).reduce((a,v)=>a+v.sites,0));panel.querySelector('.coverage').textContent=d.coverage;panel.querySelector('.note').textContent='Last local check: '+d.asof.slice(0,16).replace('T',' ')+' PKT.'+(d.issues.length?' Some source checks failed; missing pairs are not scored.':'');const title=document.createElement('h3');title.textContent='Five-way baseline comparison';const expl=document.createElement('p');expl.textContent=s.common_n+' settled station-days with all five forecasts. CAMS Global via Open-Meteo is archived as retrieved before the target day; the exact model initialization is not supplied. Climatology is a frozen city/month historical mean. Positive skill means lower MAE than persistence.';panel.append(title,expl);
const wrap=document.createElement('div');wrap.style.overflow='auto';wrap.innerHTML='<table><thead><tr><th>Model</th><th>MAE</th><th>RMSE</th><th>Skill vs persistence</th></tr></thead><tbody></tbody></table>';panel.append(wrap);for(const [key,name] of Object.entries({temp:'Temperature',wind:'Temperature + wind',p:'Persistence',season:'Seasonal climatology',cams:'CAMS Global'})){const m=s.common?.[key],tr=wrap.querySelector('tbody').insertRow();for(const v of [name,m?.mae.toFixed(2)??'—',m?.rmse.toFixed(2)??'—',m?.skill_vs_p!=null?(100*m.skill_vs_p).toFixed(1)+'%':'—'])tr.insertCell().textContent=v}
const ev=d.evening,card=document.createElement('section');
card.innerHTML='<h3>23:15 PKT · does the evening trend anticipate sharp changes?</h3><p></p><div style="overflow:auto"><table><thead><tr><th>Model</th><th>MAE</th><th>Rise hits</th><th>Missed rises</th><th>False rise alarms</th><th>Fall hits</th><th>Missed falls</th><th>False fall alarms</th></tr></thead><tbody></tbody></table></div><small>Alerts: predicted change of at least 25 µg/m³ from the prior-day mean available at issue. Actual events: same threshold between two settled daily means (at least 18 hours each). All three forecasts use the same pre-cutoff snapshot. No later readings, fallback or backfilled forecasts.</small>';
card.querySelector('p').textContent=ev?ev.issued+' matched forecasts per model · '+ev.pending+' pending · '+ev.scored+' settled station-days.':'Awaiting the first report from the frozen evening benchmark.';
for(const [key,label] of [['temp','Temperature · default'],['p','Persistence'],['evening','Evening trend']]){
  const m=ev?.models[key],row=card.querySelector('tbody').insertRow();
  for(const value of [label,m?.mae?.toFixed(2),...['rise','fall'].flatMap(dir=>['hits','misses','false_alarms'].map(k=>ev?.scored?m[dir][k]:null))])row.insertCell().textContent=value??'—';
}
panel.append(card);
try {
  const res=await fetch('full/oct31-trial.json',{cache:'no-store'});
  if(res.ok){
    const t=await res.json(),h=document.createElement('h3'),note=document.createElement('p');
    h.textContent='Independent daytime challenger vs Hawanama';
    const fmt=v=>v==null?'—':v.toFixed(2);
    note.textContent=t.issued+' station forecasts sealed · '+t.matched_before_target+' provider forecasts archived before target · '+t.scored+' settled pairs. Matched MAE (µg/m³): challenger '+fmt(t.adaptive_mae)+', Hawanama '+fmt(t.paqi_mae)+', carry-forward '+fmt(t.carry_mae)+'. Missing receipts are not backfilled. Temperature remains the operational default.';
    panel.append(h,note);
  }
} catch { /* Separate trial; its availability must not hide the main benchmark. */ }
try{
  const res=await fetch('full/weather-trial.json',{cache:'no-store'});
  if(res.ok){
    const t=await res.json(),el=document.createElement('section');
    el.innerHTML='<h3>Frozen station + weather · prospective trial</h3><p></p><div style="overflow:auto"><table><thead><tr><th>Forecast</th><th>MAE</th><th>Rise hits</th><th>Missed rises</th><th>False rise alarms</th><th>Fall hits</th><th>Missed falls</th><th>False fall alarms</th></tr></thead><tbody></tbody></table></div><small>Sharp means ≥25 µg/m³ above or below the trailing 24-hour station mean available at issue. All models are scored on the identical settled rows. A dash means no settled comparisons.</small>';
    el.querySelector('p').textContent=t.issued+' station-days issued ('+t.without_weather+' without complete weather) · '+t.paired+' Hawanama receipts paired before midnight · '+t.settled+' settled.';
    for(const [key,label] of [['station_weather','Station + weather'],['carry','Carry-forward'],['hawanama','Hawanama']]){
      const row=el.querySelector('tbody').insertRow(),m=t.models[key];
      for(const v of [label,m.mae?.toFixed(2),...['rise','fall'].flatMap(d=>['hits','misses','false_alarms'].map(k=>t.settled?m[d][k]:null))])row.insertCell().textContent=v??'—';
    }
    panel.append(el);
  }
}catch{ /* This independent arm may not yet have a local report. */ }
if(d.evidence_audit){const proof=document.createElement('p');proof.textContent='Evidence checked: '+d.evidence_audit.verified_issues+' issued station-days and '+d.evidence_audit.verified_settlements+' settlements. Counts exclude historical evaluations.';panel.append(proof)}if(location.hash==='#prospective')panel.scrollIntoView()
}catch(e){panel.textContent='Prospective ledger unavailable: '+e.message}
