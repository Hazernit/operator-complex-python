import { expect, test } from '@playwright/test';

test('displays audit discrepancies offline and rejects a forged status', async ({ page, context }) => {
  await page.setViewportSize({ width: 320, height: 720 });
  await page.goto('/#reports');
  const audit = page.getByRole('region', { name: 'Сверка сообщений rosbag2' });
  await expect(audit).toBeVisible();
  await expect(audit.getByRole('button', { name: 'Открыть отчёт…' })).toBeVisible();
  await expect(audit.locator('.settings-button,.export-button')).toHaveCount(0);
  await context.setOffline(true);
  const input = audit.locator('input');
  const report = { schemaVersion: 1, storage: 'mcap', sha256: 'f'.repeat(64), consistent: false,
    readMessages: 420, metadataMessages: 420, topicMessages: 420, fileMessages: 840 };
  const upload = (consistent: boolean) => input.setInputFiles({
    name: 'counts.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify({ ...report, consistent })),
  });
  await upload(false);
  await expect(audit.getByText('MCAP · Расхождение счётчиков')).toBeVisible();
  await expect(audit.getByText('420', { exact: true })).toHaveCount(3);
  await expect(audit.getByText('840', { exact: true })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
  await upload(true);
  await expect(audit.getByRole('alert')).toContainText('Проверьте счётчики');
  await expect(audit.getByText('840', { exact: true })).toHaveCount(0);
});
