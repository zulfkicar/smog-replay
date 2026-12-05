const section = document.createElement('section');
section.className = 'historyCard';
section.id = 'daily-change';
section.hidden = location.hash !== '#daily-change';
document.querySelector('main').append(section);
section.innerHTML = `<h2>Can we forecast tomorrow’s change?</h2>
<p>Each line shows the difference from yesterday’s measured concentration at the same monitor, averaged across matched monitors in each city. Persistence always predicts zero change. Missing days break the lines.</p>
<img src="change-panel.png" style="width:100%;height:auto" alt="Daily measured and forecast changes in Karachi and Rawalpindi, winter 2025–26. Large measured changes are often underestimated.">
<h3>Sharp rises and falls</h3><p>A sharp event means a station’s daily mean rose or fell by at least 25 µg/m³. A hit requires a forecast of that size in the same direction. MAE is computed on individual station-days, before averaging.</p>
<label>Score sample <select></select></label><div style="overflow:auto"><table><thead><tr><th>Model</th><th>All days: MAE</th><th>Rise MAE</th><th>Rise hits / events</th><th>Rise false alarms</th><th>Fall MAE</th><th>Fall hits / events</th><th>Fall false alarms</th></tr></thead><tbody></tbody></table></div>
<p class="sample"></p><p>Historical end-of-day replay. The evening model adjusts yesterday’s average using its final six hours, the daily level and the previous change. This is a previously inspected holdout, not a prospective result. The frozen temperature model remains the default.</p>`;
try {
  const r=await fetch('change-study.json'); if(!r.ok) throw Error();
  const {scores,fallback,gain_ci}=await r.json();
  const select=section.querySelector('select'), body=section.querySelector('tbody');
  for(const city of new Set(scores.map(d=>d.city))) select.add(new Option(city,city));
  function draw(){
    body.replaceChildren();
    const rows=scores.filter(d=>d.city===select.value);
    for(const [key,title] of [['p','Persistence'],['temp','Frozen temperature'],['evening','Evening challenger']]){
      const [a,b,c]=['All','Rise','Fall'].map(k=>rows.find(d=>d.model===key && d.slice===k));
      const tr=body.insertRow();
      for(const v of [title,a.mae?.toFixed(2),...[b,c].flatMap(d=>[d.mae?.toFixed(2),d.hits+' / '+d.n,d.alerts-d.hits])])
        tr.insertCell().textContent=v??'—';
    }
    section.querySelector('.sample').textContent=rows[0].n+' matched station-days in this sample. Across all cities: '+fallback+' evening forecasts fell back to frozen temperature; paired week-block 95% interval for mean error reduction versus temperature: '+gain_ci.join(' to ')+' µg/m³.';
  }
  select.onchange=draw;draw();
} catch { section.querySelector('.sample').textContent='Scores could not be loaded.'; }
