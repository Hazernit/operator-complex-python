# Архив исследования Simulation Studio — A, B и C

**Единая точка входа для разработчиков, преподавателей и команды презентации.** 20.12.2026. Исследовательский Epic [#115](https://github.com/Hazernit/operator-complex-python/issues/115).

Исследования A/B приняты в [#169](https://github.com/Hazernit/operator-complex-python/pull/169), C — в [#187](https://github.com/Hazernit/operator-complex-python/pull/187). Эта страница фиксирует доказательства и историю, а не утверждает архитектуру или состав релиза. [ADR-115](../../ADR-115-simulation-studio.md) сохраняет статус Proposed до отдельного решения. Наблюдения относятся к указанным стендам и не подтверждают физическую приёмку.

## Дополнение к A–C. Маршруты и препятствия

20.12.2026 · [RFC #191](https://github.com/Hazernit/operator-complex-python/issues/191) · [исходный срез 2e34eb0](https://github.com/Hazernit/operator-complex-python/commit/2e34eb0c981a435d9d317f31e0c989dd7a1d1828) · [обсуждение изменений](https://github.com/Hazernit/operator-complex-python/pulls?q=is%3Apr+191+in%3Abody). Архитектурные границы приняты с условиями по [ADR-191](../../ADR-191-route-decision.md). Историческая опись A–C ниже сохранена.

- [Ревью на 649cf37 и план](ROUTE_REVIEW.md), [проверка БЭК](experiments/route-review/USV_PROBE.md), [два плана и одна запись](experiments/route-review/README.md#replay), [PR #193](https://github.com/Hazernit/operator-complex-python/pull/193).
- [Исследование](ROUTE_DECISION_RESEARCH.md), [проект ADR-191](../../ADR-191-route-decision.md), [аудит кода](ROUTE_CODE_AUDIT.md), [распределение ответственности и схемы](ROUTE_ARCHITECTURE.md).
- [Сравнение технологий](ROUTE_TECHNOLOGIES.md), [30 контрольных сценариев](ROUTE_SCENARIOS.md), [повтор вычислений](experiments/route-review/README.md), [результат](experiments/route-review/result.json), [пример истории](experiments/route-review/decision-example.json).
- [Макет Khokhloma для открытия локально](route-review.html), [вид карты](../../presentations/research/media/route-ground.png), [профиль высоты](../../presentations/research/media/route-air.png), [два кадра и выступление для #86](../../presentations/research/ROUTE_DECISIONS.md).
- [Опись дополнения](ROUTE_MANIFEST.tsv) содержит размеры и SHA-256 материалов, кроме самой описи и трёх изменяемых страниц навигации. Независимая проверка участником проекта и решение Team Lead ожидаются.

## Независимый аудит Gazebo MVP и исторических критериев #5

20.12.2026 · [Технический аудит и предложения по этапам](gazebo-mvp-audit/README.md) · [Протокол и воспроизведение](gazebo-mvp-audit/EXPERIMENTS.md) · [Материалы для #86](gazebo-mvp-audit/PRESENTATION-86.md).

Проверены закрытие #5, остатки в #194, офлайн-разбор Waffle и границы принятой учебной архитектуры. Отдельно повторены два гражданских лабораторных опыта и пересчитан архив «Гавани». Предложения адресованы существующим карточкам. Основание аудита — снимок [9efa8812b7ee](https://github.com/Hazernit/operator-complex-python/commit/9efa8812b7ee785949f5d73503c85d05acafe37f).

## 1. История и неизменяемые снимки

| Этап | Содержание | Версия источника |
|---|---|---|
| A | Обзор симуляторов, первоначальные бенчмарки, MuJoCo, качество моделей, архитектурные альтернативы | [Снимок A](https://github.com/Hazernit/operator-complex-python/tree/e389f76aa15b4b3a68f1f3f11ed87669565151cd/docs/research/simulation-studio) |
| B | Webots, Isaac Sim, Clover2, 24 публикации, сравнение графики и ресурсов, профили ОС | [Снимок B](https://github.com/Hazernit/operator-complex-python/tree/cdb642ab617464c894d8a8f9680742ee4d70e040/docs/research/simulation-studio) |
| C | Модульная установка, пресеты, совместное наличие и переключение движков, контракты и офлайн-поставка | [Снимок C](https://github.com/Hazernit/operator-complex-python/tree/49695e6abd4a6a00020b1619a773bc8a2a3f67a8/docs/research/simulation-studio) |
| A+B+C | Принятый снимок документации, экспериментов и материалов защиты | [Коммит main](https://github.com/Hazernit/operator-complex-python/commit/2030c241634df19c0bdebde994b21e22eebe7dc4) · [ZIP исходников всего репозитория](https://github.com/Hazernit/operator-complex-python/archive/2030c241634df19c0bdebde994b21e22eebe7dc4.zip) |

[Главная страница исследования](README.md) содержит краткие выводы. Полный список 134 зафиксированных файлов (133 в двух исследовательских каталогах и ADR) с размерами, Git blob SHA и неизменяемыми ссылками — [FILE_MANIFEST.tsv](FILE_MANIFEST.tsv). Манифест фиксирует именно снимок выше; последующие изменения не переписывают эту инвентаризацию. Git blob SHA — идентификатор содержимого Git, не обычный SHA-256 файла.

## 2. Где читать и проверять решения

| Вопрос | Источники |
|---|---|
| Почему Gazebo | [Сравнение 11 решений](SIMULATORS_COMPARISON.md), [научный обзор](SCIENTIFIC_REVIEW.md), [матрица архитектуры](DECISION_MATRIX.md) |
| Почему ранний пилот Webots | [Webots](WEBOTS_RESEARCH.md), [матрица B](STAGE_B_MATRIX.md), [сопоставимые серии](experiments/paired/README.md) |
| Что даёт NVIDIA / OpenUSD | [Isaac Sim](ISAAC_SIM_RESEARCH.md), [качество изображения](VISUAL_QUALITY_RESEARCH.md), [эксперимент USD](experiments/usd/README.md) |
| Что взять у Clover | [Разбор видео](CLOVER_COMPARISON.md), [Clover2 и Advanced CloverSim](CLOVER2_RESEARCH.md), [аудит исходников](experiments/clover2/README.md) |
| Ресурсы и поддержка ОС | [Требования](RESOURCE_REQUIREMENTS.md), [профили](CROSS_PLATFORM_PROFILES.md), [совместимость компонентов](MODULE_COMPATIBILITY.md) |
| Единый установщик и пресеты | [Основное исследование C](MODULAR_INSTALLATION_RESEARCH.md), [установщики и лицензии](INSTALLER_TECHNOLOGIES.md), [границы Runtime v1](MODULE_CONTRACT_AUDIT.md) |
| Проверка достоверности моделей | [Q0–Q5](MODEL_QUALITY_STANDARD.md), [валидация](experiments/validation-example/README.md), [проверка импорта](experiments/import-check/README.md) |
| Записи и Replay | [Запись и воспроизведение](RECORDING_AND_REPLAY.md) |
| Принятие решения и задачи | [ADR-115](../../ADR-115-simulation-studio.md), [архитектура](PROPOSED_ARCHITECTURE.md), [дорожная карта](PROPOSED_ROADMAP.md), [черновики задач](PROPOSED_ISSUES.md) |

## 3. Измерения: не только итоговые цифры

- A: [первичные бенчмарки и команды](experiments/bench/README.md), [данные](experiments/bench/results/), [проверка частичного источника](experiments/partial-source/README.md).
- B: [практический протокол](experiments/paired/README.md), [CSV/JSON/JSONL](experiments/paired/results/), [анализатор](experiments/paired/analyse.py), [контроль USD](experiments/usd/README.md).
- C: [25 попыток, 4050 наблюдений, 10 переключений, 6 пар](experiments/coexistence/README.md), [сырые доступные таблицы](experiments/coexistence/results/), [пересчёт](experiments/coexistence/recompute.py), [контрольные случаи Python/.NET](experiments/modules/README.md), [результаты](experiments/modules/results.tsv).

Этап C: на подготовленной Ubuntu с Xvfb/Mesa совместный запуск наблюдательных сцен использовал пиковую сумму RSS 1259 МиБ против 840 МиБ Gazebo и 429 МиБ Webots по отдельности. Медиана переключения 3,18 с. 24 успешных попытки и один ожидаемый отказ. Сумма RSS может повторно учитывать общие страницы. Нельзя переносить эти цифры на другие сцены, GPU и ОС. ROS-мост в параллельной серии, полный продуктовый установщик, аппаратная графика и нативная симуляция на Windows/macOS не подтверждены этим экспериментом.

## 4. Для презентации

[Исследовательские слайды и скриншоты](../../presentations/research/README.md) · [модульная установка](../../presentations/research/MODULES.md) · [выжимка](../../presentations/research/SIMULATION_RESEARCH_BRIEF.md) · [выступление и ответы](../../presentations/research/SPEECH.md).

- [Фактические окна Gazebo и Webots](../../presentations/research/media/modules-live.png).
- [Схема модулей (редактируемый SVG)](../../presentations/research/media/modules-architecture.svg).
- [Сравнение ресурсов (редактируемый SVG)](../../presentations/research/media/modules-cost.svg).
- [Генератор графиков](../../presentations/research/media/modules_figures.py).
- [Все материалы и изображения](../../presentations/research/media/).

Графики — измерения, архитектура и макет — предложения. Не выдавать их за готовый пользовательский компонент.

## 5. Полнота резервного хранения

В Git сохранены исходные документы, компактные исходные данные, скрипты, графики и избранные снимки. В зафиксированном дереве нет полных PDF/HTML-отчётов, XLSX-книг, MP4-демонстраций или ZIP локальных комплектов этапов A/B/C. Они должны храниться в приватном архиве проекта, а не только на одном компьютере. Ссылка на частное хранилище не публикуется в публичном репозитории.

Обязательный перечень для архивирования на исходной машине:
- исходные комплекты A, B и C целиком, не только текущая редакция;
- PDF, Markdown, HTML со всеми ресурсами, Excel с формулами, протоколы и полные исходные журналы/кадры;
- исходники макетов, редактируемые схемы, изображения, видео и комплект презентации;
- архив каждого этапа, SHA-256, инвентарный список с размером и датой, инструкция воспроизведения;
- проверка распаковки, контрольных сумм и открытия отчётов; загрузка копии в приватную папку проекта с проверкой доступности.

Не помещать в публичный Git секреты, персональные данные, приватные пути и ресурсы с непроверенными правами. Не удалять оригиналы до проверки резервной копии. Отдельно фиксировать то, что не удалось перенести.

## 6. Правило последующих исследований

Каждый новый эксперимент должен иметь версию исходников, среду, входные данные, результаты, команды воспроизведения, ограничения, ссылки на PR/Issue и независимую проверку. Добавлять в каталог новые разделы, сохранять прежние версии через Git, не заменять сырой результат только диаграммой или итоговым текстом. Архитектурное утверждение — отдельное действие.
