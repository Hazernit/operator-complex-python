import { createServer } from 'node:http';
import { readFile, readdir } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const web = resolve(process.argv[2] ?? fileURLToPath(new URL('..', import.meta.url)));
const { chromium } = createRequire(join(web, 'package.json'))('@playwright/test');
const dist = join(web, 'dist');
const files = await readdir(join(dist, 'assets'));
const assets = new Map(await Promise.all(files.map(async file => [
  '/assets/' + file, await readFile(join(dist, 'assets', file)),
])));
const index = await readFile(join(dist, 'index.html'));
const catalogPath = files.find(file => /^demo-recordings-.*\.json$/.test(file));
const fixture = JSON.parse(assets.get('/assets/' + catalogPath).toString('utf8'));
const mime = { '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json' };

let catalog = fixture;
const server = createServer((request, response) => {
  const path = new URL(request.url, 'http://127.0.0.1').pathname;
  if (path === '/') {
    response.setHeader('content-type', 'text/html');
    return response.end(index);
  }
  if (!assets.has(path)) {
    response.writeHead(404);
    return response.end();
  }
  response.setHeader('content-type', mime[path.slice(path.lastIndexOf('.'))] ?? 'application/octet-stream');
  return response.end(path === '/assets/' + catalogPath ? JSON.stringify(catalog) : assets.get(path));
});
await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));

const median = values => [...values].sort((a, b) => a - b)[Math.floor(values.length / 2)];
const round = value => Number(value.toFixed(2));
const batchSize = 12;
const scenarios = {
  filter: ['.records button', '[aria-label="Фильтр по датчику"] button', [1, 0], 'recordings'],
  reportNav: ['.navigation a[href="#reports"]', '.navigation a[href="#reports"], .navigation a[href="#overview"]', [1, 0], 'overview'],
  reportSelect: ['.report select', '.report select', [], 'reports'],
  chart: ['.chart-list li', '[aria-label="Показатель графика"] button', [1, 0], 'overview'],
};

async function exercise(page, scenario, count) {
  const [ready, selector, states] = scenario;
  await page.waitForSelector(ready, { state: 'visible' });
  await page.evaluate(async ({ selector, states, count }) => {
    const controls = Array.from(document.querySelectorAll(selector));
    for (let i = 0; i < count; i++) {
      if (states.length) {
        controls[states[i % 2]].click();
      } else {
        const select = controls[0];
        select.selectedIndex = i % 2 === 0 ? select.options.length - 1 : 0;
        select.dispatchEvent(new Event('change', { bubbles: true }));
      }
      await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    }
  }, { selector, states, count });
}

let browser;
try {
  browser = await chromium.launch();
  const result = {};
  const url = 'http://127.0.0.1:' + server.address().port;
  for (const size of [fixture.recordings.length, 1000]) {
    catalog = size === fixture.recordings.length ? fixture : {
      schemaVersion: fixture.schemaVersion,
      recordings: Array.from({ length: size }, (_, i) => ({
        ...fixture.recordings[i % fixture.recordings.length],
        id: 'profile-' + i,
        title: 'Учебная запись ' + (i + 1),
      })),
    };
    const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    await context.addInitScript(() => {
      const observer = new MutationObserver(() => {
        if (document.querySelector('.report select option')) {
          performance.mark('catalog-ready');
          observer.disconnect();
        }
      });
      observer.observe(document, { subtree: true, childList: true });
    });
    const page = await context.newPage();
    const cdp = await context.newCDPSession(page);
    await cdp.send('Performance.enable');
    await cdp.send('Network.setCacheDisabled', { cacheDisabled: true });
    const metric = async () => Object.fromEntries(
      (await cdp.send('Performance.getMetrics')).metrics.map(({ name, value }) => [name, value]),
    );
    const load = [];
    for (let i = 0; i < 7; i++) {
      await page.goto(url);
      await page.waitForFunction(() => performance.getEntriesByName('catalog-ready').length > 0);
      if (i > 1) load.push(await page.evaluate(() => performance.getEntriesByName('catalog-ready')[0].startTime));
    }
    const interactions = {};
    for (const [name, scenario] of Object.entries(scenarios)) {
      const [, , , section] = scenario;
      await page.goto(url + '/#' + section);
      await exercise(page, scenario, 6);
      const batches = [];
      for (let batch = 0; batch < 3; batch++) {
        const before = await metric();
        await exercise(page, scenario, batchSize);
        const after = await metric();
        batches.push(['ScriptDuration', 'TaskDuration', 'LayoutDuration'].map(key =>
          (after[key] - before[key]) * 1000 / batchSize,
        ));
      }
      interactions[name] = {
        scriptMs: round(median(batches.map(batch => batch[0]))),
        taskMs: round(median(batches.map(batch => batch[1]))),
        layoutMs: round(median(batches.map(batch => batch[2]))),
      };
    }
    result[size] = { catalogReadyMs: round(median(load)), interactions };
    await context.close();
  }
  process.stdout.write(JSON.stringify({ chromium: browser.version(), result }, null, 2) + '\n');
} finally {
  await browser?.close();
  server.close();
}
