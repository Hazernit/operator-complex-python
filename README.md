# Единый операторский комплекс — этап разработки 0.5 (desktop runtime 0.4)

> [!IMPORTANT]
> **[📋 ДОСКА ЗАДАЧ ПРОЕКТА — открыть Active Sprint](https://github.com/users/Hazernit/projects/2/views/2)**
>
> **[Мои открытые задачи](https://github.com/Hazernit/operator-complex-python/issues?q=is%3Aissue+is%3Aopen+assignee%3A%40me)** · [By Assignee — задачи по исполнителям](https://github.com/users/Hazernit/projects/2/views/5) · [Как пользоваться доской](#как-пользоваться-доской-задач)
>
> Войдите в GitHub, найдите свой логин и начните с задач в **Todo** текущего спринта.

> 🗺️ **[Атлас архитектуры: AS-IS и TO-BE — 16 схем](docs/architecture-diagrams/README.md)** · [Текущая реализация](docs/architecture-diagrams/as-is/README.md) · [Целевой проект](docs/architecture-diagrams/to-be/README.md)

## Как пользоваться доской задач

Для Team Lead: [регламент и автоматическая сверка Issues](docs/ISSUE_MANAGEMENT.md). События и расписание по умолчанию показывают изменения без записи; включение автоматической записи требует явного решения владельца.

### Вкладки доски

| Вкладка | Что в ней находится | Когда открывать |
| --- | --- | --- |
| [**Active Sprint**](https://github.com/users/Hazernit/projects/2/views/2) | Открытые задачи, выделенные в текущую рабочую очередь (метка `pool:active`). | Каждый раз перед началом работы. |
| [**Full Board**](https://github.com/users/Hazernit/projects/2/views/3) | Полная доска по статусам: текущие, будущие и завершённые задачи проекта. | Чтобы видеть общую картину и найти задачи вне текущей очереди. |
| [**Roadmap**](https://github.com/users/Hazernit/projects/2/views/4) | Задачи с назначенной вехой (Milestone), план по версиям и этапам. | Чтобы понимать, к какому релизу относится работа. |
| [**By Assignee**](https://github.com/users/Hazernit/projects/2/views/5) | Открытые задачи по исполнителям; совместная карточка может быть видна у нескольких человек. | Чтобы найти все свои задачи, в том числе будущие. |
| [**QA & Review**](https://github.com/users/Hazernit/projects/2/views/6) | Открытые задачи в статусе In review. | Для проверки результата, тестирования и приёмки. |
| [**Research**](https://github.com/users/Hazernit/projects/2/views/7) | Исследования и эксперименты с меткой `stage:research`. | Для изучения и сравнения технологий; не означает разрешение на внедрение. |

### Статусы задач

| Статус | Значение | Что делать участнику |
| --- | --- | --- |
| ⚪ **Backlog** | Резерв, работа на будущее. | Не начинать без согласования перехода в активную очередь. |
| 🔵 **Todo** | Задача готова к началу. | Проверить описание, зависимости, допуск и критерии приёмки. |
| 🟡 **In progress** | Задача в работе. | Вести работу и сообщать о прогрессе или препятствиях. |
| 🟣 **In review** | Результат готов к проверке. | Приложить ссылку на PR или другие артефакты, результаты тестов и ограничения. |
| 🔴 **Blocked** | Есть препятствие, без устранения которого работа не продолжается. | Написать причину в Issue, указать что или кто разблокирует работу. |
| 🟢 **Done** | Работа проверена и принята. | Закрытие после подтверждения Team Lead. |

**Обычный путь:** Backlog → Todo → In progress → In review → Done. При блокере работа приостанавливается. После устранения препятствия согласуйте возвращение в Todo или In progress; если ревью выявило недочёты, верните задачу в работу.

Важно: меняйте статус в **самой Issue**. Для блокера по текущему регламенту выберите Backlog и метку `status:blocked` — на доске предусмотрена колонка Blocked. Не закрывайте Issue и не переводите карточку в Done до приёмки. Active Sprint показывает только открытые задачи с `pool:active`: завершённые ищите в Full Board.

### Приоритеты и версии

| Приоритет | Значение |
| --- | --- |
| 🔴 **P0** | Критический: наивысший приоритет, требуется для разблокировки или приёмки важной работы. |
| 🟠 **P1** | Высокий: важная задача текущего или ближайшего этапа. |
| 🟡 **P2** | Средний: плановая разработка и улучшения. |
| ⚪ **P3** | Низкий: необязательные улучшения или исследования. |

- **Target Version / Milestone** — целевая версия проекта (например, v0.6, v0.7 или v1.0); это не статус и не дата сдачи.
- **Ongoing** — постоянная обязанность без отдельной целевой версии. **Research** — исследование без утверждённой версии.
- Метки `pool:active` и `pool:backlog` разделяют текущую очередь и резерв. Назначение исполнителя или высокий приоритет сами по себе не разрешают начинать резервную задачу.
- Метка `requires-approval` означает, что для реализации требуется отдельное решение Team Lead. Подготовка согласованного исследования или документа возможна в пределах самой Issue.

### Как найти свою задачу и начать работу

1. Откройте [By Assignee](https://github.com/users/Hazernit/projects/2/views/5) или [Мои открытые задачи](https://github.com/Hazernit/operator-complex-python/issues?q=is%3Aissue+is%3Aopen+assignee%3A%40me) после входа в GitHub.
2. В [Active Sprint](https://github.com/users/Hazernit/projects/2/views/2) можно добавить к текущему фильтру `assignee:ВАШ_ЛОГИН` (например, `assignee:Ssonamy`). Чтобы видеть задачи всех участников, уберите только персональный фильтр.
3. Откройте карточку по названию или номеру `#123`. **Assignees** — исполнители, **Labels** — метки, **Milestone / Target Version** — этап разработки; описание содержит ожидаемый результат, зависимости и критерии приёмки.
4. Выберите доступную задачу в Todo по своему направлению и приоритету. При начале работы установите **In progress** в Issue.
5. Если задача заблокирована, опишите препятствие в комментарии и сообщите руководителю. Если результат готов, добавьте PR, тесты, логи или скриншоты по критериям и установите **In review**.
6. После проверки Team Lead подтверждает результат и завершение. Если нужны исправления, продолжите работу в In progress.

### Дополнительные возможности GitHub Projects

| Элемент | Для чего нужен |
| --- | --- |
| Строка фильтра | Временно ограничить отображение по исполнителю, статусу, меткам и другим полям, не меняя сами задачи. |
| **View** | Настроить поля, группировку, сортировку и отображение текущей вкладки. |
| **Insights** | Посмотреть статистику и графики по проекту. |
| **Workflows** | Настроить автоматизацию доски; общие правила меняет ответственный за проект. |
| **Add status update** | Опубликовать общий статус проекта, а не статус отдельной задачи. |
| **New view** | Создать дополнительное представление доски; не нужно для обычной работы участника. |

**Полезные ссылки:** [Все открытые Issues](https://github.com/Hazernit/operator-complex-python/issues?q=is%3Aissue+is%3Aopen) · [Активный пул Issues](https://github.com/Hazernit/operator-complex-python/issues?q=is%3Aissue+is%3Aopen+label%3A%22pool%3Aactive%22) · [Backlog Issues](https://github.com/Hazernit/operator-complex-python/issues?q=is%3Aissue+is%3Aopen+label%3A%22pool%3Abacklog%22) · [Milestones — план релизов](https://github.com/Hazernit/operator-complex-python/milestones) · [Дорожная карта по ролям и версиям](docs/TEAM_ROADMAP.md) · [Правила внесения изменений](CONTRIBUTING.md) · [Еженедельная отчётность #25](https://github.com/Hazernit/operator-complex-python/issues/25) · [Технический журнал недели #234](https://github.com/Hazernit/operator-complex-python/issues/234).

**Issues — не только ошибки:** это также задачи, улучшения, исследования и планы. Метка `bug` означает ошибку, `stage:` — этап, `status:` — состояние. При расхождении статуса карточки и меток уточните состояние у Team Lead; автоматизация синхронизации отдельно рассматривается в [PR #190](https://github.com/Hazernit/operator-complex-python/pull/190).

### Ветки репозитория и первый вклад

| Ветки | Назначение |
| --- | --- |
| `main` | Основная актуальная версия проекта. |
| `feature/*`, `fix/*`, `docs/*`, `test/*`, `ci/*`, `qa/*` | Рабочие ветки для конкретных изменений. |
| `codex/*`, `integration/*`, `review/*` | Рабочие, интеграционные и проверочные ветки. |
| `archive/*`, `version/*`, `old`, `develop/technical` | Архивные, сохранённые или отдельные технические линии; не используйте их по умолчанию. |
| `weekly-reports` | Автоматическая отчётность. |

Начинайте с актуальной `main` и отдельной ветки согласованной задачи. Не удаляйте чужие ветки без проверки владельца и связанных PR. Если «Мои открытые задачи» пусто или нет прав на запись, обратитесь к @Hazernit. Не начинайте чужую задачу без согласования: выберите небольшой проверяемый результат, приложите его в Issue или PR и получите ревью.

> [!IMPORTANT]
> **Презентации и выступления:** [Актуальные материалы (PPTX, PDF, DOCX) и история редакций](docs/presentations/README.md) · [Постоянная задача #86](https://github.com/Hazernit/operator-complex-python/issues/86). Статус и последняя принятая редакция — на странице материалов.


| **Проект 4. Единый операторский комплекс** | [![Отчёт за текущую неделю](https://raw.githubusercontent.com/Hazernit/operator-complex-python/refs/heads/weekly-reports/week.svg)](https://github.com/Hazernit/operator-complex-python/tree/weekly-reports) |
| :---: | :---: |
| [Участники проекта — список ФИО в Google Таблицах](https://docs.google.com/spreadsheets/d/1Cy7BPlP-4MaFKriTcPAysUTcuEQMEclteKEDpK4UyWw/edit#gid=0) | [Посмотреть отчёт](https://github.com/Hazernit/operator-complex-python/tree/weekly-reports) · [Скачать PDF](https://github.com/Hazernit/operator-complex-python/raw/refs/heads/weekly-reports/report.pdf?download=1)<br>[Отчёт команды (Excel)](https://github.com/Hazernit/operator-complex-python/raw/refs/heads/weekly-reports/team.xlsx?download=1) · [Задачи (Excel)](https://github.com/Hazernit/operator-complex-python/raw/refs/heads/weekly-reports/tasks.xlsx?download=1) |

> **Этап разработки 0.5:** переход к гибридной компонентно-модульной структуре. [ADR-001: границы и правила миграции](docs/ADR-001-component-architecture.md). Текущий desktop runtime и опубликованные беты остаются 0.4/0.3; резервные каталоги не означают готовые сервисы. Архив исходного состояния: [archive/v0.4-old](https://github.com/Hazernit/operator-complex-python/tree/archive/v0.4-old).

**[Методичка стажёра](docs/INTERN_PLAYBOOK.md) · [Задачи по ролям и версиям](docs/TEAM_ROADMAP.md)**

**[Приёмка 0.5](docs/qa/roadmap-05.md)** · [веха и принятый объём](https://github.com/Hazernit/operator-complex-python/milestone/1) · [миграция Desktop](docs/qa/desktop-migration-51/) · [три источника и воспроизведение](docs/qa/recorded-missions-4-8.md) · [Gazebo и ROS 2](docs/qa/gazebo-5-50/). Для проверки без сервера выполните `python main.py --smoke-test` из настроенного окружения. Команда `python -m adapters ugv` выводит фиксированную запись без запуска симулятора.

**Исследования и эксперименты:** [Единый архив Simulation Studio — A, B и C](docs/research/simulation-studio/ARCHIVE_INDEX.md) · [Сравнение симуляторов и модульная установка](docs/research/simulation-studio/README.md) · [Материалы к защите](docs/presentations/research/README.md).

**Технологии и обучение:** [стек по направлениям](docs/TECH_STACK.md) · [новая схема архитектуры](docs/SYSTEM_ARCHITECTURE.md) · [Launcher](launcher/README.md) · [установщик](installer/README.md) · [DevOps](infrastructure/README.md). Python, TypeScript, C#, Go и C++ вводятся постепенно для практики командной разработки, тестирования и выпуска ПО; новые технологии пока не означают готовые функции.

[![Python tests](https://github.com/Hazernit/operator-complex-python/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/Hazernit/operator-complex-python/actions/workflows/tests.yml)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-blue)
![Development](https://img.shields.io/badge/status-active%20development-informational)

**Учебный прототип единого рабочего места оператора БПЛА (UAV), наземных роботов/НРТК (UGV) и безэкипажных катеров (USV/БЭК)**. Написан на Python и PySide6. Нужен для разработки UI, команд, телеметрии, маршрутов и сценариев до подключения реальных платформ.

> Desktop работает автономно с учебной симуляцией, демонстрационными датчиками и записями. Отдельный [локальный Backend на FastAPI](backend/README.md) возвращает учебный снимок Dashboard v1. Для запуска Desktop сервер не требуется.
>
> **Безопасность:** кнопка **СТОП** останавливает локальную модель; это не аппаратная аварийная остановка физического робота.

[Критерии виртуальных испытаний трёх платформ](docs/ADR-117-virtual-acceptance.md) · Проект решения для обсуждения. Согласование моделей и сквозные испытания ещё предстоят.

**[Установка из DEV](installer/README.md)** · [Мастер подготовки](docs/RUNTIME_PREPARATION.md) · [Сверка паспорта модели](docs/model-passports/README.md)

В разделе «История» и на странице гавани можно повторно открыть локальную запись JSONL. Для разбора занятия симулятор не нужен. При потере одного датчика две другие модели продолжают обновляться. Пропущенные измерения отмечены отдельно.

**Учебная гавань на Ubuntu 24.04** · В установленном комплекте выберите Simulation или откройте **3D-симуляция → Гавань · 3D** из Desktop. Для этого нужны Gazebo Harmonic и ROS 2 Jazzy. Трёхмерная сцена открывается в штатном клиенте Gazebo. Состав моделей, наблюдение за датчиками, пауза и запись занятия доступны в Qt. [Подготовка среды и проверка](simulation/gazebo/FLEET.md) · [Настройка моделей и временные критерии](docs/TRAINING_MODELS.md)

<!-- readme-gallery:start -->
<!-- sha256: e823a7cdfe658d9142e0732c2eea1c059d0947c6a420eb59b417bcda0477f5cd -->
![Скриншот нового рабочего пространства 0.4](docs/readme-gallery/overview-1440x900.png)

[Карта и датчики](docs/readme-gallery/sensors.png) · [Телеметрия](docs/readme-gallery/telemetry.png) · [Подробное руководство](docs/PROTOTYPE_GUIDE.md) · [Задачи проекта](https://github.com/Hazernit/operator-complex-python/issues)

### Окна и дизайн интерфейса

| [Запуск приложения](launcher/README.md) | [Веб-панель учебных записей](frontend/web/README.md) |
| :---: | :---: |
| [![Проверки перед запуском Desktop](docs/readme-gallery/launcher.png)](docs/readme-gallery/launcher.png) | [![Сводка и график длительности записей](docs/readme-gallery/web.png)](docs/readme-gallery/web.png) |
| Перед открытием рабочего окна Launcher показывает ход проверок. | На вкладке «Обзор» можно сравнить длительность записей. Фильтры и отчёты открываются в отдельных разделах. |

<details>
<summary><b>Рабочее окно</b> · Датчики и телеметрия</summary>

При смене вкладки боковые панели остаются на месте. В центре можно посмотреть карту с данными записи или таблицу показателей.

| Датчики | Телеметрия |
| :---: | :---: |
| ![Карта и шкала воспроизведения](docs/readme-gallery/sensors.png) | ![Показатели и единицы измерения](docs/readme-gallery/telemetry.png) |

</details>

<details>
<summary><b>Веб-панель</b> · Отчёт по записи и настройки в узком окне</summary>

В браузере можно выбрать учебную запись и скачать её показатели в JSON. В узком окне параметры записи располагаются друг под другом.

![Отчёт по выбранной записи](docs/readme-gallery/report.png)

| История записей | Настройки панели |
| :---: | :---: |
| <img src="docs/readme-gallery/history.png" width="235" alt="Фильтры и история в узком окне"> | <img src="docs/readme-gallery/settings.png" width="235" alt="Число записей на странице и выбор графика"> |

</details>
<!-- readme-gallery:end -->

## Скачать приложение — DEV и две бета-версии

**Автоматические DEV-сборки:** [Releases → prereleases](https://github.com/Hazernit/operator-complex-python/releases) · [статус сборки](https://github.com/Hazernit/operator-complex-python/actions/workflows/desktop-dev.yml) · [формат версий и пакетов](docs/RELEASES.md#автоматические-dev-сборки-из-main). После успешных тестов каждого push в `main` CI собирает Windows x64, macOS Apple Silicon и Linux x64. DEV — экспериментальные сборки, Beta остаются отдельными.

### Linux x64 · готовая DEV-сборка

В [Releases](https://github.com/Hazernit/operator-complex-python/releases) выберите один DEV-тег и скачайте `*-new-interface-Linux-x64.tar.gz` и `SHA256SUMS.txt`. Сверьте SHA-256 по имени файла и распакуйте архив целиком. В GNOME Files откройте папку `OperatorComplexNewInterface`, нажмите правой кнопкой на одноимённый исполняемый файл и выберите **«Запустить» (Run)**. Оставьте рядом каталог `_internal`. На Ubuntu 24.04 x64 для этого не понадобились терминал, root или установка Python.

Приветственное окно распространяется отдельно в `*-launcher-v0.1.0-Linux-x64.tar.gz`. Распакуйте оба архива выпуска с автообнаружением в одну папку, откройте `launcher/OperatorComplex.Launcher` и нажмите **«Запустить приложение»**. После проверки манифеста Launcher дождётся готовности Desktop и закроется. .NET входит в пакет. Для прежних DEV-сборок доступен [запуск с явным путём](launcher/README.md#linux-x64). AppImage, DEB и ярлык меню пока не поставляются.

**Обе редакции уже опубликованы** в [GitHub Releases](https://github.com/Hazernit/operator-complex-python/releases) и доступны независимо друг от друга. **Technical 0.3** сохраняет техническое представление, **New Interface 0.4** предлагает новый рабочий интерфейс. Пока это **два отдельных направления**, а не замена старой функциональности новым дизайном.

| Редакция | Windows 10/11 x64 | macOS Apple Silicon |
| --- | --- | --- |
| **Technical 0.3 — Beta 1** | [Скачать EXE + BAT в ZIP](https://github.com/Hazernit/operator-complex-python/releases/download/v0.3.0-beta.1/OperatorComplex-v0.3.0-beta.1-Windows-x64.zip) | [Скачать APP в ZIP](https://github.com/Hazernit/operator-complex-python/releases/download/v0.3.0-beta.1/OperatorComplex-v0.3.0-beta.1-macOS-arm64.zip) |
| **New Interface 0.4 — Beta 1** | [Скачать EXE + BAT в ZIP](https://github.com/Hazernit/operator-complex-python/releases/download/v0.4.0-beta.1/OperatorComplex-v0.4.0-beta.1-Windows-x64.zip) | [Скачать APP в ZIP](https://github.com/Hazernit/operator-complex-python/releases/download/v0.4.0-beta.1/OperatorComplex-v0.4.0-beta.1-macOS-arm64.zip) |

На **Windows** полностью распакуйте ZIP и запускайте `OperatorComplex.exe` / `Start-OperatorComplex.bat` для Technical либо `OperatorComplexNewInterface.exe` / `Start-OperatorComplexNewInterface.bat` для New Interface. Не переносите EXE отдельно от остальных файлов. На **Mac с Apple Silicon** (macOS 14.4+) распакуйте ZIP и откройте `OperatorComplex.app` либо `OperatorComplexNewInterface.app`. **Python отдельно устанавливать не нужно.** Для Intel Mac готового пакета пока нет.

Для каждой версии есть [страница релиза Technical](https://github.com/Hazernit/operator-complex-python/releases/tag/v0.3.0-beta.1) и [страница релиза New Interface](https://github.com/Hazernit/operator-complex-python/releases/tag/v0.4.0-beta.1) с `SHA256SUMS.txt`. Не путайте архивы приложений в **Assets** с автоматически созданными архивами **Source code**, содержащими только исходники.

**Ограничения беты:** исходные Windows ZIP Beta 1 пока не прошли отдельный подтверждённый запуск на пользовательском Windows-компьютере (будущие сборки проверяются в Windows CI); macOS-пакеты не нотариализованы Apple. Возможны предупреждения SmartScreen/Gatekeeper. Оба приложения используют **демонстрационные данные**, а не управляют физическими роботами.

### Как собрать и опубликовать следующую бету через GitHub Actions

1. **Сначала внесите изменения** и проверьте их через Pull Request: `develop/technical` — исходники Technical 0.3; `main` — исходники New Interface 0.4. Убедитесь, что нужные изменения уже в соответствующей ветке.
2. Откройте [**Actions → Desktop beta packages**](https://github.com/Hazernit/operator-complex-python/actions/workflows/desktop-betas.yml), нажмите **Run workflow** и оставьте ветку запуска workflow **`main`** (там лежат инструменты сборки). Исходники нужной редакции workflow заберёт автоматически.
3. Выберите **`edition`** и укажите **новый, ещё не существующий `tag`**:

   | Редакция | edition | Пример следующего тега | Откуда собирается |
   | --- | --- | --- | --- |
   | Technical | `technical` | `v0.3.0-beta.2` | `develop/technical` |
   | New Interface | `new-interface` | `v0.4.0-beta.2` | `main` |

4. Нажмите **Run workflow**. GitHub соберёт приложения на **Windows x64 и macOS Apple Silicon**, проверит ресурсы и GUI-запуск готовых `.exe`/`.bat`/`.app` и создаст архивы. **Только после успешной проверки обеих ОС** будет опубликован новый **Pre-release** с ZIP и `SHA256SUMS.txt`.
5. Перейдите в [**Releases**](https://github.com/Hazernit/operator-complex-python/releases), откройте выпуск с новым тегом и проверьте наличие **двух ZIP** (Windows и macOS) и контрольных сумм. Предыдущие версии остаются доступными; **повторно использовать тег Beta 1 или перезаписывать старый Release нельзя**.

**Нужно только протестировать сборку без публикации?** Изменения в инструментах упаковки проверяются в Pull Request: workflow собирает обе редакции и сохраняет проверенные ZIP как временные **Actions artifacts**, но **не создаёт Release**. Ручная команда **Run workflow**, напротив, предназначена для **выпуска новой беты**.

**Обновление приложения:** при появлении новой беты пользователь пока скачивает свежий ZIP из Releases и заменяет прежнюю версию вручную. **Встроенного автообновления нет.** Подробности и ограничения: [инструкция по релизам](docs/RELEASES.md) и [документация сборок](docs/BETA_RELEASES.md).

## Что реализовано, а что ещё нет

| Возможность | Состояние в этой редакции | Что важно знать |
| --- | --- | --- |
| Окно оператора на PySide6 | ✅ Прототип | Список платформ, поиск, карточки и общие органы управления |
| БПЛА, НРТК и БЭК | ✅ Локальные модели | Обзор выбранной платформы и «Общая карта» с фильтрами трёх локальных моделей |
| Ручное управление / WASD / маршруты | ✅ В симуляции | Инерция моделей, запуск, пауза, продолжение и отмена маршрута |
| LiDAR, сонар, эхолот | ✅ Демонстрационные данные | Синтетические показания, не измерения реального оборудования |
| Импорт TXT/CSV | ✅ | Воспроизведение записи без отправки команд роботу |
| Предупреждения и offline/stale | ✅ Для локальной модели | Нет аппаратного подтверждения состояния |
| Windows/macOS-запускатели | ✅ Исходники | `.bat` добавлены из 0.3; реальные сценарии установки на Windows ещё требуют проверки |
| FastAPI · Dashboard v1 | ✅ Локальное чтение | [Запуск и проверка](backend/README.md) · `GET /api/v1/vehicles` на `127.0.0.1` без БД |
| WebSocket · Dashboard v1 | ✅ Локальное чтение | Учебный поток с курсором, повтором и resync. В Qt доступен локальный сеанс Dashboard |
| Постоянное хранение | ⏳ В разработке | [Отдельный этап #3](https://github.com/Hazernit/operator-complex-python/issues/3) |
| ROS 2 / Gazebo | Учебный стенд Ubuntu | Маятник и гавань. Одометрия через ros_gz или прямой канал Gazebo |
| Физические платформы | Нет подключения | До испытаний с ответственными командами используется симулятор |

## Быстрый запуск из исходников

Для готового приложения см. [Linux x64 DEV и бета-сборки Windows/macOS](#скачать-приложение--dev-и-две-бета-версии).

Ниже описан **запуск именно из исходного кода** (текущая ветка `main` — New Interface 0.4; техническая редакция развивается отдельно в [`develop/technical`](https://github.com/Hazernit/operator-complex-python/tree/develop/technical)). Сначала склонируйте проект:

```bash
git clone https://github.com/Hazernit/operator-complex-python.git
cd operator-complex-python
```

HTTPS подходит для публичного чтения без настройки SSH. Если проект уже склонирован, зайдите в его корневую папку — повторно клонировать не нужно.

### Способ 1 — запускатели проекта (рекомендуется)

| ОС | Запускатель | Как запустить | Подготовка Python |
| --- | --- | --- | --- |
| **Windows 10/11, 64-bit** | [`run-windows.bat`](run-windows.bat) — специализированный; [`run-python-project.bat`](run-python-project.bat) — универсальный | Дважды щёлкните BAT в корне исходников или выполните команду ниже | Может найти или скачать подходящий Python, создать `.venv` и установить зависимости |
| **macOS** | [`run.command`](run.command) | Двойной щелчок или `sh run.command` | Требуется установленный `python3`; `bootstrap.py` подбирает Python ≥3.11, создаёт `.venv` и ставит зависимости |
| **Linux** | [`run-linux.sh`](run-linux.sh) | `sh run-linux.sh` из корня исходников или `sh /путь/к/проекту/run-linux.sh` из любого каталога | Требуется установленный Python ≥3.11; `bootstrap.py` создаёт и повторно использует `.venv`, устанавливает зависимости; системные библиотеки Qt устанавливаются отдельно |

**Windows — специализированный запускатель** (CMD или PowerShell, в корне проекта):

```powershell
.\run-windows.bat
```

**Windows — универсальный запускатель** (альтернатива, не нужно запускать оба файла):

```powershell
.\run-python-project.bat
```

Универсальный BAT определяет зависимости и доступные точки входа Python-проекта. Если появится меню, для этого приложения выберите **`main.py`**. Подробности: [устройство универсального запускателя](docs/universal-launcher.md).

**macOS — штатный запускатель:**

```bash
sh run.command
```

Его можно открыть и двойным щелчком по `run.command`. Скрипт вызывает `bootstrap.py`; альтернативный способ запустить тот же процесс:

```bash
python3 bootstrap.py
```

При необходимости путь к Python задаётся переменной `OPERATOR_PYTHON`, например `OPERATOR_PYTHON=python3.12 sh run.command`. **`run.command` проверяет наличие команды `python3`,** поэтому на macOS она должна быть доступна в PATH.

**Linux — запускатель из исходников:**

```bash
sh run-linux.sh
```

Запускатель работает и из другого каталога: укажите полный путь к `run-linux.sh`. Он вызывает существующий `bootstrap.py`, который создаёт `.venv` **в папке проекта** и повторно использует готовое окружение. При необходимости выберите Python явно: `OPERATOR_PYTHON=python3.11 sh run-linux.sh`. Прямой запуск `python3 bootstrap.py` также доступен.

Для обычного GUI нужен работающий сеанс **Wayland или X11**. Запускатель выбирает его по переменным окружения, а явно заданный `QT_QPA_PLATFORM` сохраняет; например, `QT_QPA_PLATFORM=xcb sh run-linux.sh` выбирает X11/XWayland. Если графического сеанса нет, запускатель сообщает об этом. Проверить интерфейс без видимого окна или только подготовить окружение можно так:

```bash
QT_QPA_PLATFORM=offscreen sh run-linux.sh --smoke-test
sh run-linux.sh --setup-only
```

На Ubuntu 24.04 с системным Python 3.12 проверьте наличие `python3.12-venv`. Если создание окружения прервалось из-за `ensurepip`, после установки пакета переименуйте оставшуюся неполную `.venv` и повторите запуск. Для X11 при сообщении об отсутствии `libxcb-cursor.so.0` нужен пакет `libxcb-cursor0`. Устанавливайте только недостающие зависимости. Это относится к исходникам.

**Сам Python и системные библиотеки Qt не устанавливаются автоматически.** При ошибках запускатель выводит диагностику `venv`/`ensurepip`, `pip` или фактически отсутствующих библиотек Qt; для известных библиотек приводит названия пакетов Debian/Ubuntu. Установите необходимые пакеты средствами своего дистрибутива. Например, для создания окружения в Debian/Ubuntu может потребоваться `python3-venv` либо пакет `venv` для выбранной версии Python.

Проверено в [Linux source launcher CI](https://github.com/Hazernit/operator-complex-python/actions/workflows/linux-launcher.yml) на **Ubuntu 22.04 / Python 3.11** и **Ubuntu 24.04 / Python 3.12**: чистая установка, повторный запуск без доступа к индексу пакетов, пути с пробелами, произвольный рабочий каталог и реальные smoke-тесты `offscreen`, X11/Xvfb и Wayland/Weston. Это **запуск из исходников**, готовые Linux AppImage/DEB не выпускаются в рамках этой задачи ([Issue #20](https://github.com/Hazernit/operator-complex-python/issues/20)).

При первом запуске из исходников обычно нужен интернет для установки Python-зависимостей. Окружение `.venv` создаётся **на каждом компьютере отдельно** и не хранится в Git. Запускатели из исходников отличаются от `Start-*.bat` внутри готовых Windows ZIP: последние запускают уже упакованный EXE без установки Python.

**Важно для Windows:** BAT-файлы выполняют код и при необходимости загружают Python с проверкой SHA-256 — используйте доверенные исходники. Автоматизированная проверка готовых Windows EXE/BAT через CI уже существует, однако **полный сценарий первоначальной установки Python через исходные BAT** требует отдельной проверки на чистой системе.

### Способ 2 — ручная установка Python и запуск

Для ручного способа на всех платформах нужен **Python 3.11 или новее**, работающий `venv`, `pip` и зависимости из проекта. Установка ROS 2 **не требуется** для локального прототипа.

**macOS** (Terminal, из корня проекта):

```bash
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python main.py
```

Можно устанавливать зависимости и из `requirements.txt`, как в исходной инструкции:

```bash
python -m pip install -r requirements.txt
```

Если `.venv` уже подготовлена, повторный запуск на macOS/Linux не требует её активации:

```bash
.venv/bin/python main.py
```

**Windows 10/11** (CMD, из корня проекта; установленный Python должен быть доступен как `py` или `python`):

```bat
py -3 -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -e .
python main.py
```

Для **PowerShell** вместо активации из CMD используйте:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

В PowerShell можно обойтись **без активации**, обращаясь к интерпретатору окружения напрямую:

```powershell
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe main.py
```

Если на Windows нет `py`, но есть `python` версии 3.11+, создайте окружение через `python -m venv .venv`. Если PowerShell блокирует `Activate.ps1`, не меняйте глобальные политики безопасности: используйте прямой вызов `.venv\Scripts\python.exe`.

**Linux** (терминал, из корня проекта):

```bash
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python main.py
```

Для Linux могут потребоваться дополнительные системные библиотеки Qt. Если `venv`, Qt или графический плагин не запускается, проверьте ошибку установки/запуска и пакеты своей ОС; не все headless-серверы имеют графическую среду. Временно тестировать GUI без дисплея можно с `QT_QPA_PLATFORM=offscreen`, но это не обычный графический запуск.

**Альтернативная точка входа** после установки зависимостей:

```bash
python -m operator_stub
```

Для Windows она также работает внутри активированного окружения. Важно: команды этого раздела запускают **исходники выбранной Git-ветки**, а не загружают бинарник из GitHub Releases.

## Как пользоваться

1. Выберите платформу слева. **На карте отображается выбранная платформа**; её маршрут и состояние независимы от других.
2. Управляйте кнопками или клавишами **W/A/S/D** (доступны также Ц/Ф/Ы/В) — только в режиме учебной симуляции. **Пробел/Esc** — программный STOP.
3. Добавляйте точки на карте, запускайте, приостанавливайте и продолжайте маршрут в режиме миссии.
4. В разделе «Датчики» загружайте тестовые записи из [`examples/`](examples/): `lidar-room.txt`, `sonar-route.txt`, `mixed-route.txt`.
5. Используйте «Телеметрия»/«События» для просмотра текущих данных. Значения `0`, «нет данных», «offline» и «устарело» различаются.

**Подробности:** [динамика трёх платформ, карты, клавиатура, TXT, предупреждения, настройки](docs/PROTOTYPE_GUIDE.md) · [формат датчиков](docs/sensor-format.md) · [модели движения](docs/model-notes.md).

## Архитектура

**Реализовано в desktop 0.4:**

```text
Локальные Mock-платформы / TXT-записи
             │
             ▼
Сервис симуляции и модель состояния (operator_stub/)
             │
             ▼
PySide6 UI: список, карта, телеметрия, миссии, датчики
```

**Отдельные компоненты.** [Launcher](launcher/README.md) открывает Desktop из распакованного комплекта. [FastAPI](backend/README.md) отдаёт учебные данные по REST и WebSocket. Обмен с таблицей Qt проверяет [интеграционный тест](docs/DASHBOARD_INTEGRATION_DEMO.md). [React](frontend/web/README.md) читает локальный каталог записей. Основное окно сохраняет автономный запуск.

## Развитие архитектуры — этап 0.5

В [едином окне Desktop](docs/qa/issue-141-workspace/README.md) доступны локальные модели и TXT. В DEV-комплекте разделы «История» и «Аналитика» используют локальную React-панель. На Linux с настроенным провайдером можно открыть [занятие с маятником Gazebo](simulation/README.md) в разделе «3D-симуляция». На экране видна проекция координаты груза.

[Библиотека Runtime Manager](runtime/README.md) и [контракты Runtime v1](docs/runtime-v1.md) проверяются отдельно. Общий мастер установки двух профилей Desktop и Simulation и подключение менеджера к штатному Launcher остаются в плане. Работа с физическим оборудованием в [#27](https://github.com/Hazernit/operator-complex-python/issues/27) не входит.

[Архитектура](docs/SYSTEM_ARCHITECTURE.md) · [Матрица готовности и CI](docs/COMPONENT_READINESS.md) · [Критический путь](docs/TEAM_ROADMAP.md#runtime-path) · [История решений](docs/ARCHITECTURE_ROADMAP.md)

## План разработки

Работа четырёх направлений ведётся параллельно по согласованным контрактам. Подробные задачи и критерии готовности — [GitHub Issues](https://github.com/Hazernit/operator-complex-python/issues).

| Направление | Ветка | Ближайшая цель |
| --- | --- | --- |
| Backend и контракты | [`feature/backend`](https://github.com/Hazernit/operator-complex-python/tree/feature/backend) | VehicleTelemetry/VehicleCommand/Mission/MissionEvent, FastAPI, WebSocket, БД |
| Адаптеры и симуляторы | [`feature/adapters`](https://github.com/Hazernit/operator-complex-python/tree/feature/adapters) | 3 mock-процесса, затем UGV+LiDAR/odometry/safety в Gazebo |
| Визуализация | [`feature/dashboard`](https://github.com/Hazernit/operator-complex-python/tree/feature/dashboard) | Все 3 платформы одновременно, REST/WebSocket/live-данные |
| Миссии и интеграция | [`feature/missions`](https://github.com/Hazernit/operator-complex-python/tree/feature/missions) | Waypoints, статусы, события, нормальные и аварийные сценарии |

Этапы: **контракты → независимая разработка → три источника на карте → обратный канал команд → сквозные миссии → реальные платформы**. Выполнение любого этапа нужно подтверждать тестами и демонстрацией, а не только наличием файла.

## Версии и история

| Ссылка | Содержание | Назначение |
| --- | --- | --- |
| [`main`](https://github.com/Hazernit/operator-complex-python/tree/main) | Новый UI 0.4 + запускатели из 0.3 | Актуальная разработка |
| [`version/v0.3`](https://github.com/Hazernit/operator-complex-python/tree/version/v0.3) · [`snapshot/v0.3`](https://github.com/Hazernit/operator-complex-python/tree/snapshot/v0.3) | Предыдущий прототип | Историческая версия |
| [`version/v0.4-new-interface`](https://github.com/Hazernit/operator-complex-python/tree/version/v0.4-new-interface) · [`snapshot/v0.4-new-interface`](https://github.com/Hazernit/operator-complex-python/tree/snapshot/v0.4-new-interface) | Новый UI до объединения запускателей | Зафиксированный снимок |

`version/*` предназначены для просмотра/сравнения. Их **не нужно сливать обратно в `main`**. `snapshot/*` — Git-теги, **не GitHub Releases**. Работа команды идёт через Pull Requests в защищённую `main`.

## Тестирование и качество

Из корня проекта, после установки зависимостей:

```bash
python -m unittest discover -s tests -v
python main.py --smoke-test
```

Проверка скриншотов на системе с работающим Qt: `python scripts/capture_workspace.py` (создаёт локальные файлы `output/screenshots/`, которые не коммитятся автоматически).

Проверка исходников: [Python tests](https://github.com/Hazernit/operator-complex-python/actions/workflows/tests.yml) на **Windows, macOS и Ubuntu**. Текущий строгий CI требует успешных GUI-тестов **без пропусков**; ранее встречавшиеся 76 скрытых `skipped` устранены. Проверка **готовых бинарников** выполняется отдельно в [Desktop beta packages](https://github.com/Hazernit/operator-complex-python/actions/workflows/desktop-betas.yml). Детали расследования и история результатов: [docs/recording-loader-ci-investigation.md](docs/recording-loader-ci-investigation.md) и [docs/ui-validation.md](docs/ui-validation.md).

Linux-запускатель дополнительно проверяется в [Linux source launcher](https://github.com/Hazernit/operator-complex-python/actions/workflows/linux-launcher.yml): ShellCheck, shell-тесты, создание и повторное использование `.venv`, полный набор тестов без пропусков и три графических режима. Локальная проверка оболочки: `sh -n run-linux.sh` и `python3 scripts/test_linux_shell.py`; проверка реального приложения без дисплея: `QT_QPA_PLATFORM=offscreen sh run-linux.sh --smoke-test`.

## Документы и работа над проектом

- [CONTRIBUTING.md](CONTRIBUTING.md) — ветки, PR, правила безопасной командной работы.
- [GITHUB_SETUP.md](GITHUB_SETUP.md) — доступ участников и защита `main` (репозиторий **уже создан**).
- [docs/PROTOTYPE_GUIDE.md](docs/PROTOTYPE_GUIDE.md) — техническое руководство по интерфейсу, карте, датчикам и динамике.
- [docs/design-system.md](docs/design-system.md) · [docs/ui-audit.md](docs/ui-audit.md) · [docs/ui-validation.md](docs/ui-validation.md) — интерфейс и доказательства проверок.
- [docs/universal-launcher.md](docs/universal-launcher.md) — Windows-запускатели из исходников и ограничения.
- [docs/RELEASES.md](docs/RELEASES.md) · [docs/BETA_RELEASES.md](docs/BETA_RELEASES.md) — публикация двух редакций, сборки GitHub Actions и обновления.
- [docs/REPOSITORY_AUDIT_PLAYBOOK.md](docs/REPOSITORY_AUDIT_PLAYBOOK.md) — постоянный стандарт глубокого аудита.
- [docs/IMPROVEMENT_BACKLOG.md](docs/IMPROVEMENT_BACKLOG.md) — незавершённые и подтверждённые улучшения.

Не коммитьте виртуальные окружения, секреты, реальные идентификаторы/данные оборудования и приватные SSH-ключи. Для отчёта об ошибке указывайте шаги воспроизведения, ожидаемое/фактическое поведение и ОС/Python/Qt.
