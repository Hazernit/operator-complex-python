export type Sensor = 'lidar' | 'sonar';

export interface Recording {
  readonly id: string;
  readonly title: string;
  readonly file: string;
  readonly sensors: readonly Sensor[];
  readonly durationSeconds: number;
  readonly frameCount: number;
}

export const sensorLabels: Record<Sensor, string> = { lidar: 'LiDAR', sonar: 'Сонар' };
