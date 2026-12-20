'use strict';
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
const { pathToFileURL } = require('node:url');

const url = pathToFileURL(path.resolve(__dirname, '../../route-review.html')).href;
const media = path.resolve(__dirname, '../../../../presentations/research/media');
const layers = ['plan', 'actual', 'change', 'pred', 'band', 'diff', 'occupied', 'unknown', 'forbid', 'pin', 'cause'];
const cases = {
  segment: { absent: [], target: 'Путь перекрыт', reason: 'Преграда между 2 и 3' },
  target: { absent: ['change'], target: 'Недоступна', reason: 'Точка 3 занята' },
  lost: { absent: ['change', 'pred', 'band', 'occupied'], target: 'Нет подтверждения', reason: 'Потеря датчика' }
};
const platforms = { ground: 'НРТК · земля', air: 'БПЛА · воздух', water: 'БЭК · вода' };

async function select(page, model, conflict) {
  await page.selectOption('#model', model);
  await page.selectOption('#case', conflict);
}

// Check the rendered nodes in both views. SVG horizontal paths can have zero height.
async function visibleLayers(page) {
  return page.evaluate(() => {
    const visible = selector => [...new Set([...document.querySelectorAll(selector + ' [data-layer]')]
      .filter(node => node.checkVisibility({ opacityProperty: true, visibilityProperty: true })
        && (node.getBoundingClientRect().width || node.getBoundingClientRect().height))
      .map(node => node.dataset.layer))].sort();
    return { map: visible('.map'), profile: visible('.profile') };
  });
}
function expectedLayers(model, conflict, shown) {
  const profile = ['plan', 'actual', 'pred', 'band', 'occupied', 'pin'];
  if (conflict === 'lost') profile.push('unknown');
  return {
    map: [...shown].sort(),
    profile: model === 'air' ? shown.filter(name => profile.includes(name)).sort() : []
  };
}
async function space(page, locator) {
  await locator.focus();
  assert(await locator.evaluate(node => node.matches(':focus')));
  await page.keyboard.press('Space');
}
async function checkLayout(page) {
  let checks = 0;
  for (const [width, height] of [[1440,900], [1280,800], [1920,1080], [1100,720],
    [1024,640], [390,844], [320,640]]) {
    await page.setViewportSize({ width, height });
    for (const model of Object.keys(platforms)) {
      for (const conflict of Object.keys(cases)) {
        await select(page, model, conflict);
        const stats = await page.evaluate(() => {
          const fixed = '.workspace,.tools,.layers,.layerlist label,select,.inspector,.alert,.presets,footer,.events';
          const overflow = [...document.querySelectorAll(fixed)]
            .filter(node => node.scrollWidth > node.clientWidth + 1)
            .map(node => node.className || node.tagName);
          return { width: document.documentElement.scrollWidth,
            height: document.documentElement.scrollHeight, overflow };
        });
        const context = JSON.stringify({ width, height, model, conflict, stats });
        assert(stats.width <= width, context);
        assert.deepEqual(stats.overflow, [], context);
        if (width >= 1280 && model !== 'air') assert(stats.height <= height, context);
        checks++;
      }
    }
  }
  await page.setViewportSize({ width: 1440, height: 900 });
  return checks;
}

async function checkScene(page, model, conflict) {
  const { absent, target, reason } = cases[conflict];
  const available = layers.filter(name => !absent.includes(name));
  await select(page, model, conflict);
  const text = selector => page.locator(selector).textContent();
  const box = name => page.locator('input[value="' + name + '"]');
  assert.equal(await text('#platform'), platforms[model]);
  assert.equal(await text('#origin'), 'Синтетическая запись');
  assert.equal(await text('#target'), target);
  assert.equal(await text('#reason'), reason);
  assert.equal(await page.locator('.targets .good').count(), 2);
  assert.equal(await text('.readout div:first-child strong'), '2 из 4');
  assert.equal(await page.locator('.section').isVisible(), model === 'air');
  assert.equal(await page.locator('#noHypotheses').isDisabled(), conflict === 'lost');
  assert.equal(await page.locator('input:disabled:checked').count(), 0);
  assert.deepEqual(await page.locator('input:disabled').evaluateAll(nodes => nodes.map(n => n.value)), absent);
  assert.deepEqual(await page.locator('input:checked').evaluateAll(nodes => nodes.map(n => n.value)), available);
  assert.deepEqual(await visibleLayers(page), expectedLayers(model, conflict, available));
  if (conflict === 'lost') {
    assert.equal(await text('#quality'), 'Устарели');
    assert.match(await text('#forecastInfo'), /Прогноз недоступен/);
    assert.match(await text('#mapdesc'), /Последний замер устарел/);
    assert.doesNotMatch(await text('#mapdesc'), /Эскиз|диапазон/);
    assert.match(await text('#profileDesc'), /Текущая высота неизвестна/);
    assert.doesNotMatch(await text('#profileDesc'), /18 м|прогноз/);
  } else {
    assert.match(await text('#forecastInfo'), /00:00:15 на 2 с.*вручную.*условный/);
    assert.match(await text('#profileDesc'), /18 м/);
  }
  const alert = await text('.alert');
  for (const name of available) {
    await space(page, box(name));
    const remaining = available.filter(item => item !== name);
    assert.deepEqual(await visibleLayers(page), expectedLayers(model, conflict, remaining), name);
    assert.equal(await text('.alert'), alert);
    await page.keyboard.press('Space');
    assert.deepEqual(await visibleLayers(page), expectedLayers(model, conflict, available), name);
  }
  if (conflict !== 'lost') {
    await space(page, page.locator('#noHypotheses'));
    const remaining = available.filter(name => !['change', 'pred', 'band'].includes(name));
    assert.deepEqual(await visibleLayers(page), expectedLayers(model, conflict, remaining));
    assert.doesNotMatch(await text('#mapdesc'), /Эскиз|диапазон/);
  }
  for (const name of available) if (await box(name).isChecked()) await space(page, box(name));
  assert.deepEqual(await visibleLayers(page), { map: [], profile: [] });
  assert.match(await text('#layerNote'), /^Видно 0 из/);
  assert.match(await text('#mapdesc'), /Все слои скрыты/);
  assert.match(await text('#profileDesc'), /Все слои профиля скрыты/);
  assert.equal(await text('.alert'), alert);
  assert.equal(await text('#target'), target);
  assert.match(await text('.rule'), /Запрет действует на всех высотах/);
  assert(await page.locator('.rule').isVisible());
  assert.equal(await page.locator('.targets .good:visible').count(), 2);
  await space(page, page.locator('#showAll'));
  assert.deepEqual(await visibleLayers(page), expectedLayers(model, conflict, available));
  return available.length;
}

async function checkProfile(page) {
  await select(page, 'air', 'segment');
  const summary = page.locator('summary');
  await space(page, summary);
  assert.equal(await page.locator('.profile').isVisible(), false);
  assert.equal((await visibleLayers(page)).map.length, 11);
  await page.keyboard.press('Enter');
  assert(await page.locator('.profile').isVisible());
  await space(page, page.locator('input[value="pred"]'));
  await select(page, 'air', 'lost');
  await space(page, page.locator('#showAll'));
  await select(page, 'air', 'segment');
  assert.deepEqual(await visibleLayers(page), expectedLayers('air', 'segment', layers.filter(n => n !== 'pred')));
  await space(page, page.locator('#showAll'));
  const dimensions = await page.evaluate(() => {
    const node = selector => document.querySelector(selector);
    const numbers = selector => node(selector).getAttribute('d').match(/[\d.]+/g).map(Number);
    const [x1, y1, x2, y2, x3] = numbers('.map .planned');
    const [x, yPlan, ySample] = numbers('.map [data-layer="diff"] path');
    const sample = node('.map [data-layer="actual"] circle:nth-of-type(3)');
    const height = y => (100 - y) * 24 / 90;
    return {
      pointOnPlan: y1 + (y2 - y1) * (x - x1) / (x2 - x1) === yPlan,
      pointOnTrack: sample.cx.baseVal.value === x && sample.cy.baseVal.value === ySample,
      deviation: Math.abs(ySample - yPlan) / 8, length: (x3 - x2) / 8,
      planZ: height(numbers('.profile .planned')[1]),
      obstacleZ: height(node('.profile rect.onSegment').y.baseVal.value)
    };
  });
  assert.deepEqual(dimensions, { pointOnPlan: true, pointOnTrack: true,
    deviation: 3.5, length: 46.25, planZ: 12, obstacleZ: 18 });
  assert.equal(await page.locator('#metric').textContent(), '3,5 м');
  assert.match(await page.locator('.profile').textContent(), /46,25 м/);
}

async function screenshots(page) {
  for (const [name, model, conflict] of [['ground','ground','segment'], ['air','air','segment'],
    ['water','water','target'], ['lost','ground','lost']]) {
    await select(page, model, conflict);
    await page.locator('header').click();
    await page.screenshot({ path: path.join(media, 'route-' + name + '.png'), fullPage: true });
  }
}

(async () => {
  const browser = await chromium.launch({ headless: true, executablePath: process.env.CHROME_BIN });
  try {
    const page = await browser.newPage({ offline: true });
    const requests = [], errors = [];
    page.on('pageerror', error => errors.push(error.message));
    page.on('request', request => requests.push(request.url()));
    await page.goto(url);
    const layoutChecks = await checkLayout(page);
    let layerPairs = 0;
    for (const model of Object.keys(platforms)) {
      for (const conflict of Object.keys(cases)) layerPairs += await checkScene(page, model, conflict);
    }
    await checkProfile(page);
    if (process.argv.includes('--screenshots')) await screenshots(page);
    assert.deepEqual(requests, [url]);
    assert.deepEqual(errors, []);
    console.log({ layoutChecks, layerPairs, externalRequests: requests.length - 1, errors, version: browser.version() });
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
