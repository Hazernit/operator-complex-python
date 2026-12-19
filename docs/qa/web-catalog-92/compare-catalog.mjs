// Repeated comparison for #92. The regular five-load profile stays unchanged.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFile, readdir } from 'node:fs/promises';
import { createServer } from 'node:http';
import { createRequire } from 'node:module';
import { platform, arch, release } from 'node:os';
import { extname, join, resolve } from 'node:path';

const roots = process.argv.slice(2).map(dir => resolve(dir));
if (roots.length !== 2) throw Error('Usage: node scripts/compare-catalog.mjs BEFORE_WEB AFTER_WEB');
const { chromium } = createRequire(join(roots[0], 'package.json'))('@playwright/test');
const types = { '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.html': 'text/html' };
const viewport = { width: 1440, height: 900 };
const seriesCount = 6, warmups = 2, measurements = 15;

async function build(root) {
  const dist = join(root, 'dist');
  const files = ['index.html', ...(await readdir(join(dist, 'assets'))).map(name => 'assets/' + name)];
  const assets = new Map(await Promise.all(files.sort().map(async name => ['/' + name, await readFile(join(dist, name))])));
  const catalogs = [...assets.keys()].filter(name => /^\/assets\/demo-recordings-.*\.json$/.test(name));
  assert.equal(catalogs.length, 1, 'Expected one catalog in a clean production build');
  const hash = createHash('sha256');
  for (const [name, data] of assets) hash.update(name).update(data);
  return { assets, catalog: catalogs[0], distHash: hash.digest('hex') };
}

function stats(values) {
  const sorted = [...values].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  const median = sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
  return { median, p95: sorted[Math.ceil(sorted.length * .95) - 1] };
}

function summarize(samples) {
  return Object.fromEntries(Object.keys(samples[0]).map(key => [key, stats(samples.map(row => row[key]))]));
}

const builds = await Promise.all(roots.map(build));
const fixtures = builds.map(({ assets, catalog }) => JSON.parse(assets.get(catalog).toString('utf8')));
assert.deepEqual(fixtures[0], fixtures[1], 'The two inputs must use identical fixtures');
const fixture = fixtures[0];
assert.equal(fixture.recordings.length, 3);
const large = {
  schemaVersion: fixture.schemaVersion,
  recordings: Array.from({ length: 1000 }, (_, i) => ({
    ...fixture.recordings[i % fixture.recordings.length],
    id: 'profile-' + i,
    title: 'Учебная запись ' + (i + 1),
  })),
};

let active, catalogBytes;
const server = createServer((request, response) => {
  const path = request.url === '/' ? '/index.html' : request.url;
  const data = path === active.catalog ? catalogBytes : active.assets.get(path);
  if (!data) return response.writeHead(404).end();
  response.writeHead(200, { 'Content-Type': types[extname(path)], 'Cache-Control': 'no-store' }).end(data);
});

async function runSeries(browser, url, catalog) {
  const context = await browser.newContext({ viewport, serviceWorkers: 'block' });
  try {
    await context.addInitScript(({ size, secondFile }) => {
      const probe = new MutationObserver(() => {
        const select = document.querySelector('.report select');
        if (select?.options.length !== size) return;
        const catalogReadyMs = performance.now();
        probe.disconnect();
        const file = document.querySelector('.report-details dd');
        if (!select.getClientRects().length || select.disabled || file.textContent === secondFile) {
          throw Error('Report selector not visible or no distinguishable change');
        }
        const updated = new MutationObserver(() => {
          if (file.textContent !== secondFile) return;
          const firstReportMs = performance.now();
          updated.disconnect();
          window.catalogSample = { catalogReadyMs, firstReportMs, selectMs: firstReportMs - start };
        });
        updated.observe(file, { subtree: true, childList: true, characterData: true });
        const start = performance.now();
        select.selectedIndex = 1;
        select.dispatchEvent(new Event('change', { bubbles: true }));
      });
      probe.observe(document, { subtree: true, childList: true });
    }, { size: catalog.recordings.length, secondFile: catalog.recordings[1].file });
    const page = await context.newPage();
    const cdp = await context.newCDPSession(page);
    await cdp.send('Network.setCacheDisabled', { cacheDisabled: true });
    const samples = [];
    for (let i = 0; i < warmups + measurements; i++) {
      await page.goto(url, { waitUntil: 'domcontentloaded' });
      await page.waitForFunction(() => window.catalogSample, undefined, { timeout: 5000 });
      const result = await page.evaluate(async () => {
        const button = document.querySelector('.chart .filters button:nth-child(2)');
        const heading = document.querySelector('.chart h2');
        const chartMs = await new Promise((resolve, reject) => {
          const timer = setTimeout(() => reject(Error('Chart did not update')), 3000);
          const observer = new MutationObserver(() => {
            if (heading.textContent !== 'Кадры в записях') return;
            const elapsed = performance.now() - start;
            observer.disconnect();
            clearTimeout(timer);
            resolve(elapsed);
          });
          observer.observe(heading, { subtree: true, childList: true, characterData: true });
          const start = performance.now();
          button.click();
        });
        return { ...window.catalogSample, chartMs };
      });
      if (i >= warmups) samples.push(result);
    }
    return samples;
  } finally {
    await context.close();
  }
}

let browser;
try {
  await new Promise((resolve, reject) => server.once('error', reject).listen(0, '127.0.0.1', resolve));
  const url = 'http://127.0.0.1:' + server.address().port;
  browser = await chromium.launch();
  const series = [], summary = [];
  for (const catalog of [fixture, large]) {
    const size = catalog.recordings.length;
    catalogBytes = Buffer.from(JSON.stringify(catalog));
    for (let round = 0; round < seriesCount; round++) {
      for (const index of round % 2 ? [1, 0] : [0, 1]) {
        active = builds[index];
        const samples = await runSeries(browser, url, catalog);
        series.push({ size, index, round, stats: summarize(samples), samples });
      }
    }
    for (const index of [0, 1]) {
      const all = series.filter(s => s.size === size && s.index === index).flatMap(s => s.samples);
      summary.push({ size, index, count: all.length, stats: summarize(all) });
    }
  }
  console.log(JSON.stringify({
    node: process.version, chromium: browser.version(), os: [platform(), release(), arch()],
    viewport, distHashes: builds.map(b => b.distHash), seriesCount, warmups, measurements, summary, series,
  }, null, 2));
} finally {
  await browser?.close();
  server.close();
}
