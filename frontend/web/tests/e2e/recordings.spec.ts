import { expect, test, type Page } from '@playwright/test';
import demoCatalog from '../../src/data/demo-recordings.json' with { type: 'json' };

const catalogAsset = '**/assets/demo-recordings-*.json';
const history = (page: Page) => page.getByRole('table', { name: 'История записей' });
const next = (page: Page) => page.getByRole('button', { name: 'Следующая страница' });
const previous = (page: Page) => page.getByRole('button', { name: 'Предыдущая страница' });

test('loads the production panel with only local resources', async ({ context, page, baseURL }) => {
  const localOrigin = new URL(baseURL!).origin;
  const externalRequests: string[] = [];
  const pageErrors: string[] = [];
  await context.route('**/*', route => {
    const url = new URL(route.request().url());
    if (url.origin === localOrigin) {
      return route.continue();
    }

    externalRequests.push(url.href);
    return route.abort();
  });
  page.on('pageerror', error => pageErrors.push(error.message));

  const [response] = await Promise.all([
    page.waitForResponse(response => /\/assets\/demo-recordings-[^/]+\.json$/.test(response.url())),
    page.goto('/'),
  ]);
  expect(response.ok()).toBe(true);
  await expect(page.getByRole('heading', { name: 'Учебные записи' })).toBeVisible();
  const totals = page.getByRole('region', { name: 'Сводка по каталогу' });
  await expect(totals.getByText('74 с', { exact: true })).toBeVisible();
  await expect(totals.getByText('115', { exact: true })).toBeVisible();
  await page.getByRole('link', { name: 'История записей', exact: true }).click();
  await expect(history(page).getByRole('row')).toHaveCount(3);
  expect(externalRequests).toEqual([]);
  expect(pageErrors).toEqual([]);
});

test('paginates history, resets to page one on filter and switches chart metrics', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('link', { name: 'История записей', exact: true }).click();
  const table = history(page);
  await expect(table.getByRole('row')).toHaveCount(3);
  await expect(previous(page)).toBeDisabled();
  await next(page).click();
  await expect(next(page)).toBeDisabled();
  await expect(table.getByRole('row')).toHaveCount(2);
  await expect(table.getByRole('rowheader', { name: /Смешанный маршрут/ })).toBeVisible();
  await previous(page).click();
  await next(page).click();

  const sonar = page.getByRole('button', { name: 'Сонар', exact: true });
  await sonar.click();
  await expect(sonar).toHaveAttribute('aria-pressed', 'true');
  await expect(table.getByRole('row')).toHaveCount(3);
  await expect(table.getByRole('rowheader', { name: /Сонарный маршрут/ })).toBeVisible();
  await expect(table.getByRole('rowheader', { name: /Сканирование помещения/ })).toHaveCount(0);

  await page.getByRole('link', { name: 'Обзор', exact: true }).click();
  const chartControls = page.getByRole('group', { name: 'Показатель графика' });
  await chartControls.getByRole('button', { name: 'Кадры' }).click();
  await expect(page.getByRole('heading', { name: 'Кадры в записях' })).toBeVisible();
  await chartControls.getByRole('button', { name: 'Время' }).click();
  await expect(page.getByRole('heading', { name: 'Длительность записей' })).toBeVisible();
  await page.getByRole('link', { name: 'История записей', exact: true }).click();
  await expect(sonar).toHaveAttribute('aria-pressed', 'true');
  await expect(table.getByRole('row')).toHaveCount(3);
});

test('shows loading while the data request is pending', async ({ page }) => {
  const deferred = Promise.withResolvers<void>();
  await page.route(catalogAsset, async route => {
    await deferred.promise;
    await route.fulfill({ json: demoCatalog });
  });

  try {
    await page.goto('/#recordings', { waitUntil: 'domcontentloaded' });
    await expect(page.getByRole('heading', { name: 'Загружаем записи' })).toBeVisible();
    await expect(history(page)).toHaveCount(0);
  } finally {
    deferred.resolve();
  }
  await expect(history(page)).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Загружаем записи' })).toHaveCount(0);
});

test('shows an empty state for a valid empty catalog', async ({ page }) => {
  await page.route(catalogAsset, route => route.fulfill({ json: { schemaVersion: 1, recordings: [] } }));
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'В каталоге пока нет записей' })).toBeVisible();
  await expect(history(page)).toHaveCount(0);
});

test('shows an empty filter result without losing the source list', async ({ page }) => {
  await page.route(catalogAsset, route => route.fulfill({
    json: { schemaVersion: 1, recordings: demoCatalog.recordings.filter(recording => recording.id === 'lidar-room') },
  }));
  await page.goto('/#recordings');
  await page.getByRole('button', { name: 'Сонар', exact: true }).click();
  await expect(page.getByRole('status')).toHaveText('Для выбранного датчика записей нет.');
  await page.getByRole('button', { name: 'Все', exact: true }).click();
  await expect(history(page).getByRole('row')).toHaveCount(2);
});

test('retries the local JSON after HTTP failure without reloading the document', async ({ page }) => {
  let assetAttempts = 0;
  let documentRequests = 0;
  page.on('request', request => {
    if (request.resourceType() === 'document') documentRequests++;
  });
  await page.route(catalogAsset, route => {
    assetAttempts++;
    return assetAttempts === 1
      ? route.fulfill({ status: 503, body: 'Internal example details' })
      : route.fulfill({ json: demoCatalog });
  });
  await page.goto('/#recordings');
  await expect(page.getByRole('alert')).toContainText('Не удалось открыть каталог');
  await expect(page.getByText('Internal example details')).toHaveCount(0);
  await page.getByRole('button', { name: 'Повторить загрузку' }).click();
  await expect(history(page)).toBeVisible();
  await expect(page.getByRole('alert')).toHaveCount(0);
  expect(assetAttempts).toBe(2);
  expect(documentRequests).toBe(1);
});

test('reports an incompatible JSON schema', async ({ page }) => {
  await page.route(catalogAsset, route => route.fulfill({ json: { schemaVersion: 99, recordings: [] } }));
  await page.goto('/#recordings');
  await expect(page.getByRole('alert')).toContainText('Не удалось открыть каталог');
  await expect(history(page)).toHaveCount(0);
  await expect(page.getByText('В каталоге пока нет записей')).toHaveCount(0);
});

// A 320px window can reserve another 15px for a native vertical scrollbar.
// At 125% zoom a 320px window has 256 CSS pixels.
for (const width of [256, 305, 320, 390]) {
  test(`keeps the whole history table visible at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 844 });
    await page.goto('/#recordings');
    await expect(history(page)).toBeVisible();
    const region = page.getByRole('region', { name: 'Таблица учебных записей' });
    expect(await region.evaluate(element => element.scrollWidth)).toBe(await region.evaluate(element => element.clientWidth));
    expect(await page.evaluate(() => window.innerWidth)).toBe(width);
    const { scrollWidth, clientWidth } = await page.evaluate(() => {
      const root = document.documentElement;
      return { scrollWidth: root.scrollWidth, clientWidth: root.clientWidth };
    });
    expect(scrollWidth).toBe(clientWidth);
    await expect(history(page).getByRole('columnheader', { name: 'Кадры' })).toBeVisible();
  });
}
