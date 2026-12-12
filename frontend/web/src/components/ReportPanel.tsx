import { Download, FileText } from 'lucide-react';
import { memo, useMemo, useState } from 'react';
import { formatDuration, formatNumber } from '../data/format';
import { buildRecordingReport, downloadReport } from '../data/reports';
import { sensorLabels, type Recording } from '../types/recording';

export const ReportPanel = memo(function ReportPanel({ recordings, allowExport }: {
  recordings: readonly Recording[];
  allowExport: boolean;
}) {
  const [selectedId, setSelectedId] = useState('');
  const [exportFailed, setExportFailed] = useState(false);
  const selected = recordings.find(recording => recording.id === selectedId) ?? recordings[0];
  const report = selected ? buildRecordingReport(selected) : null;
  const options = useMemo(() => recordings.map(recording => (
    <option key={recording.id} value={recording.id}>{recording.title}</option>
  )), [recordings]);

  function exportSelected() {
    if (!report || !allowExport) return;
    try {
      downloadReport(report);
      setExportFailed(false);
    } catch {
      setExportFailed(true);
    }
  }

  return (
    <section className="card report" id="reports" tabIndex={-1} aria-labelledby="reports-title">
      <div className="card-header report-header">
        <div>
          <h2 id="reports-title">Отчёт по записи</h2>
          <p>Метаданные учебной записи для просмотра и экспорта</p>
        </div>
        <span className="outline-icon"><FileText size={17} aria-hidden="true" /></span>
      </div>
      {report ? (
        <>
          <div className="report-toolbar">
            <label className="field">
              <span>Учебная запись</span>
              <select value={report.recording.id} onChange={event => {
                setSelectedId(event.currentTarget.value);
                setExportFailed(false);
              }}>
                {options}
              </select>
            </label>
            {allowExport
              ? <button className="primary-button export-button" type="button" onClick={exportSelected}>
                <Download size={17} aria-hidden="true" />Скачать JSON
              </button>
              : <p className="report-note">Экспорт доступен в отдельной браузерной панели.</p>}
          </div>
          <dl className="report-details">
            <div><dt>Файл</dt><dd>{report.recording.file}</dd></div>
            <div><dt>Датчики</dt><dd>{report.recording.sensors.map(sensor => sensorLabels[sensor]).join(', ')}</dd></div>
            <div><dt>Длительность</dt><dd>{formatDuration(report.recording.durationSeconds)}</dd></div>
            <div><dt>Кадры</dt><dd>{formatNumber(report.recording.frameCount)}</dd></div>
          </dl>
          {exportFailed && <p className="inline-error" role="alert">Не удалось подготовить файл. Повторите экспорт.</p>}
        </>
      ) : <p className="report-note" role="status">Для отчёта нужна учебная запись.</p>}
    </section>
  );
});
