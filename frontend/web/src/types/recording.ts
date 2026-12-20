export type Sensor = 'lidar' | 'sonar';

export interface RecordingAudit {
  readonly schemaVersion: 1;
  readonly storage: 'mcap' | 'sqlite3';
  readonly sha256: string;
  readonly readMessages: number;
  readonly metadataMessages: number;
  readonly topicMessages: number;
  readonly fileMessages: number;
  readonly consistent: boolean;
}

export interface Recording {
  readonly id: string;
  readonly title: string;
  readonly file: string;
  readonly sensors: readonly Sensor[];
  readonly durationSeconds: number;
  readonly frameCount: number;
}

export const sensorLabels: Record<Sensor, string> = { lidar: 'LiDAR', sonar: 'Сонар' };
