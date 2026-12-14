export type ChartMetric = 'duration' | 'frames';
export type HistoryPageSize = 2 | 5 | 10;

export interface Preferences {
  readonly chartMetric: ChartMetric;
  readonly historyPageSize: HistoryPageSize;
}

export const preferencesKey = 'operator-complex.web.preferences.v1';
export const defaultPreferences: Preferences = { chartMetric: 'duration', historyPageSize: 2 };

type PreferencesStorage = Pick<Storage, 'getItem' | 'setItem'>;

function chartMetric(value: unknown): ChartMetric {
  return value === 'frames' ? value : 'duration';
}

export function parsePageSize(value: unknown): HistoryPageSize {
  return value === 5 || value === 10 ? value : 2;
}

export function readPreferences(storage?: PreferencesStorage): Preferences {
  try {
    const raw = (storage ?? window.localStorage).getItem(preferencesKey);
    if (!raw) return defaultPreferences;

    const value: unknown = JSON.parse(raw);
    if (!value || typeof value !== 'object' || !('schemaVersion' in value) || value.schemaVersion !== 1) {
      return defaultPreferences;
    }

    return {
      chartMetric: chartMetric('chartMetric' in value ? value.chartMetric : undefined),
      historyPageSize: parsePageSize('historyPageSize' in value ? value.historyPageSize : undefined),
    };
  } catch {
    return defaultPreferences;
  }
}

export function savePreferences(preferences: Preferences, storage?: PreferencesStorage): boolean {
  try {
    (storage ?? window.localStorage).setItem(preferencesKey, JSON.stringify({
      schemaVersion: 1,
      chartMetric: chartMetric(preferences.chartMetric),
      historyPageSize: parsePageSize(preferences.historyPageSize),
    }));
    return true;
  } catch {
    return false;
  }
}
