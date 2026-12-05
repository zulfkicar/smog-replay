const {chromium}=require('playwright'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const read=f=>JSON.parse(fs.readFileSync(path.join(__dirname,'public/full/alert-library',f)));
(async()=>{const b=await chromium.launch({executablePath:process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe'});
try{const p=await b.newPage();await p.goto('http://127.0.0.1:8796/benchmark.html#alert-replay');const buttons=p.locator('#arCounts button');
await buttons.first().waitFor();assert.ok(await p.locator('.intro').isHidden());assert.ok(await p.locator('#studyPicker').isHidden());assert.ok(await p.locator('#arCases').isHidden());
const index=read('index.json');let checked=0;
for(const city of ['lahore','karachi','islamabad','peshawar'])for(const h of [24,72]){
  const rows=index.series.filter(s=>s.city===city&&s.horizon===h).flatMap(s=>read(s.file));
  await p.selectOption('#arCity',city);await p.selectOption('#arLead',String(h));await buttons.first().waitFor();
  await p.locator('#arMethod').evaluate(e=>e.open=true);
  for(const include of [false,true]){
    await p.locator('#arFilled').setChecked(include);const pool=rows.filter(r=>include||!r.estimated);
    for(const cut of [0,25,50,75,100]){
      await p.locator('#arCut').fill(String(cut));
      const groups=[pool.filter(r=>r.p>=cut/100&&r.mean>75),pool.filter(r=>r.p<cut/100&&r.mean>75),pool.filter(r=>r.p>=cut/100&&r.mean<=75)];
      assert.deepEqual((await buttons.locator('strong').allTextContents()).map(Number),groups.map(g=>g.length));
      for(let i=0;i<3;i++){
        const btn=buttons.nth(i);if(!groups[i].length){assert.ok(await btn.isDisabled());continue}
        await btn.click();assert.deepEqual((await p.locator('#arDate option').allTextContents()).sort(),groups[i].map(r=>r.date).sort());
      }
      checked++;
    }
  }
}
await p.selectOption('#arCity','lahore');await p.selectOption('#arLead','24');await buttons.first().waitFor();await p.locator('#arCut').fill('50');await p.click('#arAll');await p.selectOption('#arDate','2025-02-17');await p.locator('#arResult summary').click();await p.getByText(/257 of 261/).waitFor();
await p.setViewportSize({width:390,height:844});assert.ok(await p.locator('#alert-replay').evaluate(e=>e.scrollWidth<=e.clientWidth+1));await p.locator('#arCut').focus();await p.keyboard.press('ArrowRight');assert.equal(await p.inputValue('#arCut'),'51');await p.click('#benchNav a[href="#archive"]');await p.locator('.intro').waitFor();
console.log('PASS',checked,'city/horizon/cutoff/coverage combinations; counts and exact drill-down dates; keyboard and narrow layout');
}finally{await b.close()}})().catch(e=>{console.error(e);process.exitCode=1});
