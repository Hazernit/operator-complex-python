import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { App } from '../src/App';
import { loadRecordings, parseRecordings } from '../src/data/recordings';
import fixture from '../src/data/demo-recordings.json';
import type { Recording } from '../src/types/recording';

afterEach(() => {
  cleanup();
  window.history.replaceState(null, '', '/');
  vi.unstubAllGlobals();
});

function goToSection(section: string) {
  window.history.replaceState(null, '', `#${section}`);
  fireEvent(window, new Event('hashchange'));
}

const demo = async () => parseRecordings(fixture);

describe('recordings panel', () => {
  it('renders the bundled catalog, totals and sensor filter', async () => {
    render(<App load={demo} />);
    expect(await screen.findByText('74 с')).toBeTruthy();
    expect(screen.getByText('115')).toBeTruthy();
    goToSection('recordings');
    const table = screen.getByRole('table', { name: 'История записей' });
    expect(within(table).getAllByRole('row')).toHaveLength(3);

    const next = screen.getByRole<HTMLButtonElement>('button', { name: 'Следующая страница' });
    const previous = screen.getByRole<HTMLButtonElement>('button', { name: 'Предыдущая страница' });
    expect(previous.getAttribute('aria-disabled')).toBe('true');
    fireEvent.click(next);
    expect(next.getAttribute('aria-disabled')).toBe('true');
    fireEvent.click(next);
    expect(within(table).getAllByRole('row')).toHaveLength(2);
    expect(within(table).getByText('Смешанный маршрут')).toBeTruthy();
    fireEvent.click(previous);
    expect(within(table).getAllByRole('row')).toHaveLength(3);

    const sonar = screen.getByRole('button', { name: 'Сонар' });
    fireEvent.click(sonar);
    expect(sonar.getAttribute('aria-pressed')).toBe('true');
    expect(within(table).getAllByRole('row')).toHaveLength(3);
    expect(within(table).queryByText('Сканирование помещения')).toBeNull();
    expect(within(table).getByText('Смешанный маршрут')).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Все' }));
    expect(within(table).getAllByRole('row')).toHaveLength(3);
  });

  it('switches the chart to frame counts without modifying the history filter', async () => {
    render(<App load={demo} />);
    await screen.findByRole('region', { name: 'Сводка по каталогу' });
    goToSection('recordings');
    fireEvent.click(screen.getByRole('button', { name: 'Сонар' }));
    goToSection('overview');
    const chart = screen.getByRole('region', { name: 'Длительность записей' });
    const frames = within(chart).getByRole('button', { name: 'Кадры' });
    fireEvent.click(frames);
    expect(frames.getAttribute('aria-pressed')).toBe('true');
    expect(within(chart).getByRole('heading', { name: 'Кадры в записях' })).toBeTruthy();
    goToSection('recordings');
    expect(screen.getByRole('button', { name: 'Сонар' }).getAttribute('aria-pressed')).toBe('true');
  });

  it('shows loading until the catalog resolves', async () => {
    const { promise, resolve } = Promise.withResolvers<readonly Recording[]>();
    render(<App load={() => promise} />);
    expect(screen.getByRole('status').textContent).toContain('Загружаем записи');
    expect(screen.queryByRole('table')).toBeNull();

    await act(async () => { resolve(await demo()); });
    expect(screen.queryByText('Загружаем записи')).toBeNull();
    expect(screen.getByRole('region', { name: 'Сводка по каталогу' })).toBeTruthy();
  });

  it('shows the empty catalog without a table', async () => {
    render(<App load={async () => []} />);
    expect(await screen.findByText('В каталоге пока нет записей')).toBeTruthy();
    expect(screen.queryByRole('table')).toBeNull();
  });

  it('shows the empty filter without changing catalog totals', async () => {
    const [lidar] = await demo();
    render(<App load={async () => [lidar]} />);
    await screen.findByRole('region', { name: 'Сводка по каталогу' });
    goToSection('recordings');
    fireEvent.click(screen.getByRole('button', { name: 'Сонар' }));
    expect(screen.getByRole('status').textContent).toContain('Для выбранного датчика записей нет');
    goToSection('overview');
    expect(within(screen.getByRole('region', { name: 'Сводка по каталогу' })).getByText('41')).toBeTruthy();
  });

  it('shows an understandable error and reloads the catalog on retry', async () => {
    const load = vi.fn<() => Promise<readonly Recording[]>>()
      .mockRejectedValueOnce(new Error('internal details'))
      .mockImplementationOnce(demo);
    render(<App load={load} />);
    expect((await screen.findByRole('alert')).textContent).toContain('Не удалось открыть каталог');
    expect(screen.queryByText('internal details')).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Повторить загрузку' }));
    expect(await screen.findByRole('region', { name: 'Сводка по каталогу' })).toBeTruthy();
    expect(load).toHaveBeenCalledTimes(2);
  });
});

describe('demo catalog format', () => {
  it('fetches the local asset again after an HTTP error', async () => {
    const fetchCatalog = vi.fn<typeof fetch>()
      .mockResolvedValueOnce(new Response(null, { status: 503 }))
      .mockResolvedValueOnce(Response.json(fixture));
    vi.stubGlobal('fetch', fetchCatalog);

    await expect(loadRecordings()).rejects.toThrow('Recording catalog is unavailable');
    await expect(loadRecordings()).resolves.toEqual(fixture.recordings);
    expect(fetchCatalog).toHaveBeenCalledTimes(2);
    expect(fetchCatalog.mock.calls[0]).toEqual(fetchCatalog.mock.calls[1]);
  });

  it('accepts a valid empty catalog and rejects an unknown version', () => {
    expect(parseRecordings({ schemaVersion: 1, recordings: [] })).toEqual([]);
    expect(() => parseRecordings({ schemaVersion: 2, recordings: [] })).toThrow();
  });

  it('rejects duplicate IDs, invalid measurement values and unknown sensors', async () => {
    const [recording] = await demo();
    expect(() => parseRecordings({ schemaVersion: 1, recordings: [recording, recording] })).toThrow();
    for (const change of [{ frameCount: 0 }, { durationSeconds: Infinity }, { sensors: ['camera'] }]) {
      expect(() => parseRecordings({ schemaVersion: 1, recordings: [{ ...recording, ...change }] })).toThrow();
    }
  });
});
