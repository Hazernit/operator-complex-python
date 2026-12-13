import catalogUrl from './demo-recordings.json?url&no-inline';
import type { Recording, Sensor } from '../types/recording';

type JsonObject = Record<string, unknown>;

function isObject(value: unknown): value is JsonObject {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function isText(value: unknown): value is string {
  return typeof value === 'string' && value.trim().length > 0;
}

function isSensor(value: unknown): value is Sensor {
  return value === 'lidar' || value === 'sonar';
}

function isRecording(value: unknown): value is Recording {
  return isObject(value)
    && isText(value.id)
    && isText(value.title)
    && isText(value.file)
    && Array.isArray(value.sensors)
    && value.sensors.length > 0
    && value.sensors.every(isSensor)
    && new Set(value.sensors).size === value.sensors.length
    && typeof value.durationSeconds === 'number'
    && Number.isFinite(value.durationSeconds)
    && value.durationSeconds >= 0
    && typeof value.frameCount === 'number'
    && Number.isSafeInteger(value.frameCount)
    && value.frameCount > 0;
}

export function parseRecordings(value: unknown): readonly Recording[] {
  if (!isObject(value) || value.schemaVersion !== 1
    || !Array.isArray(value.recordings) || !value.recordings.every(isRecording)) {
    throw new Error('Invalid recording catalog');
  }

  const recordings: Recording[] = value.recordings;
  if (new Set(recordings.map(recording => recording.id)).size !== recordings.length) {
    throw new Error('Duplicate recording ID');
  }

  return recordings;
}

export async function loadRecordings(): Promise<readonly Recording[]> {
  const response = await fetch(catalogUrl, { cache: 'no-store', credentials: 'same-origin' });
  if (!response.ok) {
    throw new Error('Recording catalog is unavailable');
  }

  return parseRecordings(await response.json());
}
