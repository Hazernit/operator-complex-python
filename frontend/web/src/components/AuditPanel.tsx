import { useRef, useState } from 'react';
import { parseAudit } from '../data/recordings';
import { formatNumber } from '../data/format';
import type { RecordingAudit } from '../types/recording';

function Counts({ value }: { value: RecordingAudit }) {
  return (
    <article className="audit-result">
      <h3>{value.storage === 'mcap' ? 'MCAP' : 'SQLite3'} · {value.consistent ? 'Счётчики совпадают' : 'Расхождение счётчиков'}</h3>
      <dl className="report-details">
        <div><dt>Прочитано</dt><dd>{formatNumber(value.readMessages)}</dd></div>
        <div><dt>В метаданных</dt><dd>{formatNumber(value.metadataMessages)}</dd></div>
        <div><dt>По темам</dt><dd>{formatNumber(value.topicMessages)}</dd></div>
        <div><dt>По файлам</dt><dd>{formatNumber(value.fileMessages)}</dd></div>
      </dl>
      {!value.consistent && <p className="inline-error">Счётчики различаются. Для анализа используйте фактически прочитанные сообщения.</p>}
      <p className="audit-digest">SHA-256 архива · {value.sha256}</p>
    </article>
  );
}

export function AuditPanel({ audits }: { audits: readonly RecordingAudit[] }) {
  const [selected, setSelected] = useState<RecordingAudit | null>(null);
  const [failed, setFailed] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const request = useRef(0);

  async function inspect(file: File) {
    const current = ++request.current;
    setSelected(null);
    setFailed(false);
    try {
      if (file.size > 16384) throw new Error('Report too large');
      const report = parseAudit(JSON.parse(await file.text()));
      if (current === request.current) setSelected(report);
    } catch {
      if (current === request.current) setFailed(true);
    }
  }

  return (
    <section className="card audit" aria-labelledby="audit-title">
      <div className="card-header">
        <div>
          <h2 id="audit-title">Сверка сообщений rosbag2</h2>
          <p>Откройте JSON из утилиты bag_audit. Панель читает только локальный отчёт, исходный архив остаётся на диске.</p>
        </div>
        <button type="button" className="secondary-button audit-open" onClick={() => input.current?.click()}>Открыть отчёт…</button>
        <input ref={input} hidden type="file" accept=".json,application/json" aria-label="Протокол сверки rosbag2"
          onChange={event => {
            const file = event.currentTarget.files?.[0];
            event.currentTarget.value = '';
            if (file) void inspect(file);
          }} />
      </div>
      <div aria-live="polite">
        {failed && <p className="inline-error" role="alert">Проверьте счётчики и формат отчёта. Нужен JSON версии 1 до 16 КиБ.</p>}
        {selected && <Counts value={selected} />}
      </div>
      {audits.map((audit, index) => <Counts key={index} value={audit} />)}
    </section>
  );
}
