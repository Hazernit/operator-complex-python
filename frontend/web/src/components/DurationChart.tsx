import { ChartNoAxesColumn, Layers3, Radar, Waves } from 'lucide-react';
import { memo } from 'react';
import { formatDuration, formatNumber } from '../data/format';
import type { ChartMetric } from '../data/preferences';
import type { Recording } from '../types/recording';

export function RecordingIcon({ recording, size = 20 }: { recording: Recording; size?: number }) {
  const Icon = recording.sensors.length > 1 ? Layers3 : recording.sensors[0] === 'lidar' ? Radar : Waves;
  return <Icon size={size} aria-hidden="true" />;
}

export const DurationChart = memo(function DurationChart({ recordings, metric, onMetricChange }: {
  recordings: readonly Recording[];
  metric: ChartMetric;
  onMetricChange: (metric: ChartMetric) => void;
}) {
  const getValue = (recording: Recording) => metric === 'duration' ? recording.durationSeconds : recording.frameCount;
  const formatValue = metric === 'duration' ? formatDuration : formatNumber;
  const max = recordings.reduce((largest, recording) => Math.max(largest, getValue(recording)), 1);
  const step = Math.max(1, Math.ceil(max / 3));
  const scale = step * 3;

  return (
    <section className="card chart" aria-labelledby="duration-title">
      <div className="card-header">
        <div>
          <h2 id="duration-title">{metric === 'duration' ? 'Длительность записей' : 'Кадры в записях'}</h2>
          <p>{metric === 'duration' ? 'Время от первого до последнего кадра' : 'Число кадров по каждой учебной записи'}</p>
        </div>
        <div className="chart-actions">
          <span className="outline-icon chart-icon"><ChartNoAxesColumn size={17} aria-hidden="true" /></span>
          <div className="filters" role="group" aria-label="Показатель графика">
            <button type="button" aria-pressed={metric === 'duration'} onClick={() => onMetricChange('duration')}>Время</button>
            <button type="button" aria-pressed={metric === 'frames'} onClick={() => onMetricChange('frames')}>Кадры</button>
          </div>
        </div>
      </div>
      <ul className="chart-list">
        {recordings.map(recording => (
          <li key={recording.id} className="chart-row">
            <div className="bar-label">
              <span>{recording.title}</span>
              <strong>{formatValue(getValue(recording))}</strong>
            </div>
            <div className="bar-track" aria-hidden="true">
              <div
                className={`bar bar--${recording.sensors.length > 1 ? 'mixed' : recording.sensors[0]}`}
                style={{ width: `${getValue(recording) / scale * 100}%` }}
              />
            </div>
          </li>
        ))}
      </ul>
      <div className="axis" aria-hidden="true">{[0, step, step * 2, scale].map(value =>
        <span key={value}>{formatValue(value)}</span>
      )}</div>
    </section>
  );
});
