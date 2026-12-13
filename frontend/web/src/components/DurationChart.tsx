import { ChartNoAxesColumn, Layers3, Radar, Waves } from 'lucide-react';
import { formatDuration } from '../data/format';
import type { Recording } from '../types/recording';

export function RecordingIcon({ recording, size = 20 }: { recording: Recording; size?: number }) {
  const Icon = recording.sensors.length > 1 ? Layers3 : recording.sensors[0] === 'lidar' ? Radar : Waves;
  return <Icon size={size} aria-hidden="true" />;
}

export function DurationChart({ recordings }: { recordings: readonly Recording[] }) {
  const maxDuration = Math.max(...recordings.map(recording => recording.durationSeconds), 1);
  const step = Math.max(1, Math.ceil(maxDuration / 3));
  const scale = step * 3;

  return (
    <section className="card chart" aria-labelledby="duration-title">
      <div className="card-header">
        <div>
          <h2 id="duration-title">Длительность записей</h2>
          <p>Время от первого до последнего кадра</p>
        </div>
        <span className="outline-icon"><ChartNoAxesColumn size={17} aria-hidden="true" /></span>
      </div>
      <ul className="chart-list">
        {recordings.map(recording => (
          <li key={recording.id} className="chart-row">
            <div className="bar-label">
              <span>{recording.title}</span>
              <strong>{formatDuration(recording.durationSeconds)}</strong>
            </div>
            <div className="bar-track" aria-hidden="true">
              <div
                className={`bar bar--${recording.sensors.length > 1 ? 'mixed' : recording.sensors[0]}`}
                style={{ width: `${recording.durationSeconds / scale * 100}%` }}
              />
            </div>
          </li>
        ))}
      </ul>
      <div className="axis" aria-hidden="true">{[0, step, step * 2, scale].map(value =>
        <span key={value}>{formatDuration(value)}</span>
      )}</div>
    </section>
  );
}
