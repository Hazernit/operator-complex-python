import { describe, expect, it, vi } from 'vitest';
import { defaultPreferences, preferencesKey, readPreferences, savePreferences } from '../src/data/preferences';
import { buildRecordingReport, createReportBlob, reportFilename } from '../src/data/reports';
import type { Recording } from '../src/types/recording';

const recording: Recording = {
  id: 'mixed-route',
  title: 'Смешанный маршрут',
  file: 'mixed-route.txt',
  sensors: ['lidar', 'sonar'],
  durationSeconds: 24,
  frameCount: 33,
};

describe('recording report draft format', () => {
  it('creates a separate, UTF-8 snapshot of the chosen recording metadata', async () => {
    const report = buildRecordingReport(recording);
    expect(report.recording.sensors).not.toBe(recording.sensors);
    const file = createReportBlob(report);
    expect(file.type).toBe('application/json;charset=utf-8');
    expect(JSON.parse(await file.text())).toEqual({
      schemaVersion: 1,
      source: 'training-fixtures',
      recording,
    });
    expect(reportFilename(report)).toBe('report-mixed-route.json');
  });

  it('keeps path punctuation out of the filename', () => {
    expect(reportFilename(buildRecordingReport({ ...recording, id: '../../A/Report' }))).toBe('report-a-report.json');
    expect(reportFilename(buildRecordingReport({ ...recording, id: '☺' }))).toBe('report-recording.json');
  });
});

describe('panel preferences', () => {
  it('restores a saved versioned value and writes only the supported fields', () => {
    const storage = {
      getItem: vi.fn(() => JSON.stringify({ schemaVersion: 1, chartMetric: 'frames', historyPageSize: 5, extra: true })),
      setItem: vi.fn(),
    };
    expect(readPreferences(storage)).toEqual({ chartMetric: 'frames', historyPageSize: 5 });
    expect(savePreferences({ chartMetric: 'frames', historyPageSize: 10 }, storage)).toBe(true);
    expect(storage.setItem).toHaveBeenCalledWith(
      preferencesKey, JSON.stringify({ schemaVersion: 1, chartMetric: 'frames', historyPageSize: 10 }),
    );
  });

  it.each([
    null,
    '{broken',
    '{"schemaVersion":2,"chartMetric":"frames","historyPageSize":5}',
    '{"schemaVersion":1,"chartMetric":"unknown","historyPageSize":999}',
  ])('falls back to defaults for invalid preferences %s', raw => {
    expect(readPreferences({ getItem: () => raw, setItem: vi.fn() })).toEqual(defaultPreferences);
  });

  it('handles unavailable storage', () => {
    const unavailable = () => { throw new Error('denied'); };
    const storage = { getItem: unavailable, setItem: unavailable };
    expect(readPreferences(storage)).toEqual(defaultPreferences);
    expect(savePreferences(defaultPreferences, storage)).toBe(false);
  });
});
