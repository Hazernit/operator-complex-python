# TO-BE — целевая архитектура

[← Каталог и сопоставление](../README.md) · [Редактируемый комплект diagrams.net](../operator-complex.drawio)

Отличайте принятое решение о границах от реализации. Пунктирные блоки — план или предложение; пунктирные связи — ожидаемая либо частичная интеграция. Реальное оборудование, удалённое управление и автоматическое исполнение маршрутов не входят в эти планы.

## 1. Общая архитектура

Единый Desktop, два профиля установки и разделённые контуры.

[Открыть SVG в полном размере](./01-architecture.svg)

![Общая архитектура](./01-architecture.svg)

- #175: протокол ввода выбран, но реализация и допуск ещё не утверждены.
- Шлюз/ретранслятор — вариант проектирования для согласования, не готовый компонент.

**Основания:** [`docs/SYSTEM_ARCHITECTURE.md`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/docs/SYSTEM_ARCHITECTURE.md) · [`docs/ADR-001-component-architecture.md`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/docs/ADR-001-component-architecture.md) · [`docs/ADR-191-route-decision.md`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/docs/ADR-191-route-decision.md) · [#175](https://github.com/Hazernit/operator-complex-python/issues/175) · [#104](https://github.com/Hazernit/operator-complex-python/issues/104) · [#100](https://github.com/Hazernit/operator-complex-python/issues/100).

## 2. Управление учебной моделью

Отдельный проект ограниченного ручного опыта #175 — только виртуальная среда.

[Открыть SVG в полном размере](./02-control.svg)

![Управление учебной моделью](./02-control.svg)

- Проектная схема: USB HID, шлюз и виртуальный ручной опыт ещё не реализованы.
- Ввод не проходит через FastAPI или Web. Пороги и интерфейс требуют отдельной приёмки.

**Основания:** [#175](https://github.com/Hazernit/operator-complex-python/issues/175) · [#176](https://github.com/Hazernit/operator-complex-python/issues/176) · [#178](https://github.com/Hazernit/operator-complex-python/issues/178) · [#180](https://github.com/Hazernit/operator-complex-python/issues/180) · [`docs/ADR-175-single-lesson-observation.md`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/docs/ADR-175-single-lesson-observation.md) · [`docs/ADR-117-virtual-acceptance.md`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/docs/ADR-117-virtual-acceptance.md).

## 3. Телеметрия и история

Согласованный информационный контур; исходники и аналитика изолированы.

[Открыть SVG в полном размере](./03-telemetry.svg)

![Телеметрия и история](./03-telemetry.svg)

- Устаревшие/частичные данные не заменяются синтетическими значениями.
- Объединение транспорта только после согласования контрактов; SSE не утверждён в текущей архитектуре.

**Основания:** [`docs/SYSTEM_ARCHITECTURE.md`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/docs/SYSTEM_ARCHITECTURE.md) · [`docs/dashboard-v1.md`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/docs/dashboard-v1.md) · [`docs/dashboard-v2.md`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/docs/dashboard-v2.md) · [`docs/ADR-175-single-lesson-observation.md`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/docs/ADR-175-single-lesson-observation.md) · [`docs/ADR-191-route-decision.md`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/docs/ADR-191-route-decision.md) · [#195](https://github.com/Hazernit/operator-complex-python/issues/195) · [#196](https://github.com/Hazernit/operator-complex-python/issues/196).

## 4. Сетевое взаимодействие

Разделение учебного ввода, наблюдения и жизненного цикла.

[Открыть SVG в полном размере](./04-network.svg)

![Сетевое взаимодействие](./04-network.svg)

- #175 не разрешает удалённые стенды или реальное оборудование.
- SSE, многопользовательский сервер и внешний ретранслятор — отдельные решения, не включены в текущий план.

**Основания:** [#175](https://github.com/Hazernit/operator-complex-python/issues/175) · [#176](https://github.com/Hazernit/operator-complex-python/issues/176) · [`docs/runtime-v1.md`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/docs/runtime-v1.md) · [`docs/SYSTEM_ARCHITECTURE.md`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/docs/SYSTEM_ARCHITECTURE.md) · [`docs/ADR-001-component-architecture.md`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/docs/ADR-001-component-architecture.md).

## 5. Маршруты и учебная навигация

Принятый ADR-191: сначала проверить доказательства, затем рассматривать расширения.

[Открыть SVG в полном размере](./05-navigation.svg)

![Маршруты и учебная навигация](./05-navigation.svg)

- Accepted ADR-191 утверждает границы, не готовность функций #195–198.
- Assisted требует приёмки Manual и нового решения; Automatic остаётся исследованием.

**Основания:** [`docs/ADR-191-route-decision.md`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/docs/ADR-191-route-decision.md) · [`docs/ARCHITECTURE_ROADMAP.md`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/docs/ARCHITECTURE_ROADMAP.md) · [#195](https://github.com/Hazernit/operator-complex-python/issues/195) · [#196](https://github.com/Hazernit/operator-complex-python/issues/196) · [#197](https://github.com/Hazernit/operator-complex-python/issues/197) · [#198](https://github.com/Hazernit/operator-complex-python/issues/198).

## 6. Сбои и восстановление

Предложение ADR-219: раздельная готовность Desktop и урока.

[Открыть SVG в полном размере](./06-failures.svg)

![Сбои и восстановление](./06-failures.svg)

- ADR-219 — предложение Team Lead; Issue #219 заблокирован, не реализовано как целое.
- Отказ USB/ввода учебного опыта #175 требует отдельного согласованного протокола.

**Основания:** [`docs/ADR-219-simulation-runtime-diagnostics.md`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/docs/ADR-219-simulation-runtime-diagnostics.md) · [`docs/runtime-v1.md`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/docs/runtime-v1.md) · [#219](https://github.com/Hazernit/operator-complex-python/issues/219) · [#105](https://github.com/Hazernit/operator-complex-python/issues/105) · [#175](https://github.com/Hazernit/operator-complex-python/issues/175).

## 7. Модули и зависимости кода

Компонентная архитектура ADR-001; дальнейшие границы по контрактам.

[Открыть SVG в полном размере](./07-code.svg)

![Модули и зависимости кода](./07-code.svg)

- Не предполагается обязательный Go, Kubernetes или микросервисы для Desktop.
- Web сохраняет автономное чтение; интерфейс занятия согласуется отдельно.

**Основания:** [`docs/ADR-001-component-architecture.md`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/docs/ADR-001-component-architecture.md) · [`docs/SYSTEM_ARCHITECTURE.md`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/docs/SYSTEM_ARCHITECTURE.md) · [`docs/TECH_STACK.md`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/docs/TECH_STACK.md) · [`docs/ADR-115-simulation-studio.md`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/docs/ADR-115-simulation-studio.md) · [#100](https://github.com/Hazernit/operator-complex-python/issues/100) · [#104](https://github.com/Hazernit/operator-complex-python/issues/104).

## 8. Целевое развёртывание

Общий мастер, два профиля, один Desktop; остальное по составу и проверкам.

[Открыть SVG в полном размере](./08-deployment.svg)

![Целевое развёртывание](./08-deployment.svg)

- Windows/WSL и Apple Silicon/VM — кандидаты, не обещание готовой поставки.
- Отдельное расширение Simulation; обязательная проверка отката и сохранности данных.

**Основания:** [`docs/SYSTEM_ARCHITECTURE.md`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/docs/SYSTEM_ARCHITECTURE.md) · [`docs/COMPONENT_READINESS.md`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/docs/COMPONENT_READINESS.md) · [`docs/runtime-v1.md`](https://github.com/Hazernit/operator-complex-python/blob/026c3eda7fe607708a488614b956c8b285fb8b57/docs/runtime-v1.md) · [#100](https://github.com/Hazernit/operator-complex-python/issues/100) · [#101](https://github.com/Hazernit/operator-complex-python/issues/101) · [#103](https://github.com/Hazernit/operator-complex-python/issues/103) · [#106](https://github.com/Hazernit/operator-complex-python/issues/106) · [#107](https://github.com/Hazernit/operator-complex-python/issues/107) · [#108](https://github.com/Hazernit/operator-complex-python/issues/108) · [#109](https://github.com/Hazernit/operator-complex-python/issues/109).

