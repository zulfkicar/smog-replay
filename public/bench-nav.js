const nav=document.querySelector('#benchNav'),picker=document.querySelector('#studyPicker'),sel=picker.querySelector('select'),main=nav.parentNode;
const studies={'coverage-holdout':'Rawalpindi · coverage-first transfer','karachi-holdout':'Karachi · mixing height and wind','multan-holdout':'Multan · geographic transfer','faisalabad-holdout':'Faisalabad · geographic transfer','winter-validation':'Winter validation by city',longRecord:'Historical station model'};
studies['daily-change']='Day-to-day change · evening trend';
const alerts=document.createElement('a');alerts.href='#alert-replay';alerts.textContent='Smog warnings';nav.prepend(alerts);
for(const [id,label] of Object.entries(studies))sel.add(new Option(label,id));
import('./change-panel.js');
import('./alert-replay.js');
function render(){const key=location.hash.slice(1),mode=key==='alert-replay'?'alerts':key==='prospective'?'prospective':studies[key]?'study':'archive';
main.classList.toggle('warning-view',mode==='alerts');
for(const a of nav.children){const current=(a.hash==='#archive'&&mode==='archive')||(a.hash==='#prospective'&&mode==='prospective')||(a.hash==='#coverage-holdout'&&mode==='study');if(current)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current')}
picker.hidden=mode!=='study';if(mode==='study')sel.value=key;
if(mode==='alerts')alerts.setAttribute('aria-current','page');
for(const el of main.children){if(el.matches('a[href^="#"]'))el.hidden=true;else if(el.matches('.toolbar,.ledger'))el.hidden=mode!=='archive';else if(el.matches('.historyCard'))el.hidden=el.id!==key}}
sel.onchange=()=>{location.hash=sel.value};window.addEventListener('hashchange',()=>{render();nav.scrollIntoView({block:'start'})});new MutationObserver(render).observe(main,{childList:true});render();
const horizon=document.querySelector('#horizon'),rail=document.createElement('div');rail.id='leadRail';rail.setAttribute('aria-label','Forecast horizon');rail.setAttribute('role','group');horizon.closest('label').after(rail);
function leads(){if(!horizon.options.length)return;rail.replaceChildren();for(const opt of horizon.options){const b=document.createElement('button');b.textContent=opt.textContent;b.setAttribute('aria-pressed',String(opt.selected));b.onclick=()=>{horizon.value=opt.value;horizon.dispatchEvent(new Event('change'));leads();rail.children[horizon.selectedIndex]?.focus()};rail.append(b)}}
new MutationObserver(leads).observe(horizon,{childList:true});horizon.addEventListener('change',leads);leads();
