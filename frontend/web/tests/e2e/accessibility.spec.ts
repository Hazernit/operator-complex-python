import { expect, test, type Locator } from '@playwright/test';

function luminance(color: string): number {
  const match = /^rgb\((\d+), (\d+), (\d+)\)$/.exec(color);
  if (!match) throw new Error(`Expected an opaque RGB color, got ${color}`);
  const [red, green, blue] = match.slice(1).map(channel => {
    const srgb = Number(channel) / 255;
    return srgb <= 0.04045 ? srgb / 12.92 : ((srgb + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * red + 0.7152 * green + 0.0722 * blue;
}

function contrast(first: string, second: string): number {
  const a = luminance(first);
  const b = luminance(second);
  return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
}

async function controlColors(control: Locator) {
  return control.evaluate(element => {
    const computed = getComputedStyle(element);
    let background = '';
    for (let parent = element.parentElement; parent; parent = parent.parentElement) {
      background = getComputedStyle(parent).backgroundColor;
      if (background !== 'rgba(0, 0, 0, 0)') break;
    }
    return {
      ink: computed.color,
      fill: computed.backgroundColor,
      border: computed.borderTopColor,
      outline: computed.outlineColor,
      adjacent: background,
    };
  });
}

test('skips repeated navigation and takes keyboard focus to a named section', async ({ page }) => {
  await page.goto('/');
  const reportLink = page.getByRole('link', { name: 'Отчёты' });
  await expect(reportLink).toBeVisible();

  await page.keyboard.press('Tab');
  await expect(page.getByRole('link', { name: 'К содержимому' })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('main')).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(page.getByRole('button', { name: 'Время', exact: true })).toBeFocused();

  await reportLink.focus();
  await page.keyboard.press('Enter');
  await expect(reportLink).toHaveAttribute('aria-current', 'location');
  await expect(page.getByRole('main', { name: 'Отчёты' })).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(page.getByRole('combobox', { name: 'Учебная запись' })).toBeFocused();

  await page.goBack();
  await expect(page.getByRole('link', { name: 'Обзор' })).toHaveAttribute('aria-current', 'location');
  await expect(page.getByRole('main', { name: 'Учебные записи' })).toBeFocused();
});

test('sets focus on the first setting and restores it after Escape', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/');
  const open = page.getByRole('button', { name: 'Настройки', exact: true });
  await open.focus();
  await page.keyboard.press('Enter');
  const dialog = page.getByRole('dialog', { name: 'Настройки панели' });
  const firstSetting = dialog.getByRole('combobox', { name: 'Записей на странице' });
  await expect(firstSetting).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(dialog.getByRole('combobox', { name: 'График при открытии' })).toBeFocused();
  await page.keyboard.press('Shift+Tab');
  await expect(firstSetting).toBeFocused();
  await expect(firstSetting).toHaveCSS('outline-style', 'solid');
  await page.keyboard.press('Escape');
  await expect(dialog).toHaveCount(0);
  await expect(open).toBeFocused();
});

test('keeps focus on a pagination button after reaching the final page', async ({ page }) => {
  await page.goto('/#recordings');
  const next = page.getByRole('button', { name: 'Следующая страница' });
  const previous = page.getByRole('button', { name: 'Предыдущая страница' });
  await expect(next).toBeEnabled();
  await next.focus();
  await page.keyboard.press('Enter');
  await expect(next).toBeDisabled();
  await expect(next).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.getByText('Записи 3–3 из 3')).toBeVisible();
  await page.keyboard.press('Shift+Tab');
  await expect(previous).toBeFocused();
  await page.keyboard.press('Space');
  await expect(page.getByText('Записи 1–2 из 3')).toBeVisible();
});

test('keeps text and control boundaries legible in the shared palette', async ({ page }) => {
  await page.goto('/#recordings');
  const controls = [
    page.getByRole('button', { name: 'Настройки', exact: true }),
    page.getByRole('button', { name: 'Все', exact: true }),
    page.getByRole('button', { name: 'Следующая страница' }),
  ];
  const reportControls = [
    page.getByRole('button', { name: 'Скачать JSON' }),
    page.getByRole('combobox', { name: 'Учебная запись' }),
  ];
  for (const [section, controlsInSection] of [
    ['История записей', controls],
    ['Отчёты', reportControls],
  ] as const) {
    const link = page.getByRole('link', { name: section, exact: true });
    await link.focus();
    await page.keyboard.press('Enter');
    await expect(link).toHaveAttribute('aria-current', 'location');
    for (const control of controlsInSection) {
      await control.focus();
      const { ink, fill, border, outline, adjacent } = await controlColors(control);
      expect(contrast(ink, fill)).toBeGreaterThanOrEqual(4.5);
      expect(contrast(border, adjacent)).toBeGreaterThanOrEqual(3);
      await expect(control).toHaveCSS('outline-width', '2px');
      expect(contrast(outline, adjacent)).toBeGreaterThanOrEqual(3);
    }
  }
});

test('marks the active filter with an underline in forced colors', async ({ page }) => {
  await page.emulateMedia({ forcedColors: 'active' });
  await page.goto('/#recordings');
  const lidar = page.getByRole('button', { name: 'LiDAR', exact: true });
  await lidar.focus();
  await page.keyboard.press('Space');
  await expect(lidar).toHaveAttribute('aria-pressed', 'true');
  await expect(lidar).toHaveCSS('text-decoration-line', 'underline');
  await expect(lidar).toHaveCSS('outline-style', 'solid');
});
