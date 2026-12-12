import { useState } from 'react';
import { formatDuration, formatNumber } from '../data/format';
import { sensorLabels, type Recording, type Sensor } from '../types/recording';
import { RecordingIcon } from './DurationChart';

type Filter = 'all' | Sensor;
const filters: ReadonlyArray<{ id: Filter; label: string }> = [
  { id: 'all', label: 'Все' }, { id: 'lidar', label: 'LiDAR' }, { id: 'sonar', label: 'Сонар' },
];

export function RecordingTable({ recordings }: { recordings: readonly Recording[] }) {
  const [filter, setFilter] = useState<Filter>('all');
  const visible = filter === 'all' ? recordings : recordings.filter(recording => recording.sensors.includes(filter));

  return (
    <section className="card records" id="recordings" aria-labelledby="recordings-title">
      <div className="card-header records-header">
        <div>
          <h2 id="recordings-title">Каталог записей</h2>
          <p>Примеры из проекта Operator Complex</p>
        </div>
        <div className="filters" role="group" aria-label="Фильтр по датчику">
          {filters.map(({ id, label }) => (
            <button type="button" key={id} aria-pressed={filter === id} onClick={() => setFilter(id)}>{label}</button>
          ))}
        </div>
      </div>
      {visible.length === 0 ? (
        <p className="table-empty" role="status">Для выбранного датчика записей нет.</p>
      ) : (
        <div className="table-scroll" tabIndex={0} role="region" aria-label="Таблица учебных записей">
          <table aria-labelledby="recordings-title">
            <thead>
              <tr><th scope="col">Запись</th><th scope="col">Датчики</th><th scope="col" aria-label="Длительность"><span className="column-desktop">Длительность</span><span className="column-mobile">Время</span></th><th scope="col">Кадры</th></tr>
            </thead>
            <tbody>
              {visible.map(recording => (
                <tr key={recording.id}>
                  <th scope="row">
                    <div className="record-name">
                      <span className="record-icon"><RecordingIcon recording={recording} /></span>
                      <span><strong>{recording.title}</strong><small>{recording.file}</small></span>
                    </div>
                  </th>
                  <td><div className="sensor-tags">{recording.sensors.map(sensor =>
                    <span className={`sensor-tag sensor-tag--${sensor}`} key={sensor}>{sensorLabels[sensor]}</span>
                  )}</div></td>
                  <td>{formatDuration(recording.durationSeconds)}</td>
                  <td>{formatNumber(recording.frameCount)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
