# AS-IS — текущая реализация

[← Каталог и сопоставление](../README.md) · [Редактируемый комплект diagrams.net](../operator-complex.drawio)

Срез ветки main: [`026c3ed`](https://github.com/Hazernit/operator-complex-python/commit/026c3eda7fe607708a488614b956c8b285fb8b57). Схемы основаны на статическом чтении кода, не на новом нативном прогоне.

## 1. Общая архитектура

Десктоп автономен; разделы наблюдения, симуляции и архива не смешиваются.

[Открыть SVG в полном размере](./01-architecture.svg)

![Общая архитектура](./01-architecture.svg)

- Физические платформы не подключены. FastAPI не управляет моделями.
- Один процесс Desktop; сервер и Gazebo — опциональные локальные процессы.

**Основания:** [`frontend/desktop/ui.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/frontend/desktop/ui.py) · [`frontend/desktop/dashboard_live.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/frontend/desktop/dashboard_live.py) · [`operator_stub/service.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/operator_stub/service.py) · [`operator_stub/fleet_session.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/operator_stub/fleet_session.py) · [`backend/main.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/backend/main.py) · [`frontend/desktop/recordings_panel.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/frontend/desktop/recordings_panel.py).

## 2. Управление учебной моделью

Два независимых пути: локальный DEMO и жизненный цикл Gazebo.

[Открыть SVG в полном размере](./02-control.svg)

![Управление учебной моделью](./02-control.svg)

- Термины GOTO, управление реальным роботом и UDP не означают готовый сетевой контур.
- Stop в режиме записи останавливает воспроизведение, а не физическую модель.

**Основания:** [`frontend/desktop/ui.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/frontend/desktop/ui.py) · [`operator_stub/service.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/operator_stub/service.py) · [`operator_stub/adapters/mock.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/operator_stub/adapters/mock.py) · [`operator_stub/motion.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/operator_stub/motion.py) · [`operator_stub/fleet_session.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/operator_stub/fleet_session.py) · [`simulation/gazebo/fleet_lesson.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/simulation/gazebo/fleet_lesson.py).

## 3. Телеметрия и история

Три источника состояния с разным происхождением и независимыми курсорами.

[Открыть SVG в полном размере](./03-telemetry.svg)

![Телеметрия и история](./03-telemetry.svg)

- Dashboard v1 ≠ v2; поток Гавани не проходит через FastAPI.
- Web-каталог читает локальные метаданные, а не общий поток управления.

**Основания:** [`operator_stub/service.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/operator_stub/service.py) · [`backend/main.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/backend/main.py) · [`backend/live.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/backend/live.py) · [`operator_stub/dashboard_worker.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/operator_stub/dashboard_worker.py) · [`frontend/desktop/gazebo_lesson.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/frontend/desktop/gazebo_lesson.py) · [`simulation/gazebo/fleet_stream.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/simulation/gazebo/fleet_stream.py) · [`operator_stub/fleet_session.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/operator_stub/fleet_session.py).

## 4. Сетевое взаимодействие

Фактические транспорты в main и локальные границы процессов.

[Открыть SVG в полном размере](./04-network.svg)

![Сетевое взаимодействие](./04-network.svg)

- Нет готового межпроцессного UDP-управления, SSE или сетевого ретранслятора.
- React получает локальный JSON; не является сетевым пультом.

**Основания:** [`operator_stub/service.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/operator_stub/service.py) · [`backend/live.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/backend/live.py) · [`backend/vehicles/router.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/backend/vehicles/router.py) · [`frontend/desktop/dashboard_live.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/frontend/desktop/dashboard_live.py) · [`frontend/desktop/gazebo_lesson.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/frontend/desktop/gazebo_lesson.py) · [`operator_stub/fleet_session.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/operator_stub/fleet_session.py) · [`simulation/gazebo/fleet_lesson.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/simulation/gazebo/fleet_lesson.py).

## 5. Навигация в учебной среде

Локальные DEMO-миссии и отдельные Gazebo-уроки — не один автопилот.

[Открыть SVG в полном размере](./05-navigation.svg)

![Навигация в учебной среде](./05-navigation.svg)

- Waffle использует пакет nav2_minimal_tb3_sim; урок не отправляет команды движения и не запускает Nav2.
- Gazebo не означает реализованное автономное планирование для UAV, UGV и USV.

**Основания:** [`operator_stub/service.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/operator_stub/service.py) · [`operator_stub/motion.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/operator_stub/motion.py) · [`simulation/gazebo/tb3_lesson.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/simulation/gazebo/tb3_lesson.py) · [`simulation/gazebo/README.md`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/simulation/gazebo/README.md) · [`simulation/gazebo/fleet_scene.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/simulation/gazebo/fleet_scene.py) · [`simulation/gazebo/FLEET.md`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/simulation/gazebo/FLEET.md).

## 6. Сбои и остановка

Текущая обработка отказов локальной модели и учебных процессов.

[Открыть SVG в полном размере](./06-failures.svg)

![Сбои и остановка](./06-failures.svg)

- Runtime может сохранять ready после отказа отдельного урока: известная проблема #219.
- Сценарии относятся к учебной среде и не подтверждают отказобезопасность оборудования.

**Основания:** [`frontend/desktop/ui.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/frontend/desktop/ui.py) · [`operator_stub/service.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/operator_stub/service.py) · [`operator_stub/fleet_session.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/operator_stub/fleet_session.py) · [`frontend/desktop/dashboard_live.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/frontend/desktop/dashboard_live.py) · [`operator_stub/dashboard_client.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/operator_stub/dashboard_client.py) · [`docs/ADR-219-simulation-runtime-diagnostics.md`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/docs/ADR-219-simulation-runtime-diagnostics.md).

## 7. Модули и зависимости кода

Главная точка входа, независимое ядро DEMO и дополнительные компоненты.

[Открыть SVG в полном размере](./07-code.svg)

![Модули и зависимости кода](./07-code.svg)

- operator_stub сохраняет совместимые импорты; contracts — спецификации, не сетевой сервис.
- Схема пакетов, а не полный граф всех импортов.

**Основания:** [`frontend/desktop/app.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/frontend/desktop/app.py) · [`frontend/desktop/ui.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/frontend/desktop/ui.py) · [`operator_stub/service.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/operator_stub/service.py) · [`operator_stub/adapters/base.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/operator_stub/adapters/base.py) · [`backend/main.py`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/backend/main.py) · [`launcher/Services/PackagedProvider.cs`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/launcher/Services/PackagedProvider.cs) · [`runtime/RuntimeManager.cs`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/runtime/RuntimeManager.cs).

## 8. Развёртывание сегодня

Desktop работает самостоятельно; Simulation требует подготовленной Ubuntu.

[Открыть SVG в полном размере](./08-deployment.svg)

![Развёртывание сегодня](./08-deployment.svg)

- CI или единичный DEV-прогон не заменяет независимую приёмку на чистой ОС.
- Docker/PostgreSQL не обязательны для локального Desktop.

**Основания:** [`docs/COMPONENT_READINESS.md`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/docs/COMPONENT_READINESS.md) · [`docs/SYSTEM_ARCHITECTURE.md`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/docs/SYSTEM_ARCHITECTURE.md) · [`launcher/Services/DesktopLaunch.cs`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/launcher/Services/DesktopLaunch.cs) · [`runtime/README.md`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/runtime/README.md) · [`simulation/gazebo/README.md`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/simulation/gazebo/README.md) · [`infrastructure/README.md`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/infrastructure/README.md).

