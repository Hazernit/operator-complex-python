import catalogUrl from './demo-recordings.json?url&no-inline';
import type { Recording, RecordingAudit, Sensor } from '../types/recording';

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
    && isText(value.id) && /^[a-z0-9][a-z0-9_-]{0,63}$/.test(value.id)
    && isText(value.title) && Array.from(value.title).length <= 160
    && isText(value.file) && /^[A-Za-z0-9_-]{1,100}\.txt$/.test(value.file)
    && Array.isArray(value.sensors)
    && value.sensors.length > 0
    && value.sensors.every(isSensor)
    && new Set(value.sensors).size === value.sensors.length
    && typeof value.durationSeconds === 'number'
    && Number.isFinite(value.durationSeconds)
    && value.durationSeconds >= 0 && value.durationSeconds <= 86400
    && typeof value.frameCount === 'number'
    && Number.isSafeInteger(value.frameCount)
    && value.frameCount > 0 && value.frameCount <= 1_000_000;
}

export function parseAudit(value: unknown): RecordingAudit {
  if (!isObject(value) || value.schemaVersion !== 1 ||
    (value.storage !== 'mcap' && value.storage !== 'sqlite3') ||
    !isText(value.sha256) || !/^[a-f0-9]{64}$/.test(value.sha256) || Object.keys(value).length !== 8) {
    throw new Error('Invalid recording audit');
  }
  const counts = [value.readMessages, value.metadataMessages, value.topicMessages, value.fileMessages];
  if (!counts.every(n => typeof n === 'number' && Number.isSafeInteger(n) && n >= 0)
    || value.consistent !== counts.every(n => n === value.readMessages)) {
    throw new Error('Invalid recording counters');
  }
  return value as unknown as RecordingAudit;
}

export function parseCatalog(value: unknown) {
  if (!isObject(value) || value.schemaVersion !== 1
    || !Array.isArray(value.recordings) || !value.recordings.every(isRecording)) {
    throw new Error('Invalid recording catalog');
  }

  const recordings: Recording[] = value.recordings;
  if (new Set(recordings.map(recording => recording.id)).size !== recordings.length) {
    throw new Error('Duplicate recording ID');
  }

  if (value.audits != null && (!Array.isArray(value.audits) || value.audits.length > 32)) {
    throw new Error('Invalid recording audits');
  }
  const audits: readonly RecordingAudit[] = Array.isArray(value.audits) ? value.audits.map(parseAudit) : [];
  return { recordings, audits };
}

export function parseRecordings(value: unknown): readonly Recording[] {
  return parseCatalog(value).recordings;
}

export async function loadCatalog() {
  const response = await fetch(catalogUrl, { cache: 'no-store', credentials: 'same-origin' });
  if (!response.ok) {
    throw new Error('Recording catalog is unavailable');
  }

  return parseCatalog(await response.json());
}

export async function loadRecordings(): Promise<readonly Recording[]> {
  return (await loadCatalog()).recordings;
}
