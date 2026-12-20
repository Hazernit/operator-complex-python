const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
(async()=>{
 const options={headless:true};
 if(process.env.CHROME_BIN) options.executablePath=process.env.CHROME_BIN;
 const browser= await chromium.launch(options);
 try {
 const page=await browser.newPage({viewport:{width:1440,height:900}});
 const req=[],errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.on('request',r=> req.push(r.url()));
 const url=pathToFileURL(path.resolve('docs/research/simulation-studio/route-review.html')).href;
 await page.goto(url);
 for (const [width,height] of [[1440,900],[1280,800],[1920,1080],[1024,640],[390,844],[320,640]]) {
   await page.setViewportSize({width,height});
   const stats=await page.evaluate(()=>[document.documentElement.scrollWidth,document.documentElement.scrollHeight]);
   console.log(width,height,'page',stats);
   assert(stats[0] <= width);
   if(width>=1280) assert(stats[1]<=height);
 }
 await page.setViewportSize({width:1440,height:900});
 let count=0;
 for (const model of ['air','water','ground']) {
   await page.selectOption('#model',model);
   for (const conflict of ['segment','target','lost']) {
     await page.selectOption('#case',conflict);
     const state = await page.evaluate(()=>[document.documentElement.dataset.model,document.documentElement.dataset.case,document.querySelectorAll('.layerlist input:enabled').length,document.querySelectorAll('.targets .good').length]);
     assert.deepEqual(state,[model,conflict,({segment:11,target:10,lost:7})[conflict],2]);
     assert.equal(await page.locator('.section').isVisible(), model==='air');
     for (const box of await page.locator('.layerlist input:enabled').all()) {
       const name=await box.getAttribute('value');
       await box.focus();
       await page.keyboard.press('Space');
       assert.equal(await page.locator('[data-layer="'+name+'"]:visible').count(),0);
       await page.keyboard.press('Space');
       assert(await page.locator('[data-layer="'+name+'"]:visible').count()>0);
       count++;
     }
     console.log('OK',state);
   }
 }
 assert.deepEqual(req,[url]); assert.deepEqual(errors,[]);
 console.log({layerPairs:count,externalRequests:req.length-1,errors,version:browser.version()});
 } finally {await browser.close()}
})().catch(e=>{ console.error(e); process.exit(1) });
