const {chromium}=require('playwright'),assert=require('node:assert/strict'),path=require('node:path');
(async()=>{const b=await chromium.launch({executablePath:process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true});try{
const p=await b.newPage({viewport:{width:1240,height:900}}),errors=[],outside=[];p.on('pageerror',e=>errors.push(e.message));p.on('request',r=>{if(!r.url().startsWith('http://127.0.0.1:8796/')&&!r.url().startsWith('data:'))outside.push(r.url())});
await p.goto('http://127.0.0.1:8796/geography.html?product=spatial');const ready=()=>p.waitForFunction(()=>document.getElementById('geo').dataset.valid&&document.getElementById('geo').getAttribute('aria-busy')==='false');await ready();
const days=await p.locator('#day option').allTextContents();assert.ok(days.length>6);
async function check(){await ready();const valid=await p.locator('#geo').getAttribute('data-valid');assert.equal(valid,await p.inputValue('#run'));
const obs=await p.evaluate(async v=>(await(await fetch('full/observations/'+v.slice(0,10)+'.json')).json())[v],valid);
assert.equal(await p.locator('[data-site]').count(),Object.keys(obs).length);
let keys=Object.keys(obs);if(keys.length){await p.selectOption('#place',keys[0]);assert.equal(await p.locator('#readout dd').last().textContent(),obs[keys[0]][0].toFixed(1))}
}
for(const day of days){await p.selectOption('#day',day);await check()}
if(days.at(-1)>='2026-12-06'){await p.click('[data-mode="estimate"]');assert.equal(await p.locator('#field image[data-layer]').count(),0);assert.equal(await p.locator('[data-site]').count(),0);await p.click('[data-mode="forecast"]')}await p.selectOption('#day','2026-11-21');await ready();await p.selectOption('#run','2026-11-21T05:00:00+05:00');await ready();await p.selectOption('#lead','24');await check();
const measured=await p.locator('#networkCount').textContent();let options=await p.locator('#lead option').allTextContents();if(options.length>1){await p.locator('#lead').selectOption({index:0});await check();assert.equal(await p.locator('#networkCount').textContent(),measured)}
await p.click('[data-mode="estimate"]');assert.equal(await p.locator('#field image[data-layer]').getAttribute('data-layer'),'estimate');await p.click('[data-panel="stations"]');await p.fill('#filter','lahore');assert.ok(await p.locator('#rows tr').count()>0);await p.keyboard.press('Escape');await p.click('[data-panel="layers"]');await p.uncheck('#points');assert.equal(await p.locator('[data-site]').count(),0);await p.check('#points');await p.uncheck('#roads');assert.equal(await p.locator('[data-osm]').count(),0);await p.check('#roads');await p.click('#closeTool');
const pos=await p.inputValue('#seek');await p.click('#play');await p.waitForFunction(i=>document.querySelector('#seek').value!==i,pos);await p.click('#play');await check();await p.reload();await check();await p.click('[data-mode="forecast"]');
await p.screenshot({path:path.join(__dirname,'tracker-desktop.png')});await p.setViewportSize({width:390,height:844});assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));await p.screenshot({path:path.join(__dirname,'tracker-mobile.png'),fullPage:true});
assert.deepEqual(outside,[]);assert.deepEqual(errors,[]);console.log('PASS calendar, valid-hour joins, multiple leads, playback, exact values, source filters, local-only, mobile; dates',days.length);
}finally{await b.close()}})().catch(e=>{console.error(e);process.exitCode=1})
