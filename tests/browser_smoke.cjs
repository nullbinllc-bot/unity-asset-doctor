// Optional browser integration test. Requires Playwright and a running demo dashboard.
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');

(async()=>{
  const browser = await chromium.launch({headless:true, executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH||chromium.executablePath()});
  try {
    const page = await browser.newPage({viewport:{width:1440,height:1050}});
    const errors=[];page.on('pageerror',error=>errors.push(error.message));
    await page.goto(process.argv[2]||'http://127.0.0.1:8765');
    await page.waitForLoadState('networkidle');
    await page.getByRole('button',{name:'Scan project',exact:true}).click();
    await page.waitForFunction(()=>document.querySelector('#file-count').textContent!=='—');
    assert(Number(await page.locator('#finding-total').textContent())>0);
    await page.locator('#toast').waitFor({state:'hidden'});
    await page.screenshot({path:'/tmp/asset-doctor-desktop.png',fullPage:true});
    await page.locator('#severity').selectOption('warning');
    assert(await page.locator('#findings tr').count()>0);
    assert.equal(await page.locator('#findings .badge.error').count(),0);
    await page.locator('#findings tr').first().click();
    await page.getByRole('button',{name:'Mark reviewed',exact:true}).click();
    assert.equal(await page.locator('#review-count').textContent(),'1');
    await page.locator('#close-detail').click();
    await page.locator('#search').fill('does-not-exist');
    assert.equal(await page.locator('#findings tr').count(),0);
    await page.locator('#search').fill('');
    await page.locator('#severity').selectOption('all');
    const downloadPromise=page.waitForEvent('download');
    await page.locator('#export-json').click();
    const download=await downloadPromise;
    const report=JSON.parse(fs.readFileSync(await download.path(),'utf8'));
    assert.equal(report.schema_version,1);
    assert(report.findings.length>0);
    await page.getByRole('button',{name:'Scan settings',exact:true}).click();
    await page.locator('#baseline-file').setInputFiles({name:'baseline.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(report))});
    await page.waitForFunction(()=>document.querySelector('#finding-total').textContent==='0');
    await page.locator('#clear-baseline').click();
    await page.locator('#texture-size').fill('4096');
    await page.getByRole('button',{name:'Apply settings',exact:true}).click();
    await page.getByRole('button',{name:'Scan project',exact:true}).click();
    await page.waitForFunction(()=>document.querySelector('#history-count').textContent==='2');
    await page.locator('#rule').selectOption('all');
    assert(!await page.locator('#findings').textContent().then(t=>t.includes('large-texture')));
    await page.locator('[data-view="history"]').click();
    assert.equal(await page.locator('.history-row').count(),2);
    await page.locator('.history-row').last().click();
    assert(await page.locator('#findings').textContent().then(t=>t.includes('large-texture')));
    await page.locator('#findings tr').first().click();
    await page.screenshot({path:'/tmp/asset-doctor-detail.png',fullPage:true});
    await page.locator('#close-detail').click();
    await page.setViewportSize({width:390,height:844});
    await page.screenshot({path:'/tmp/asset-doctor-mobile.png',fullPage:true});
    const layout=await page.evaluate(()=>({width:document.documentElement.scrollWidth,viewport:window.innerWidth,overflow:[...document.querySelectorAll('body *')].filter(e=>e.getBoundingClientRect().right>window.innerWidth).map(e=>[e.tagName,e.id,e.className,Math.round(e.getBoundingClientRect().right)]).slice(0,12)}));
    assert(layout.width<=layout.viewport,JSON.stringify(layout));
    assert.deepEqual(errors,[]);
    console.log('Browser checks passed: scanning, filters, review, export, baseline, settings, history and mobile layout.');
  } finally { await browser.close(); }
})().catch(error=>{console.error(error);process.exitCode=1;});
