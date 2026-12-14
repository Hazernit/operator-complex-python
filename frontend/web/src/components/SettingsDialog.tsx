import { X } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { parsePageSize, type Preferences } from '../data/preferences';

export function SettingsDialog({ preferences, onSave, onDismiss }: {
  preferences: Preferences;
  onSave: (preferences: Preferences) => boolean;
  onDismiss: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const pageSizeField = useRef<HTMLSelectElement>(null);
  const [draft, setDraft] = useState(preferences);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (dialog.current && !dialog.current.open) {
      dialog.current.showModal();
      pageSizeField.current?.focus();
    }
  }, []);

  function dismiss() {
    dialog.current?.close();
    onDismiss();
  }

  return (
    <dialog
      className="settings-dialog"
      ref={dialog}
      aria-labelledby="settings-title"
      onCancel={event => { event.preventDefault(); dismiss(); }}
    >
      <div className="card-header">
        <div><h2 id="settings-title">Настройки панели</h2><p>Хранятся в этом браузере</p></div>
        <button className="outline-icon icon-button" type="button" aria-label="Закрыть настройки" onClick={dismiss}>
          <X size={18} aria-hidden="true" />
        </button>
      </div>
      <form className="settings-form" onSubmit={event => {
        event.preventDefault();
        if (onSave(draft)) dismiss();
        else setFailed(true);
      }}>
        <label className="field">
          <span>Записей на странице</span>
          <select ref={pageSizeField} value={draft.historyPageSize} onChange={event => {
            setDraft({ ...draft, historyPageSize: parsePageSize(Number(event.currentTarget.value)) });
            setFailed(false);
          }}>
            <option value="2">2 записи</option><option value="5">5 записей</option><option value="10">10 записей</option>
          </select>
        </label>
        <label className="field">
          <span>График при открытии</span>
          <select value={draft.chartMetric} onChange={event => {
            setDraft({ ...draft, chartMetric: event.currentTarget.value === 'frames' ? 'frames' : 'duration' });
            setFailed(false);
          }}>
            <option value="duration">Длительность</option><option value="frames">Кадры</option>
          </select>
        </label>
        {failed && <p className="inline-error" role="alert">Не удалось сохранить настройки. Проверьте доступ к хранилищу браузера.</p>}
        <div className="settings-actions">
          <button type="button" className="secondary-button" onClick={dismiss}>Отмена</button>
          <button type="submit" className="primary-button">Сохранить</button>
        </div>
      </form>
    </dialog>
  );
}
