# Матрица готовности Operator Complex

Аудит [#27](https://github.com/Hazernit/operator-complex-python/issues/27) от 19.12.2026 по [`main@3130e91`](https://github.com/Hazernit/operator-complex-python/commit/3130e91b449dfd1878d36cb0f015089e0fa4b282). [Границы и жизненный цикл](SYSTEM_ARCHITECTURE.md) · [Критический путь](TEAM_ROADMAP.md#runtime-path) · [Приёмка этапов](https://github.com/Hazernit/operator-complex-python/issues/109)

Первоначальная проверка охватывала также [галерею #142](https://github.com/Hazernit/operator-complex-python/pull/142). Таблицы ниже учитывают #143, #145–157. Для [#155](https://github.com/Hazernit/operator-complex-python/pull/155) предусмотрена [отдельная визуальная приёмка](KHOKHLOMA_VISUAL_ACCEPTANCE.md). Результаты прежних запусков и CI сохранены со своими SHA.

**Автономный Desktop работает.** Можно проверять компоненты и распакованные DEV-архивы. Для двух установочных профилей пока нет общего мастера, поставляемого хоста Runtime и готового комплекта Simulation. Приёмка установки остаётся отдельной задачей.

## Компоненты и точки интеграции

Статус относится к указанному сценарию. «Реализовано» означает наличие кода и проверки, «частично» — работающую часть с указанным разрывом, «план» — отсутствие реализации в данном срезе. Версии 0.5–1.0 в roadmap обозначают этапы.

| Граница | Факт и доказательство | Что осталось проверить или реализовать |
| --- | --- | --- |
| [Desktop 0.4.0](../pyproject.toml) | **Реализовано** для автономного запуска. [MockAdapter](../operator_stub/adapters/), карта, записи и [совместимые импорты](../tests/test_component_layout.py) | При каждом переносе повторить три входа, wheel вне checkout и smoke распакованного пакета. Внешний источник в корневом `adapters/` пока отсутствует |
| [Launcher 0.1.0](../launcher/OperatorComplex.Launcher.csproj) → Desktop | **Реализовано** для соседнего DEV-комплекта и явного пути. [Python](../tests/test_launcher_ready.py) публикует ready v1, [.NET](../tests/launcher/DesktopLaunchTests.cs) проверяет путь, UUID, отмену, таймаут и ранний выход. [Нативный Linux-прогон #140](qa/desktop-autostart-linux/README.md) выполнен на сборке `4163b07` | **Частично** для [#102](https://github.com/Hazernit/operator-complex-python/issues/102). Проверить передачу окна на Windows и macOS, чтение установленного профиля и наблюдение за сессией. Поиск по пути не проверяет совпадение тегов или хешей |
| [React Web 0.1.0](../frontend/web/package.json) | **Реализовано.** Браузер и [единое окно Qt](../frontend/desktop/README.md) используют один локальный каталог. [Тесты WebEngine](../tests/qt_workspace_recordings.py) проверяют состояние фильтров и экспорт JSON | При отсутствии WebEngine или dist доступно сообщение об ограничении. Проверить на чистых установках |
| [Backend 0.1.0](../backend/pyproject.toml) | **Реализовано.** REST и WebSocket только для чтения. У v1 есть [дополнительное хранилище PostgreSQL](../backend/README.md) и [проверки восстановления](../tests/backend/test_postgres_vehicle_repository.py). У [v2](dashboard-v2.md) отдельный источник simulation | Основной режим автономен. БД устанавливается отдельно. Проверка #10 охватывает v1 |
| [Runtime Manager 0.1.0](../runtime/README.md) | **Частично.** [Контракты v1](runtime-v1.md), библиотека, проверка владения, журнал, [испытание обоих профилей](../tests/runtime-host/check_processes.py) на Linux. Хост запускает настоящий Desktop и тестовые процессы | Встроить менеджер в поставляемый хост, подключить Launcher и провайдеры, проверить восстановление |
| [Simulation](../simulation/README.md) | **Частично.** Из Desktop запускается локальный маятник через отдельно настроенный Backend и Gazebo Harmonic на Linux. [Проверка трёх циклов](../tests/integration/gazebo_pendulum_smoke.py) | Встроенный 3D-вид, каталог и поставка среды остаются в плане. В [отдельной проверке TurtleBot3](research/gazebo-display-baseline-2026-12-19.md) GUI работает, а строгая валидация исходного мира возвращает 255 из-за повторяющихся имён |
| [Установка](../installer/README.md) и обновление | **План.** Упаковка Desktop и Launcher реализована отдельно от мастера | [#103](https://github.com/Hazernit/operator-complex-python/issues/103), [#106](https://github.com/Hazernit/operator-complex-python/issues/106) — выбор профиля, ремонт, отдельное удаление Simulation, сохранность данных, проверенный откат |

## Совместимость и поставка

| Проверяемая пара | Решение на срезе | Условие перехода |
| --- | --- | --- |
| Desktop 0.4.0 ↔ Launcher 0.1.0 одного DEV-тега | Поддержан локальный протокол ready v1. Проверка двух архивов по отдельности не доказывает запуск пары | Сохранить прямой вход, старый Launcher с v1 и отрицательные сценарии. Новую версию сессии проверять через адаптер #97 |
| Dashboard v1 и v2 | v1 сохраняет `fixture` и `recording`. Источник `simulation` обслуживает [отдельная версия v2](../contracts/dashboard/v2/) | Проверять обе версии через [общие примеры и ответы API](../tests/backend/contract_checks.py). Курсоры разных потоков независимы |
| Desktop N ↔ N+1 | **UNVERIFIED**. Пара установочных пакетов для проверки перехода отсутствует | Проверить обе стороны перехода и откат с данными, без загрузки Simulation. Отсутствие расширения допустимо |
| Simulation N ↔ N+1 | **UNVERIFIED**. Пара пакетов отсутствует | Проверять ещё провайдер, API, ресурсы и версии уроков. При несовместимости до активации сохранить N. При отказе после переключения вернуть N вместе с данными |

**Сегодня.** [Preflight](../scripts/release_preflight.py) обнаруживает `new-interface` и `launcher`. [PyInstaller](../scripts/package_desktop.py) собирает Desktop с конфигурацией и примерами, `dotnet publish --self-contained` собирает Launcher. Для Windows x64 и macOS arm64 выпускаются ZIP, для Linux x64 — tar.gz. Сохранять всё содержимое архивов. Сверять `SHA256SUMS.txt`, `RELEASE_INFO.json` и общий DEV-тег с версией Desktop, временем UTC, номером запуска, попыткой и SHA. Имя архива включает компонент, его отдельную версию при наличии, ОС и архитектуру. Старые Beta 0.3/0.4 сохраняются.

**Для следующего комплекта.** [Контракт выпуска](RELEASES.md#контракт-выпуска-исполняемых-компонентов) допускает один версионированный `.csproj` Launcher. Для других распространяемых исполняемых компонентов и при нескольких проектах Launcher требуется явный `release.component.json` с целями, сборкой, точкой входа и проверкой извлечённого файла. Не выпускать пустые пакеты. Метаданные сборки, манифест установленного состава и изменяемый журнал сессии хранить раздельно.

Для Simulation инвентаризировать по ОС и архитектуре среду, плагины, графику, карты, миры, модели, шрифты, декодеры и при необходимости образ гостя. По [#101](https://github.com/Hazernit/operator-complex-python/issues/101) зафиксировать версии, происхождение, размеры, хеши, лицензии и SBOM. Сверить состав двух сборок. Неясные права распространения или обязательная загрузка при первом уроке блокируют поставку. Установку с локального носителя проверять отдельно от офлайн-запуска после установки с загрузкой по согласию.

## Повторная проверка перед демонстрацией

- [Сборка из чистого checkout](../.github/workflows/tests.yml) проверяет Backend и Desktop, хранилище PostgreSQL 16 и совпадение результатов Runtime v1 в Python и .NET. [Отдельный workflow](../.github/workflows/runtime-manager.yml) проверяет библиотеку и дочерние процессы.
- В [девяти разделах Desktop](qa/issue-141-workspace/README.md) проверьте переход от TXT к локальным данным, источник координат и возврат из занятия. Ни «История», ни «Аналитика» не требуют сетевого Dashboard.
- [Учебные документы](training-data-v1.md) остаются предложением. [Модель воспроизведения](../contracts/recorded-playback.md) проверяется отдельно от проигрывателя TXT и от состояний миссии.

## Локальная проверка исходного среза

Ubuntu 24.04.5 x64, Python 3.12.16, PySide6 6.12.1, PyInstaller 6.22.3, SDK .NET 10.0.405. Версии инструментов локальной упаковки отличаются от закреплённых в CI. Проверки приложений выполнены на `3130e91`, для Web указан отдельный SHA. Наборы Python пересекаются.

| Проверка | Результат |
| --- | --- |
| `python -m unittest discover -s tests -v` и `--smoke-test` | 316 тестов без пропусков. Пройдены `main.py`, `-m frontend`, `-m operator_stub` и `main.py --dashboard-fixture` в Qt offscreen |
| `python -m pytest -q tests` с `OPERATOR_INTEGRATION_BACKEND_ROOT` на корень репозитория | Пройден 481 тест, включая [15 интеграционных](DASHBOARD_INTEGRATION_DEMO.md) с эталоном и Backend проекта. Отдельно 4 проверки `tests/backend/contract_checks.py` |
| `dotnet test tests/launcher/OperatorComplex.Launcher.Tests.csproj -c Release` | 38 пройдено без пропусков |
| `python scripts/release_preflight.py` и [сборка Linux](qa/desktop-autostart-linux/README.md#сборка-и-воспроизведение) | Оба распакованных компонента прошли `--verify-bundle` и `--smoke-test`. Первая сборка прошла offscreen без `libxcb-cursor.so.0`. Для X11 библиотека добавлена в окружение сборки, её наличие в новом архиве проверено отдельно |
| Web и отдельный WebEngine на `68e113e`, те же файлы после #140 | Node 24.22.3, 17 Vitest, production build, 27 Playwright в Chromium, 2 проверки URL и Qt WebEngine smoke с программным рендерингом прошли |

**Передача окна вне checkout.** В Xvfb с Openbox трижды открыть `launcher/OperatorComplex.Launcher` без аргументов, нажать «Запустить приложение» и после выхода Launcher закрыть Desktop через Alt+F4. Во всех трёх циклах получен `outcome=ready`, Launcher вышел с кодом 0 при видимом окне Desktop, Desktop завершился с кодом 0. Временный каталог попытки и `desktop.lock` освобождены. В первом цикле повторный прямой запуск при открытом окне вернул 4. Сеанс без D-Bus, без проверки смены системной темы. Это виртуальный дисплей на рабочей машине. Чистая ОС, отключение сети всей машины и установленный профиль в прогон не входили.

<details>
<summary>Идентификаторы локальных архивов для прогона X11</summary>

Локальный тег `v0.4.0-dev.20261219T190858Z.r0.a1.3130e91b449d`. Эти файлы не публиковались. SHA-256 относится только к проверенным архивам.

| Компонент | SHA-256 |
| --- | --- |
| Desktop | `3e0e5df46293a9ae346cb59b6304da3dbc1934f5f0936b0ba9045d580dfc803e` |
| Launcher | `fcd58e422abeefddf9ae49c240b371534a8b7cb5c6aec252525a2695e44ad9eb` |

</details>

## Автоматизация на момент исходного аудита

Ссылки ведут на конкретные прогоны. Для Web приведён запуск после #139 на `68e113e`. На `3130e91` пути Web не менялись.

| Workflow и пример прогона | Охват | За пределами результата |
| --- | --- | --- |
| [Python tests](https://github.com/Hazernit/operator-complex-python/actions/runs/50527591393) · [workflow](../.github/workflows/tests.yml) | Python 3.12 на Ubuntu 24.04, Windows Server 2022 и macOS 15. Qt offscreen без пропусков, три входа, wheel. На Ubuntu также Backend 3.11/3.12, HTTP со схемами, интеграция с двумя серверами, повторы загрузчика | Полный `tests/dashboard_schema_test.py` запускать отдельно. Нативный пользовательский сеанс и штатное сетевое окно здесь не проверяются |
| [Desktop dev releases](https://github.com/Hazernit/operator-complex-python/actions/runs/50527803992) · [workflow](../.github/workflows/desktop-dev.yml) | Preflight, сборка и извлечение, `--verify-bundle` и `--smoke-test` на трёх платформах. На PR только артефакты. Публикация DEV следует за успешным Python CI для push в main | Отдельно запускать `dotnet test` и проверять передачу окна на том же комплекте. Мастер установки, обновление и откат не покрыты |
| [Linux source launcher](https://github.com/Hazernit/operator-complex-python/actions/runs/50527591441) · [workflow](../.github/workflows/linux-launcher.yml) | Ubuntu 22.04 / Python 3.11 и 24.04 / 3.12, bootstrap, повторный запуск и Qt | Запускатель из исходников не подтверждает установку C# Launcher или поддержку Simulation |
| [Web Playwright](https://github.com/Hazernit/operator-complex-python/actions/runs/50526893316) · [workflow](../.github/workflows/web-playwright.yml) | Vitest и Chromium на Ubuntu при изменении `frontend/web/**` или самого workflow | Для изменений только в документации или Qt этот workflow не запускается. Нужны отдельные проверки WebEngine, Edge и озвучивания Narrator |

<a id="profiles"></a>

## Независимая приёмка установленных профилей

Состояние на указанном SHA для [#107](https://github.com/Hazernit/operator-complex-python/issues/107). **BLOCKED** означает, что отсутствует необходимый результат предыдущего этапа. Проверки конечных пакетов **UNVERIFIED** до фактического прогона. Это не оценка прямого Desktop или качества конкретной ОС.

| Целевая ОС | Профиль | Установка | Что требуется для проверки |
| --- | --- | --- | --- |
| Ubuntu 24.04 x64 | Desktop | BLOCKED | Мастер #103 и ярлык #102. [Автозапуск DEV](qa/desktop-autostart-linux/README.md) проверен на другом SHA без мастера |
| Ubuntu 24.04 x64 | Simulation | BLOCKED | Эталонный провайдер с ROS 2 Jazzy и Gazebo Harmonic, локальный комплект и полный каталог |
| Windows 11 x64 | Desktop | BLOCKED | Мастер #103, нативная проверка DPI и Narrator. CI на Windows Server не заменяет стенд |
| Windows 11 x64 | Simulation | BLOCKED | Выделенная WSL 2 — кандидат. Проверить графику, отказ виртуализации и сохранность пользовательских дистрибутивов |
| macOS 15 arm64 | Desktop | BLOCKED | Мастер #103, нативная установка, Retina и системные предупреждения на Apple Silicon |
| macOS 15 arm64 | Simulation | BLOCKED | Реальный Mac по #98. Сравнить Linux ARM64 VM, нативный путь, QEMU и локальный headless с выводом в Desktop. Выбор графики и поддержка пока UNVERIFIED |

Для актуальной macOS arm64 добавить отдельные прогоны по [#109](https://github.com/Hazernit/operator-complex-python/issues/109). Ubuntu 22.04 ограничена проверкой исходного запускателя до расширения заявленной поддержки.

Для каждой строки фиксировать SHA, версии, хеш пакета, ОС и оборудование, проверяющего, пороги и фактические измерения, доказательство и действие при сбое. Для **PASS** нужны две чистые установки, пять холодных запусков и десять циклов запуска и выхода без оставшихся процессов или VM. Проверить работу без внешней сети и кеша разработчика, перезагрузку, отказы, ремонт, откат, удаление расширения и доступ к записям. Для Simulation обязателен весь каталог. Сохранять отдельные протоколы с результатами PASS, FAIL, BLOCKED или UNVERIFIED. Следующий рубеж — три раздельных решения по [#108](https://github.com/Hazernit/operator-complex-python/issues/108).
