const {chromium}=require('playwright'),assert=require('node:assert/strict'),path=require('node:path');
(async()=>{const b=await chromium.launch({executablePath:process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true});try{
const p=await b.newPage({viewport:{width:1280,height:900}}),errors=[],external=[];p.on('pageerror',e=>errors.push(e.message));p.on('request',r=>{if(!r.url().startsWith('http://127.0.0.1:8796/'))external.push(r.url())});
await p.goto('http://127.0.0.1:8796/index.html');await p.locator('#app').waitFor();assert.equal(await p.locator('#place').textContent(),'Lahore');await p.click('#reveal');assert.match(await p.locator('#measured').textContent(),/134.6/);
await p.click('#h72');assert.match(await p.locator('#result').textContent(),/170.0/);
for(const c of ['karachi','islamabad','peshawar','lahore']){await p.locator('[data-city="'+c+'"]').click();assert.equal(await p.inputValue('#city'),c);assert.ok((await p.locator('#table tbody tr').count())===2)}
await p.click('#h24');await p.screenshot({path:path.join(__dirname,'desktop.png'),fullPage:true});
const miss=await p.evaluate(async()=>{const d=await(await fetch('replay.json')).json();return Object.values(d.cities).flatMap(x=>Object.keys(x.days)).find(k=>!d.cities.lahore.days[k])});await p.selectOption('#date',miss);await p.locator('#near').click();assert.notEqual(await p.inputValue('#date'),miss);
await p.setViewportSize({width:390,height:844});await p.reload();await p.locator('#app').waitFor();assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));await p.screenshot({path:path.join(__dirname,'mobile.png'),fullPage:true});assert.deepEqual(errors,[]);assert.deepEqual(external,[]);console.log('PASS: verified episode, leads, four map stations, missing-date recovery, mobile width, local requests only')
}finally{await b.close()}})().catch(e=>{console.error(e);process.exitCode=1})
