import type { Recording } from '../types/recording';

export interface RecordingReport {
  readonly schemaVersion: 1;
  readonly source: 'training-fixtures';
  readonly recording: Recording;
}

export function buildRecordingReport(recording: Recording): RecordingReport {
  return {
    schemaVersion: 1,
    source: 'training-fixtures',
    recording: {
      id: recording.id,
      title: recording.title,
      file: recording.file,
      sensors: [...recording.sensors],
      durationSeconds: recording.durationSeconds,
      frameCount: recording.frameCount,
    },
  };
}

export function reportFilename(report: RecordingReport): string {
  const id = report.recording.id.toLowerCase().replace(/[^a-z0-9-]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 60);
  return `report-${id || 'recording'}.json`;
}

export function createReportBlob(report: RecordingReport): Blob {
  return new Blob([JSON.stringify(report, null, 2) + '\n'], { type: 'application/json;charset=utf-8' });
}

export function downloadReport(report: RecordingReport): void {
  const link = document.createElement('a');
  const url = URL.createObjectURL(createReportBlob(report));
  try {
    link.href = url;
    link.download = reportFilename(report);
    link.hidden = true;
    document.body.append(link);
    link.click();
  } finally {
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 0);
  }
}
