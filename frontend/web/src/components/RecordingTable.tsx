import { ChevronLeft, ChevronRight } from 'lucide-react';
import { memo, useMemo, useState } from 'react';
import { formatDuration, formatNumber } from '../data/format';
import { sensorLabels, type Recording, type Sensor } from '../types/recording';
import { RecordingIcon } from './DurationChart';

type Filter = 'all' | Sensor;
const filters: ReadonlyArray<{ id: Filter; label: string }> = [
  { id: 'all', label: 'Все' }, { id: 'lidar', label: 'LiDAR' }, { id: 'sonar', label: 'Сонар' },
];

export const RecordingTable = memo(function RecordingTable({ recordings, pageSize }: {
  recordings: readonly Recording[];
  pageSize: number;
}) {
  const [filter, setFilter] = useState<Filter>('all');
  const [page, setPage] = useState(0);
  const filtered = useMemo(() => filter === 'all'
    ? recordings
    : recordings.filter(recording => recording.sensors.includes(filter)), [recordings, filter]);
  const lastPage = Math.max(0, Math.ceil(filtered.length / pageSize) - 1);
  const activePage = Math.min(page, lastPage);
  const offset = activePage * pageSize;
  const visible = filtered.slice(offset, offset + pageSize);

  return (
    <section className="card records" id="recordings" tabIndex={-1} aria-labelledby="recordings-title">
      <div className="card-header records-header">
        <div>
          <h2 id="recordings-title">История записей</h2>
          <p>Примеры из проекта Operator Complex</p>
        </div>
        <div className="filters" role="group" aria-label="Фильтр по датчику">
          {filters.map(({ id, label }) => (
            <button type="button" key={id} aria-pressed={filter === id} onClick={() => { setFilter(id); setPage(0); }}>{label}</button>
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
      {lastPage > 0 && (
        <div className="pagination">
          <span role="status">Записи {offset + 1}–{offset + visible.length} из {filtered.length}</span>
          <div className="page-buttons" role="group" aria-label="Страницы истории">
            <button type="button" aria-label="Предыдущая страница" aria-disabled={activePage === 0}
              onClick={() => { if (activePage > 0) setPage(activePage - 1); }}><ChevronLeft size={17} aria-hidden="true" /></button>
            <span>{activePage + 1} / {lastPage + 1}</span>
            <button type="button" aria-label="Следующая страница" aria-disabled={activePage === lastPage}
              onClick={() => { if (activePage < lastPage) setPage(activePage + 1); }}><ChevronRight size={17} aria-hidden="true" /></button>
          </div>
        </div>
      )}
    </section>
  );
});
