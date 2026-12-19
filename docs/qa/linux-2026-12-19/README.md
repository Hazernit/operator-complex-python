# Приёмка Operator Complex на Ubuntu 24.04 x64 · 19 декабря 2026

**Итог — PARTIAL.** Linux подходит для ежедневной разработки и локальных учебных демонстраций. В GNOME можно открыть распакованный Desktop без терминала. Запуск из приветственного окна требует заранее заданного пути. Один только клик по «Запустить приложение» в комплекте по умолчанию заканчивается проверкой манифеста.

[Проверенный main](https://github.com/Hazernit/operator-complex-python/commit/4c9ba206b41939a3abf380f3365d3b84d7cb9ef9) · [DEV r115](https://github.com/Hazernit/operator-complex-python/releases/tag/v0.4.0-dev.20261219T174515Z.r115.a1.4c9ba206b419) · [команды, коды и выдержки журналов](run.txt) · [Linux в README](../../../README.md#linux-x64--готовая-dev-сборка) · [инструкция Launcher](../../../launcher/README.md#linux-x64)

## Версия и условия

- Свежий клон. Перед прогоном подтянут PR [#96](https://github.com/Hazernit/operator-complex-python/pull/96). Проверенный SHA и поле `source_commit` Desktop совпали — `4c9ba206b41939a3abf380f3365d3b84d7cb9ef9`. Desktop 0.4.0, Launcher 0.1.0, Backend и Web 0.1.0. Этап 0.5 обозначает план разработки.
- Предыдущие слияния включают [#95](https://github.com/Hazernit/operator-complex-python/pull/95) (пакеты), [#93](https://github.com/Hazernit/operator-complex-python/pull/93) (WS), [#133](https://github.com/Hazernit/operator-complex-python/pull/133) (исследование Gazebo) и [#94](https://github.com/Hazernit/operator-complex-python/pull/94) (REST). На момент среза открыты [#129](https://github.com/Hazernit/operator-complex-python/pull/129), [#131](https://github.com/Hazernit/operator-complex-python/pull/131), [#134](https://github.com/Hazernit/operator-complex-python/pull/134). Их изменения в результат не включены.
- GitHub Actions для проверяемой ревизии завершились успешно — [Python tests](https://github.com/Hazernit/operator-complex-python/actions/runs/50518879380), [Linux source launcher](https://github.com/Hazernit/operator-complex-python/actions/runs/50518879387), [Desktop dev releases](https://github.com/Hazernit/operator-complex-python/actions/runs/50519126353).
- Нативная Ubuntu 24.04.5 LTS, x86_64, ядро 7.0.0-44-generic, `systemd-detect-virt` → `none`. GNOME/X11, экран 3440×1440, окно 1440×900, масштаб Qt 1.0. UID 1000, без sudo. Новые venv и тестовые профили на существующей рабочей станции. Чистая установка ОС не проводилась.
- Git 2.43.0, системный Python 3.12.3, для положительных сценариев локальный CPython 3.12.16 с venv, PySide6 Essentials 6.12.1. SDK .NET 10.0.405 из global.json, Avalonia 12.0.1. Node 24.22.3 удовлетворяет engines, отличается от .nvmrc 24.24.0. npm 11.21.3, Chromium Headless Shell 160.0.8195.19. Инструменты и библиотеки размещены вне системных каталогов.
- Офлайн для приложений проверен фильтром seccomp, запрещающим создание IPv4/IPv6-сокетов с EPERM в тестовом процессе и его потомках. Контроль обоих запретов перед запуском. Локальные Unix-сокеты X11 сохранены. Сеть всей машины не отключалась. Для REST, WS и Playwright отдельно разрешён loopback.

## Матрица запуска

| Сценарий | Исходники | Опубликованные Linux x64 tar.gz |
|---|---|---|
| Первый запуск на исходной ОС | **BLOCKED**. Нет ensurepip. После смены Python X11 сообщил об отсутствии libxcb-cursor.so.0. Оба выхода 1 | **READY**. После распаковки Desktop и Launcher открылись без системного SDK и без дополнительных библиотек стенда |
| Прямой Desktop | **READY** после подготовки. run-linux.sh создал .venv и поставил PySide6. Два обычных запуска X11 без IP, выходы 0 | **READY**. В GNOME Files 46.4 выбрать исполняемый файл → контекстное меню → Run. Окно открылось, выход 0. Enter отдельно не дал окна в тестовом профиле |
| Launcher без аргументов | **PARTIAL**. В коде Parse([]) возвращает null. Самостоятельная GUI-проверка без аргументов проведена на DEV | **PARTIAL**. При соседнем Desktop пройдено 3/3, запись checked, процесс Desktop не создан |
| Launcher с абсолютным путём | **READY**. Apphost Release → Python .venv + main.py → ready v1 | **READY**. Self-contained Launcher → PyInstaller Desktop → ready v1 |
| Работа из другого каталога | **READY**. В том числе «Исходники QA» и произвольный cwd | **READY**. «Пакеты DEV», новый HOME, сторонний cwd, без PYTHONPATH, DOTNET_ROOT и локального LD_LIBRARY_PATH |
| Wayland | **PARTIAL**. Qt wayland, Weston 13 headless, smoke 0. Предупреждения GDK о клавиатуре без seat | **UNVERIFIED**. Интерактивный сеанс GNOME Wayland, пакет и весь переход там не проверены |
| Установка в систему | **READY** для wheel в отдельном venv, три записи доступны вне checkout | **NOT IMPLEMENTED** для AppImage/DEB, меню, штатного обновления и удаления |

Для исходников при отсутствии venv установите пакет для выбранного Python. После неудачного создания сохраните незавершённую .venv под другим именем. Для X11 на этом хосте потребовался libxcb-cursor0. В стенде пакеты Ubuntu распакованы локально и переданы через LD_LIBRARY_PATH. Первый успешный запуск загружал зависимости. Проверка повторного использования сравнила inode, mtime и контрольный файл окружения.

## Launcher → Desktop

[Приветствие Khokhloma Edition](pack-start.png) · [без пути](plain-result.png) · [ожидание после 3/3](pack-checks.png) · [оставшийся Desktop](pack-desktop.png)

В нативных окнах X11 стенд нажал «Запустить приложение» и проверил окно по PID. Три шага читают манифест, проверяют данные приложения и состав команды. Эти цифры не измеряют загрузку Qt. Пока нет подтверждения, Launcher показывает отдельное ожидание. [Desktop публикует JSON](../../../operator_stub/launcher_ready.py) после показа окна и входа в цикл Qt. [Launcher](../../../launcher/Services/DesktopLaunch.cs) сверяет UUID и состояние процесса.

| Наблюдение | Доказательство из run.txt |
|---|---|
| Исходники | PID 75151 → 75196, UUID `9475daa7-1e08-432a-9383-8dbb28bdbfcb`. Дочерний процесс получил тот же идентификатор, что зафиксирован в JSON |
| DEV r115 | PID 75704 → 75766, UUID `d931e840-af92-4a79-b8f8-cc4581d70ed9`. schema_version=1, event=ready, checks=3/3 outcome=ready |
| Передача управления | В обоих случаях Launcher сам вышел с 0. Спустя более секунды видимое окно Desktop принадлежало ожидаемому PID. После WM_DELETE_WINDOW Desktop вышел с 0. Остатков operator-complex-ready-* и живых дочерних процессов не найдено |
| Сбой и отмена | Несуществующий путь → missing-desktop. На копии без config/demo_platforms.json → early-exit и FileNotFoundError в application.log. В тесте без сигнала два таймаута по 2 с через «Повторить» дали разные UUID. Кнопка «Отмена» → cancelled. Во всех случаях временные папки очищены |
| Конкурентный старт | **FAILED** для требования единственного экземпляра. Два запуска бинарника открыли два окна с PID 75916 и 75971. Оба закрыты с 0. Блокировка повторной попытки в одном окне проверена .NET-тестом. Два одновременных перехода в Desktop не проверялись |

Таймаут и отмена проверены с контролируемым дочерним процессом без ready. Неверный UUID, отсутствие манифеста, ранний выход и повтор после исправления проверены штатными тестами. Журнал Launcher в профиле содержит время, число шагов и исход. Успешный application.log может быть пустым. Контракт установки и автоматического выбора точки входа остаётся в [#102](https://github.com/Hazernit/operator-complex-python/issues/102).

## Компоненты и границы

| Компонент | Статус | Что подтверждено и что требуется |
|---|---|---|
| PySide6 и MockAdapter | **READY** для локальной демонстрации | Три подключённых модели. Поиск, выбор платформы, общая карта, фильтры, ручная и маршрутная вкладки, пауза, продолжение, разрыв и восстановление связи. Включено уменьшение анимации |
| Интерфейс | **PARTIAL** | Пройдены обзор, [телеметрия](telemetry.png), датчики, события, предупреждения, профиль, камера и интеграция. В двух последних информационные страницы. Обрезка X/Y описана ниже |
| Записи и файлы | **READY** для трёх TXT | LiDAR 41 кадр, сонар 41, [смешанная запись](record2.png) 33. Запуск, 2×, пауза, переход на середину, переключение слоёв, возврат к модели. В таблице 24/3/27 строк. Проверены JSON сеанса и сохранение/чтение маршрута с заданным стендом путём файла |
| FastAPI 0.168.0, Uvicorn 0.56.0 | **READY** для учебного чтения | Отдельный пакет backend[test] без PySide6 и operator_stub. [Инструкция](../../../backend/README.md). HTTP 200 на GET /api/v1/vehicles, WS /api/v1/telemetry/live, replay, resync, перезапуск. Один локальный процесс, состояние в памяти |
| Backend → Qt | **PARTIAL** | Из 15 сетевых тестов 6 с Backend проекта. [Ответы и курсоры](dashboard.json) и [таблица](dashboard.png). Ввод-вывод обеспечивает тестовый драйвер. Штатный provider рабочего окна отсутствует, см. [#7](https://github.com/Hazernit/operator-complex-python/issues/7). Описание старой базы в [демо #10](../../DASHBOARD_INTEGRATION_DEMO.md) предшествует слиянию Backend |
| React/TypeScript | **READY** как отдельная панель | npm ci, Vite, preview, Chromium. Каталог трёх записей из статического JSON, история, фильтры, график, отчёты, экспорт и настройки браузера. Подписки на live WS нет |
| Qt WebEngine | **PARTIAL** | [Отдельное окно](webengine.png) на WebEngine 6.12.1.140. Исходники и локальная сборка PyInstaller 6.22.3 вне checkout открыли React с отключёнными IP-сокетами. Проверены локальный JSON, пагинация, график и блокировка внешнего URL. В стандартном Desktop и DEV этой панели нет |
| Хранение и журналы | **PARTIAL** | Экспорт JSON, локальные файлы, журнал событий сеанса, журнал Launcher и ошибки Desktop, настройки браузера. Настройки рабочего окна действуют до выхода. Общая БД, серверная история и PostgreSQL не реализованы |
| Упаковка и CI | **READY** для двух DEV-компонентов | Preflight, сборка wheel, локальная упаковка Desktop с PyInstaller 6.16.0 и Qt 6.12.0, dotnet publish linux-x64, распаковка и оба smoke. Локальные сборки не публиковались |
| Installer, инфраструктура, внешние адаптеры | **NOT IMPLEMENTED** | В installer/, infrastructure/, adapters/, simulation/ только README. Нет установки профилей, Docker Compose, Helm, внешнего транспорта и общего Runtime Manager. Действующие mock-адаптеры находятся в operator_stub/adapters/ |
| ROS 2 Jazzy + Gazebo Harmonic | **PARTIAL** | Отдельно воспроизведена учебная сцена из [исследования](../../research/ros2-jazzy-gazebo-harmonic-tb3.md). Нет интеграции с Desktop, Launcher или DEV |

### Независимое воспроизведение учебной сцены

Установлены Gazebo Sim 8.15.0, nav2_minimal_tb3_sim 1.0.1, ros_gz_sim и ros_gz_bridge 1.0.25. Локально сгенерирован штатный мир tb3_sandbox из xacro. Сервер запущен через `gz sim -s -r`, модель через `ros2 launch nav2_minimal_tb3_sim spawn_tb3.launch.py`. Использованы отдельные ROS_DOMAIN_ID и GZ_PARTITION, обнаружение ограничено localhost. Создание сущности успешно. При первом чтении без daemon автоматическое определение типов scan и imu завершилось с 1. С явными типами LaserScan, Odometry и Imu однократное чтение всех трёх топиков завершилось с 0. В логе Gazebo были предупреждения EGL. GUI Gazebo не оценивался. Команды движения не отправлялись, оборудование не подключалось. Исходные учебные ресурсы поставляет пакет ROS. Задачи [#24](https://github.com/Hazernit/operator-complex-python/issues/24), [#30](https://github.com/Hazernit/operator-complex-python/issues/30), [#49](https://github.com/Hazernit/operator-complex-python/issues/49), [#101](https://github.com/Hazernit/operator-complex-python/issues/101) имеют разный объём.

## Проверки и коды

Числа обозначают пройденные, пропущенные и проваленные тесты. Наборы пересекаются, складывать строки нельзя. Для команд без счётчика указан код завершения. [Журнал с аргументами и результатами](run.txt) включает исходные неудачные попытки и повторные проверки.

| Команда или серия | Прошли / пропуск / сбой | Код |
|---|---:|---:|
| python -m pytest -q tests, с OPERATOR_INTEGRATION_BACKEND_ROOT | 454 / 0 / 0 | 0 |
| python -m unittest discover -s tests -v | 289 / 0 / 0 | 0 |
| python scripts/ci_test_runner.py | 289 / 0 / 0 | 0 |
| тот же runner --pattern test_recording_loader.py --repeat 20 | 200 / 0 / 0 | 0 |
| python scripts/test_linux_shell.py | 4 / 0 / 0 | 0 |
| python -m unittest discover -s scripts -p 'test_*.py' -v | 36 / 0 / 0 | 0 |
| pytest -q tests/backend tests/test_dashboard_v1.py tests/test_dashboard_data.py | 92 / 0 / 0 | 0 |
| pytest -q tests/backend/contract_checks.py | 4 / 0 / 0 | 0 |
| pytest -v tests/integration | 15 / 0 / 0 | 0 |
| dotnet test tests/launcher/OperatorComplex.Launcher.Tests.csproj -c Release --no-restore после locked restore | 34 / 0 / 0 | 0 |
| npm test, затем npm run build | 17 / 0 / 0 | 0, 0 |
| CI=1 npm run test:e2e | 25 / 0 / 0 | 0 |
| python -m unittest discover -s frontend/desktop/tests -v | 2 / 0 / 0 | 0 |
| sh -n, ShellCheck, linux_launcher_integration.py, bootstrap.py --smoke-test | — | все 0 |
| main.py, -m frontend, -m operator_stub, --dashboard-fixture со smoke | — | все 0 |
| X11, Weston, check_wheel.py, release_preflight.py, --build-extras Linux-x64, package_desktop.py | — | все 0 |
| Launcher из исходников и оба DEV-бинарника с --verify-bundle и --smoke-test | — | все 0 |

Первый прогон scripts дал 34 успешных и 2 ошибки импорта reportlab, код 1. После установки reportlab 4.4.9 из workflow все 36 успешны. Два запуска pytest в ограниченной среде остановлены после зависания, код 143. Те же команды с разрешённым локальным взаимодействием прошли. Первый стенд отмены потерял фокус до клика, повтор подтвердил cancelled. Эти события не классифицированы как дефекты приложения.

## Целостность DEV

Тег `v0.4.0-dev.20261219T174515Z.r115.a1.4c9ba206b419`. [SHA256SUMS.txt](https://github.com/Hazernit/operator-complex-python/releases/download/v0.4.0-dev.20261219T174515Z.r115.a1.4c9ba206b419/SHA256SUMS.txt). Оба ожидаемых Linux-архива найдены. Проверка `grep Linux SHA256SUMS.txt | sha256sum -c -` дала два OK.

| Суффикс файла | SHA-256 | Записей tar |
|---|---|---:|
| new-interface-Linux-x64.tar.gz | `f0f6ea4ab385dae2ff9e498c87fbb2230e325d6d22f0c019f5df715c8cf6281a` | 349 |
| launcher-v0.1.0-Linux-x64.tar.gz | `ef60eca44a3d35e93820eb5547dde813088edcabcb7b0918d14c43277a1ccbc3` | 226 |

Проверены RELEASE_INFO, исполняемые биты, манифест, demo_platforms.json, три примера, libpython3.12.so и libcoreclr.so. При запуске пакетов не требовались исходники или установка Python/.NET. Системный Python на хосте присутствовал. ldd для обоих ELF и Qt xcb с библиотеками комплекта не выявил отсутствующих зависимостей. Хост предоставляет glibc, libstdc++, GL/EGL, XCB и графический сеанс. Суммы подтверждают совпадение файлов со списком выпуска. В метаданных Desktop стоит unsigned_beta.

## Ошибки и следующие действия

- **P0 для сценария «открыть Launcher и начать»**. [#102](https://github.com/Hazernit/operator-complex-python/issues/102) и [#39](https://github.com/Hazernit/operator-complex-python/issues/39). Распаковать оба архива рядом и открыть Launcher без аргументов. Получается checked без Desktop. Нужна согласованная точка входа для пары пакетов. Для разработки P0 не выявлено.
- **P1**. Запустить Launcher второй раз при открытом первом окне. Получаются два независимых процесса. Согласовать поведение и добавить межпроцессную проверку в [#102](https://github.com/Hazernit/operator-complex-python/issues/102).
- **P1**. [#130](https://github.com/Hazernit/operator-complex-python/issues/130), [PR #134](https://github.com/Hazernit/operator-complex-python/pull/134). Открыть НРТК в 1440×900 при 100%. В правой панели текст «18.0 / 30.0» требует 134 px при доступных 127 px. Обрезка последней цифры видна в исходниках и DEV. Перепроверить исправление на том же размере и в воспроизведении.
- **P2**. Проверить интерактивный Wayland, масштабирование, чистую VM, установку/обновление/откат/удаление, длительную сессию и альтернативные менеджеры файлов. Провести отдельную приёмку штатного REST/WS provider и встроенной панели после интеграции.
- **P3**. Автоматизировать нативный сценарий двух распакованных компонентов в CI с сохранением ready, исходов и снимков.

**UNVERIFIED** также остаются визуальная проверка каждой комбинации контролов и разрешений, произвольные внешние CSV, все варианты системных диалогов, две одновременные передачи управления, аппаратное отключение сети, минимальная ОС без установленного Python, Windows и macOS. Нельзя закрывать [#55](https://github.com/Hazernit/operator-complex-python/issues/55), [#89](https://github.com/Hazernit/operator-complex-python/issues/89) и [#90](https://github.com/Hazernit/operator-complex-python/issues/90) на основании Linux-прогона.

## Решение для команды

1. **Использовать Linux как основную среду разработки — да**, с отдельными проверками релизов под другие ОС.
2. **Desktop без ручной установки зависимостей — да для DEV на этом хосте**. Из исходников автоматизированы venv и pip после подготовки системных компонентов.
3. **Launcher самостоятельно находит Desktop — нет**. С заданной точкой входа весь переход проходит.
4. **Открыть без терминала — да**, напрямую через Run в GNOME Files.
5. **Работают совместно** локальные модели, интерфейс и записи, настроенный Launcher и Desktop, тестовый HTTP/WS-драйвер и Qt, React и отдельный WebEngine, ROS 2 и Gazebo отдельно от приложения.
6. **Автоматизации мешают** отсутствие штатной привязки пакетов, общей установки и защиты между экземплярами.
7. **Разработку можно продолжать**. До обещания запуска одной кнопкой устранить P0, затем проверить оба P1. Изменения функциональности и архитектуры в эту приёмку не входят.
