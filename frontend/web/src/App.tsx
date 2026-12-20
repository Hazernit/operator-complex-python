import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import {
  Activity, BookOpen, CircleHelp, Database, FileSearch, FolderOpen, Layers3, LayoutDashboard,
  FileText, LoaderCircle, Radio, Radar, Settings, Timer, TriangleAlert, Waves,
} from 'lucide-react';
import { DurationChart } from './components/DurationChart';
import { RecordingTable } from './components/RecordingTable';
import { ReportPanel } from './components/ReportPanel';
import { AuditPanel } from './components/AuditPanel';
import { SettingsDialog } from './components/SettingsDialog';
import { formatDuration, formatNumber } from './data/format';
import { defaultPreferences, readPreferences, savePreferences, type Preferences } from './data/preferences';
import { loadCatalog } from './data/recordings';
import type { Recording, RecordingAudit } from './types/recording';

type CatalogState =
  | { status: 'loading' }
  | { status: 'error' }
  | { status: 'ready'; recordings: readonly Recording[]; audits: readonly RecordingAudit[] };

const nav = [
  { label: 'Обзор', anchor: 'overview', icon: LayoutDashboard, title: 'Учебные записи',
    description: 'Обзор файлов LiDAR и сонара для локальной симуляции.' },
  { label: 'История записей', anchor: 'recordings', icon: FolderOpen, title: 'История записей',
    description: 'Примеры учебных записей Operator Complex.' },
  { label: 'Отчёты', anchor: 'reports', icon: FileText, title: 'Отчёты' },
  { label: 'О данных', anchor: 'about', icon: BookOpen, title: 'О данных' },
] as const;

export function App({ load }: { load?: () => Promise<readonly Recording[]> }) {
  const [catalog, setCatalog] = useState<CatalogState>({ status: 'loading' });
  const [attempt, setAttempt] = useState(0);
  const [navigation, setNavigation] = useState(() => ({ hash: window.location.hash, fromLink: false }));
  const main = useRef<HTMLElement>(null);
  const embedded = window.location.protocol === 'operator-recordings:';
  const desktopPage = embedded && nav.find(item => `#desktop/${item.anchor}` === navigation.hash);
  const [preferences, setPreferences] = useState(() => embedded ? defaultPreferences : readPreferences());
  const [metric, setMetric] = useState(preferences.chartMetric);
  const [settingsVisible, setSettingsVisible] = useState(false);

  function applyPreferences(next: Preferences) {
    if (!savePreferences(next)) return false;
    setPreferences(next);
    setMetric(next.chartMetric);
    return true;
  }

  useEffect(() => {
    const updateSection = () => setNavigation({ hash: window.location.hash, fromLink: true });
    window.addEventListener('hashchange', updateSection);
    return () => window.removeEventListener('hashchange', updateSection);
  }, []);

  useLayoutEffect(() => {
    if (navigation.fromLink) {
      main.current?.focus({ preventScroll: true });
      document.documentElement.scrollTop = 0;
    }
  }, [navigation]);

  useEffect(() => {
    let current = true;
    void (async () => {
      try {
        const data = load ? { recordings: await load(), audits: [] } : await loadCatalog();
        if (current) setCatalog({ status: 'ready', ...data });
      } catch {
        if (current) setCatalog({ status: 'error' });
      }
    })();
    return () => { current = false; };
  }, [attempt, load]);

  const recordings = catalog.status === 'ready' ? catalog.recordings : [];
  const hasRecordings = recordings.length > 0;
  const page = desktopPage || nav.find(item => (hasRecordings || item.anchor === 'reports')
    && `#${item.anchor}` === navigation.hash) || nav[0];
  const currentSection = page.anchor;
  const stats = [
    { label: 'Всего записей', value: formatNumber(recordings.length), detail: 'В учебном каталоге', icon: FolderOpen },
    { label: 'Общая длительность', value: formatDuration(recordings.reduce((sum, item) => sum + item.durationSeconds, 0)), detail: 'По времени измерений', icon: Timer },
    { label: 'Кадры данных', value: formatNumber(recordings.reduce((sum, item) => sum + item.frameCount, 0)), detail: 'По всем записям', icon: Layers3 },
  ];

  return (
    <div className={desktopPage ? 'shell workspace-panel' : 'shell'}>
      <a className="skip-link" href="#main-content" onClick={event => {
        event.preventDefault();
        main.current?.focus();
      }}>К содержимому</a>
      {!desktopPage && <aside className="sidebar">
        <a className="brand" href="#overview">
          <span className="brand-icon"><Activity size={21} aria-hidden="true" /></span>
          <span><strong>Operator Complex</strong><small>Московский Политех</small></span>
        </a>
        <nav className="navigation" aria-label="Разделы панели">
          {nav.filter(item => hasRecordings || item.anchor === 'overview' || item.anchor === 'reports').map(({ label, anchor, icon: Icon }) => (
            <a key={anchor} href={`#${anchor}`} aria-current={currentSection === anchor ? 'location' : undefined}>
              <Icon size={18} aria-hidden="true" />{label}
            </a>
          ))}
        </nav>
        <div className="sidebar-note">
          <span className="sidebar-note-icon"><Database size={16} aria-hidden="true" /></span>
          <span><strong>Учебная среда</strong><small>Локальный набор данных</small></span>
        </div>
      </aside>}

      <div className="content">
        {!desktopPage && <header className="topbar">
          <span>Рабочее пространство <span aria-hidden="true">/</span> <strong>{page.title}</strong></span>
          <div className="topbar-actions">
            <span className="mode"><span aria-hidden="true" />Только просмотр</span>
            {!embedded && <button className="settings-button" type="button" onClick={() => setSettingsVisible(true)}>
              <Settings size={16} aria-hidden="true" />Настройки
            </button>}
          </div>
        </header>}
        <main className="main" id="main-content" ref={main} tabIndex={-1} aria-labelledby="section-heading">
          <header className="page-heading">
            <div>
              <h1 id="section-heading">{page.title}</h1>
              {'description' in page && <p>{page.description}</p>}
            </div>
            {currentSection === 'overview' &&
              <span className="source-tag"><Database size={16} aria-hidden="true" /> Данные из JSON</span>}
          </header>

          {catalog.status === 'loading' && (
            <div className="card state" role="status" aria-busy="true">
              <span className="state-icon"><LoaderCircle className="spinner" size={26} aria-hidden="true" /></span>
              <h2>Загружаем записи</h2><p>Читаем локальный каталог.</p>
            </div>
          )}
          {catalog.status === 'error' && (
            <section className="card state">
              <span className="state-icon error-icon"><TriangleAlert size={25} aria-hidden="true" /></span>
              <div role="alert"><h2>Не удалось открыть каталог</h2><p>Проверьте, что файлы панели доступны, и повторите загрузку.</p></div>
              <button type="button" className="primary-button" onClick={() => {
                setCatalog({ status: 'loading' });
                setAttempt(value => value + 1);
              }}>Повторить загрузку</button>
            </section>
          )}
          {catalog.status === 'ready' && !hasRecordings && (
            <div className="card state" role="status">
              <span className="state-icon"><FileSearch size={25} aria-hidden="true" /></span>
              <h2>В каталоге пока нет записей</h2><p>Учебные записи появятся после добавления данных в локальный набор.</p>
            </div>
          )}
          {hasRecordings && (
            <>
              <div hidden={currentSection !== 'overview'}>
                <section className={stats.some(stat => stat.value.length > 5) ? 'stats stats--long' : 'stats'}
                  aria-label="Сводка по каталогу">
                  {stats.map(({ label, value, detail, icon: Icon }) => (
                    <article className="card stat" key={label}>
                      <span className="metric-icon"><Icon size={20} aria-hidden="true" /></span>
                      <h2>{label}</h2><strong>{value}</strong><p>{detail}</p>
                    </article>
                  ))}
                </section>
                <DurationChart recordings={recordings} metric={metric} onMetricChange={setMetric} />
              </div>
              <div hidden={currentSection !== 'recordings'}>
                <RecordingTable recordings={recordings} pageSize={preferences.historyPageSize} />
              </div>
              <div hidden={currentSection !== 'reports'}>
                <ReportPanel recordings={recordings} allowExport={!embedded || Boolean(desktopPage)} />
              </div>
              <div hidden={currentSection !== 'about'}>
                <section className="card guide" aria-labelledby="about-title">
                  <div className="card-header">
                    <div><h2 id="about-title">Что в данных</h2><p>Как читать учебные записи</p></div>
                    <span className="outline-icon"><CircleHelp size={17} aria-hidden="true" /></span>
                  </div>
                  <dl className="guide-list">
                    <div><dt><Radar size={17} aria-hidden="true" />LiDAR</dt><dd>Точки отражения с углом луча и дальностью.</dd></div>
                    <div><dt><Waves size={17} aria-hidden="true" />Сонар</dt><dd>Ближайшее отражение внутри сектора.</dd></div>
                  </dl>
                  <div className="guide-note"><Radio size={16} aria-hidden="true" /><p>В каталоге учебные примеры из проекта. Живая телеметрия сюда не поступает.</p></div>
                </section>
              </div>
            </>
          )}
          {catalog.status === 'ready' && (
            <div hidden={currentSection !== 'reports'}>
              <AuditPanel audits={catalog.audits} />
            </div>
          )}
          {!desktopPage && <footer className="footer"><span>Operator Complex</span><span>Учебные данные · Московский Политех</span></footer>}
        </main>
      </div>
      {settingsVisible && <SettingsDialog preferences={preferences} onSave={applyPreferences}
        onDismiss={() => setSettingsVisible(false)} />}
    </div>
  );
}
