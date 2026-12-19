import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFile, readdir } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { extname, resolve } from 'node:path';

const roots = process.argv.slice(2);
assert.equal(roots.length, 3, 'Expected web directories before #81, after #81 and main');
const { chromium, expect } = createRequire(resolve(roots[0], 'package.json'))('@playwright/test');
const types = {'.html':'text/html','.js':'text/javascript','.css':'text/css','.json':'application/json'};
const browser = await chromium.launch();
const url = 'http://127.0.0.1:8553/';
const screenshots = process.env.SHOTS === '1';
console.log('Node', process.version, 'Chromium', browser.version());
try {
 for (const [index, root] of roots.entries()) {
  const dist = resolve(root, 'dist');
  const files = ['/index.html', ...(await readdir(resolve(dist, 'assets'))).map(name=>'/assets/'+name)].sort();
  const assets = new Map(), hash = createHash('sha256');
  for (const file of files) {
   const bytes = await readFile(dist+file);
   hash.update(file).update(bytes);
   assets.set(file, bytes);
  }
  const catalog = files.find(file=>file.endsWith('.json'));
  const fixture = JSON.parse(assets.get(catalog));
  console.log('build', index, hash.digest('hex'));
  for (const size of [3,1000]) {
   const recordings = size===3 ? fixture.recordings : Array.from({length:size}, (_,i)=>({
    ...fixture.recordings[i%3], id:'record-'+i, file:'record-'+i+'.txt',
    title:i===999?'Длинное название последней учебной записи в каталоге':'Запись '+i, frameCount:i+1,
   }));
   const context = await browser.newContext({viewport:{width:320,height:568},locale:'ru-RU',serviceWorkers:'block'});
   const page = await context.newPage();
   page.setDefaultTimeout(5000);
   const failures = [];
   page.on('pageerror', err=>failures.push(err.message));
   await page.route('**/*', route=>{
    const loc = new URL(route.request().url());
    const path = loc.pathname==='/'?'/index.html':loc.pathname;
    if(loc.origin!==new URL(url).origin || !assets.has(path)) {
     failures.push(loc.href); return route.abort();
    }
    const body = path===catalog?JSON.stringify({schemaVersion:1,recordings}):assets.get(path);
    return route.fulfill({status:200,contentType:types[extname(path)],body});
   });
   await page.addInitScript(()=>{
    const observer = new MutationObserver(()=>{
     const first=document.querySelector('.report select option');
     if(!first)return;
     window.firstCount=first.parentElement.options.length;
     observer.disconnect();
    });
    observer.observe(document,{subtree:true,childList:true});
   });
   const checks=[], measurements=[];
   async function fit(label) {
    const [windowWidth,clientWidth,scrollWidth]=await page.evaluate(()=>[innerWidth,document.documentElement.clientWidth,document.documentElement.scrollWidth]);
    assert.deepEqual([windowWidth,clientWidth],[320,320],label);
    measurements.push(scrollWidth);
    if (index !== 0 || size!==1000) assert.equal(scrollWidth,320,label);
    // Keep the historical #81 failure observable and prove it is absent after the change.
    if(index===0 && size===1000 && label==='summary') assert.ok(scrollWidth>clientWidth,label);
    checks.push(label);
   }
   const link = name=>page.getByRole('link',{name,exact:true});
   const button = name=>page.getByRole('button',{name,exact:true});
   await page.goto(url);
   await expect(page.getByRole('region',{name:'Сводка по каталогу'})).toBeVisible();
   await fit('summary');
   await link('Отчёты').click();
   const select = page.getByRole('combobox',{name:'Учебная запись'});
   await expect(select.locator('option')).toHaveCount(size);
   assert.equal(await page.evaluate(()=>window.firstCount),size);
   await expect(select).toHaveValue(recordings[0].id);
   for(const entry of [recordings.at(-1),recordings[0]]) {
    await select.selectOption(entry.id);
    await expect(select).toHaveValue(entry.id);
    await expect(page.locator('.report-details dd').first()).toHaveText(entry.file);
    await fit('report '+entry.id);
    const [download]=await Promise.all([page.waitForEvent('download'),button('Скачать JSON').click()]);
    assert.equal(download.suggestedFilename(),'report-'+entry.id+'.json');
    const data=JSON.parse(await readFile(await download.path(),'utf8'));
    assert.deepEqual(data,{schemaVersion:1,source:'training-fixtures',recording:entry});
    if (screenshots && index===2 && size===1000) await page.screenshot({path:'report-'+entry.id+'.png'});
   }
   await link('История записей').click();
   const table=page.getByRole('table');
   await expect(table.getByText(recordings[0].file,{exact:true})).toBeVisible();
   await button('Следующая страница').click();
   await expect(table.getByText(recordings[2].file,{exact:true})).toBeVisible();
   await fit('page2');
   await button('Сонар').click();
   await expect(button('Сонар')).toHaveAttribute('aria-pressed','true');
   await expect(table.getByText(recordings[1].file,{exact:true})).toBeVisible();
   await expect(table.getByText(recordings[0].file,{exact:true})).toHaveCount(0);
   if(size===1000) {
    await button('Следующая страница').click();
    await expect(table.getByText(recordings[4].file,{exact:true})).toBeVisible();
   }
   await fit('filtered');
   await link('Обзор').click();
   await button('Кадры').click();
   const chart=page.getByRole('region',{name:'Кадры в записях'});
   await expect(chart.getByRole('listitem')).toHaveCount(size);
   await expect(chart.getByRole('listitem').last().locator('strong')).toHaveText(size===1000?'1 000':'33');
   await fit('frames');
   await button('Время').click();
   await expect(page.getByRole('heading',{name:'Длительность записей'})).toBeVisible();
   await fit('duration');
   await link('Отчёты').click();
   await expect(select).toHaveValue(recordings[0].id);
   assert.deepEqual(failures,[]);
   console.log(JSON.stringify({size,firstCount:size,exports:[recordings.at(-1).id,recordings[0].id],width:320,checks,scrollWidths:measurements,errors:failures}));
   await context.close();
  }
 }
} finally { await browser.close(); }
