# Desktop и локальная панель записей

## Рабочее пространство Desktop — #141

Штатное окно Desktop открывает «Историю» и «Аналитику» в одном локальном Qt WebEngine. История разделяет события открытого сеанса и каталог учебных записей. Аналитика использует графики и отчёты существующей панели. Экспорт отчёта внутри Desktop открывает диалог сохранения JSON. При отсутствии WebEngine или сборки панели Qt показывает причину. Для Mock, Replay и запуска Desktop 3D-среда не нужна.

Если панель не открылась за 15 секунд, проверьте наличие файлов в `frontend/web/dist/assets/`. В исходниках повторите `npm run build` из `frontend/web`, для готовой поставки восстановите весь комплект из проверенного архива. Нажмите «Повторить загрузку». Окно Desktop и текущая запись останутся открытыми.

В разделе «3D-симуляция» на Linux можно открыть [занятие с маятником Gazebo](../../simulation/README.md). Показана проекция координаты по данным Dashboard v2. При переходе в другой раздел занятие останавливается. Для запуска нужен отдельный провайдер.

Для проверки из исходников соберите `frontend/web` командами `npm ci` и `npm run build`, затем из корня выполните:

```sh
python -m pip install ".[webengine]"
python main.py
python main.py --smoke-recordings
python -m unittest tests.qt_workspace_recordings -v
```

DEV-сборка для каждой платформы включает готовые локальные React-ресурсы и WebEngine через `scripts/package_desktop.py --with-recordings`. Установка пакета Python с обычными зависимостями сохраняет базовый Desktop. Состояние учебной 3D-среды отображается в разделе «3D-симуляция». Подключение сцены относится к [#104](https://github.com/Hazernit/operator-complex-python/issues/104).

## Отдельный прототип Qt WebEngine — #41

Панель #40 открывается в отдельном окне PySide6. История показывает две записи на странице, а фильтр по датчику возвращает на первую страницу. График переключается между длительностью и количеством кадров по тем же учебным данным.

## Локальный запуск

Из `frontend/web/` выполните `npm ci`, `npm test` и `npm run build` с Node 24 из `.nvmrc`. Из корня репозитория запустите в отдельном окружении Python 3.12:

```powershell
python -m pip install "PySide6-WebEngine==6.12.1.140"
python -m unittest discover -s frontend/desktop/tests -v
python frontend/desktop/recordings_webengine.py --smoke-test --screenshot output/webengine-preview.png
python frontend/desktop/recordings_webengine.py
```

Используйте доверенную сборку панели из этого репозитория. `--dist` позволяет указать другое расположение этой сборки. Основной desktop продолжает запускаться обычным способом. Эти команды устанавливают WebEngine в отдельном окружении прототипа.

## Граница доступа

Панель открывается по `operator-recordings://panel/index.html`. Обработчик отдаёт только HTML входной страницы и собранные JS, CSS и JSON из `dist/assets/`. Доступ к файлам за пределами `dist/` отклоняется после разрешения пути. Для панели создаётся профиль без постоянного хранилища. Запросы разрешены только к локальной схеме, а переходы — только к входной странице и её якорям. Всплывающие окна и скачивания отключены. Политика содержимого запрещает внешние сценарии, соединения и фреймы. Qt WebChannel и команды управления отсутствуют.

В этой проверке не использовались backend и HTTP-сервер. WebEngine читал локальный JSON напрямую из сборки. Прототип не заменяет проверку безопасности пользовательских HTML или произвольного пакета ресурсов.

## Проверка упаковки Windows

Из корня репозитория после сборки React, в том же отдельном окружении:

```powershell
python -m pip install "PyInstaller==6.22.3"
$webDist = (Resolve-Path 'frontend/web/dist').Path
python -m PyInstaller --onedir --name OperatorRecordingsPrototype `
  --distpath output/webengine --workpath output/webengine-build --specpath output `
  --add-data "${webDist}:frontend/web/dist" frontend/desktop/recordings_webengine.py
& 'output/webengine/OperatorRecordingsPrototype/OperatorRecordingsPrototype.exe' --smoke-test
```

EXE используется для локальной проверки прототипа и не входит в выпуск desktop. Дистрибутивы и установщик остаются отдельным решением.

## Исторические результаты прототипа до #155

- Windows 11 x64, Python 3.12.3, Qt 6.12.1, Chromium 140.0.7339.264. Нативный smoke подтверждает загрузку React и JSON, вторую страницу истории, переключение графика и блокировку перехода на внешний адрес.
- Windows x64, PyInstaller 6.22.3: собранный EXE прошёл smoke из каталога, не связанного с checkout. Папка onedir содержит QtWebEngineProcess.exe и локальный JSON. Размер тестовой папки без сжатия — 557,6 МиБ (584636160 байт). Это размер отдельного прототипа, а не оценка прироста будущего релиза.
- 9 веб-тестов, 2 теста разрешённых URL, 242 регрессионных теста Python, Qt smoke текущего desktop и release preflight прошли.
- На этом этапе оставались открытыми нативные прогоны Linux и macOS, чистая установка Windows и интеграция в основное окно. Для текущей версии см. [снимки рабочего пространства](../../docs/qa/issue-141-workspace/README.md) и [проверки встроенной панели](../../tests/qt_workspace_recordings.py).

[Снимок распакованного EXE](screenshots/webengine-prototype.png).
