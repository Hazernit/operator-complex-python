# Дорожная карта команды — Operator Complex 0.5–1.0

**Единая страница для всей команды:** задачи, ответственные, технологии, целевые версии и переходы к GitHub Issues.

> [!IMPORTANT]
> Базовый план от 07.12.2026 дополнен 19.12.2026 по #27. Версии обозначают целевые этапы разработки. Фактические назначения, сроки и критерии приёмки сверяйте в Issues. Имена в таблицах будущих работ остаются предложениями до назначения. Для работ с робототехникой разрешены только учебные записи и виртуальные примеры.

**Решение о приёмке 20.12.2026.** Согласованный объём шести задач [вехи 0.5](https://github.com/Hazernit/operator-complex-python/milestone/1) принят. [Протокол приёмки](qa/roadmap-05.md) фиксирует доказательства. Независимые проверки #1, #5, #8, #50 и #51 остаются в [#194](https://github.com/Hazernit/operator-complex-python/issues/194) до QG-06. База виртуальных занятий сохраняется на Gazebo Harmonic и ROS 2 Jazzy. [Исследования A–C](research/simulation-studio/ARCHIVE_INDEX.md) сохраняют статус предложений в части будущей модульной архитектуры.

[Все открытые Issues](https://github.com/Hazernit/operator-complex-python/issues?q=is%3Aissue+is%3Aopen) · [Технологический стек](TECH_STACK.md) · [Архитектурная схема](SYSTEM_ARCHITECTURE.md) · [Правила разработки](../CONTRIBUTING.md)

<a id="contents"></a>

## Оглавление

- [Как работать с задачами](#как-пользоваться-страницей) · [Карта объединений](#consolidated-issues)
- [1. Frontend — Даниил](#direction-1)
- [2. Backend и контракты — Дмитрий](#direction-2)
- [3. Адаптеры и демонстрационные компоненты — Матвей](#direction-3)
- [4. Gazebo и учебная симуляция — Ssonamy](#direction-4)
- [5. Интеграция и QA — распределённая команда](#direction-5)
- [6. Установщик и выпуск приложения — Дмитрий](#direction-6)
- [7. DevOps и инфраструктура — Дмитрий](#direction-7)
- [8. Управление проектом — Team Lead](#direction-8)
- [9. Общая дорожная карта по версиям](#versions)
  - [Учебный полёт, камеры и реальная платформа](#flight-camera)
  - [Критический путь двух профилей](#runtime-path) · [Матрица готовности](COMPONENT_READINESS.md)
- [10. Распределение ролей](#roles)
- [11. Технологии и образовательная польза](#technologies)

## Как пользоваться страницей

[Методичка стажёра](INTERN_PLAYBOOK.md) задаёт порядок работы. Несколько строк могут относиться к одной задаче. Первый этап #7 использовал локальные фикстуры. Теперь доступны [контракты и проверка с сервером](DASHBOARD_INTEGRATION_DEMO.md). QA #51–55 распределены между действующими участниками. Арсений временно не участвует. Team Lead отвечает за итоговую приёмку.

**[Мои открытые задачи](https://github.com/Hazernit/operator-complex-python/issues?q=is%3Aissue+is%3Aopen+assignee%3A%40me)** · [By Assignee](https://github.com/users/Hazernit/projects/2/views/5) · [Active Sprint](https://github.com/users/Hazernit/projects/2/views/2) · [Backlog](https://github.com/Hazernit/operator-complex-python/issues?q=is%3Aissue+is%3Aopen+label%3A%22pool%3Abacklog%22) · [Milestones](https://github.com/Hazernit/operator-complex-python/milestones).

Исполнители, приоритеты, вехи и текущие статусы меняются в Issues. Не используйте исторические таблицы как поручение или список текущих назначений. Одна карточка может отображаться у нескольких участников. Например, задачи Gazebo и Simulation смотрите в [открытых задачах @Ssonamy](https://github.com/Hazernit/operator-complex-python/issues?q=is%3Aissue+is%3Aopen+assignee%3ASsonamy).

1. Найти своё направление и открыть задачу в Todo из согласованного пула. Проверить целевую версию, исполнителей, зависимости, допуск и критерии приёмки. Новые задачи, смену исполнителя и приоритета согласуйте с Team Lead.
2. При начале работы установите **In progress**. Для задачи с `requires-approval` дождитесь отдельного решения по её объёму. Проверка проекта решения не даёт разрешения на реализацию.
3. Откройте PR из отдельной ветки в `main`, укажите `Refs #номер` и приложите результаты проверок. **In review** означает готовность результата к ревью. Для предложения перехода по частичному PR укажите первой строкой `Work: #номер`. Задача останется открытой. **Done** ставьте после подтверждения всех критериев.
4. Если работа заблокирована, укажите в Issue препятствие и зависимость. В самой Issue выберите **Backlog** и метку `status:blocked`. На доске такой задаче соответствует **Blocked**. Если native-статус и метки разошлись, уточните у Team Lead, не удаляйте сведения о прогрессе.
5. Если у пункта нет Issue, согласовать её создание с Team Lead; не считать пункт назначенной или завершённой задачей. Фактический результат отслеживается в Issues/PR.

После принятия стабильного релиза могут перейти готовые задачи с выполненными зависимостями. Ориентир — не более 20 активных карточек; DEV-сборки переход не запускают. [Постоянные обязанности](https://github.com/Hazernit/operator-complex-python/issues?q=is%3Aissue+is%3Aopen+label%3A%22stage%3Aongoing%22) и [исследования без целевой версии](https://github.com/Hazernit/operator-complex-python/issues?q=is%3Aissue+is%3Aopen+label%3A%22stage%3Aresearch%22) учитываются отдельно.

[Регламент управления задачами и ежедневная проверка Team Lead](ISSUE_MANAGEMENT.md) · [Инструкция по вкладкам и статусам](../README.md#как-пользоваться-доской-задач). Автоматическая сверка по умолчанию read-only; запись требует решения владельца.

<a id="consolidated-issues"></a>

### Куда перенесены задачи

Для каждой строки сначала открывайте карточку из первого столбца. Закрытые карточки хранят исходные критерии, обсуждение и историю вклада; завершённые #50 и #51 сохраняют принятый объём, оставшиеся независимые проверки ведутся в [#194](https://github.com/Hazernit/operator-complex-python/issues/194). Перенос сам по себе не подтверждает приёмку и не означает разрешение возобновлять закрытую работу.

| Текущая Issue | Что проверяем | Исходные карточки |
| --- | --- | --- |
| [#50](https://github.com/Hazernit/operator-complex-python/issues/50) | Воспроизводимость Gazebo и ROS 2 | [#24](https://github.com/Hazernit/operator-complex-python/issues/24), [#30](https://github.com/Hazernit/operator-complex-python/issues/30), [#49](https://github.com/Hazernit/operator-complex-python/issues/49) |
| [#51](https://github.com/Hazernit/operator-complex-python/issues/51) | Миграция и регрессия Desktop | [#18](https://github.com/Hazernit/operator-complex-python/issues/18), [#33](https://github.com/Hazernit/operator-complex-python/issues/33) |
| [#55](https://github.com/Hazernit/operator-complex-python/issues/55) | Веб-панели, единое окно, стабильность и финальная приёмка UI | [#41](https://github.com/Hazernit/operator-complex-python/issues/41), [#42](https://github.com/Hazernit/operator-complex-python/issues/42), [#43](https://github.com/Hazernit/operator-complex-python/issues/43), [#53](https://github.com/Hazernit/operator-complex-python/issues/53), [#141](https://github.com/Hazernit/operator-complex-python/issues/141) |
| [#105](https://github.com/Hazernit/operator-complex-python/issues/105) | Контракты Runtime, запуск и восстановление через Launcher | [#39](https://github.com/Hazernit/operator-complex-python/issues/39), [#97](https://github.com/Hazernit/operator-complex-python/issues/97), [#99](https://github.com/Hazernit/operator-complex-python/issues/99), [#102](https://github.com/Hazernit/operator-complex-python/issues/102) |
| [#107](https://github.com/Hazernit/operator-complex-python/issues/107) | Установка на трёх ОС, автономная работа и доступность | [#56](https://github.com/Hazernit/operator-complex-python/issues/56), [#57](https://github.com/Hazernit/operator-complex-python/issues/57), [#58](https://github.com/Hazernit/operator-complex-python/issues/58), [#89](https://github.com/Hazernit/operator-complex-python/issues/89), [#90](https://github.com/Hazernit/operator-complex-python/issues/90), [#91](https://github.com/Hazernit/operator-complex-python/issues/91) |

<a id="direction-1"></a>

## 1. Frontend — Даниил

**Ответственный:** [@Daniil-Ver-S](https://github.com/Daniil-Ver-S) · **Стек:** Python, PySide6, TypeScript, React, C#, Avalonia, XAML

[Мои открытые Issues](https://github.com/Hazernit/operator-complex-python/issues?q=is%3Aissue+is%3Aopen+assignee%3ADaniil-Ver-S)

| Задача | Ответственный | Версия | Связанные Issues |
| --- | --- | :---: | --- |
| Перенос существующего UI в новую структуру | Даниил | 0.5 | [#51](https://github.com/Hazernit/operator-complex-python/issues/51) |
| Адаптация существующих виджетов | Даниил | 0.5 | [#51](https://github.com/Hazernit/operator-complex-python/issues/51) |
| Сохранение совместимости интерфейса 0.4 | Даниил | 0.5 | [#51](https://github.com/Hazernit/operator-complex-python/issues/51) |
| Разработка Launcher на C# / Avalonia | Даниил | 0.5 | [#38](https://github.com/Hazernit/operator-complex-python/issues/38) |
| Приветственное окно с ФИО команды | Даниил | 0.5 | [#38](https://github.com/Hazernit/operator-complex-python/issues/38) |
| Фактический экран загрузки | Даниил | 0.5 | [#105](https://github.com/Hazernit/operator-complex-python/issues/105) |
| Первая информационная React-панель | Даниил | 0.5 | [#40](https://github.com/Hazernit/operator-complex-python/issues/40) |
| Интеграция React и Qt WebEngine | Даниил | 0.6 | [#55](https://github.com/Hazernit/operator-complex-python/issues/55) |
| Интерфейс истории учебных записей | Даниил | 0.6 | [#55](https://github.com/Hazernit/operator-complex-python/issues/55) |
| Графики и статистика | Даниил | 0.6 | [#55](https://github.com/Hazernit/operator-complex-python/issues/55) |
| Просмотр и экспорт отчётов | Даниил | 0.7 | [#55](https://github.com/Hazernit/operator-complex-python/issues/55) |
| Настройки приложения | Даниил | 0.7 | [#55](https://github.com/Hazernit/operator-complex-python/issues/55) |
| Улучшение производительности UI | Даниил | 0.8 | [#55](https://github.com/Hazernit/operator-complex-python/issues/55) |
| Унификация дизайн-системы | Даниил | 0.9 | [#55](https://github.com/Hazernit/operator-complex-python/issues/55) |
| Финальная проверка интерфейса | Даниил | 1.0 | [#55](https://github.com/Hazernit/operator-complex-python/issues/55) |
| Существующие задачи визуализации: сохранить объём и согласовать с миграцией | Даниил | 0.5 | [#6](https://github.com/Hazernit/operator-complex-python/issues/6), [#7](https://github.com/Hazernit/operator-complex-python/issues/7) |

**Практический опыт:** Desktop- и веб-разработка, C#/.NET, проектирование интерфейсов, интеграция разных технологических стеков.

[↑ К оглавлению](#contents)

---

<a id="direction-2"></a>

## 2. Backend и контракты — Дмитрий

**Ответственный:** [@Hazernit](https://github.com/Hazernit) · **Стек:** Python, Go, SQL, FastAPI, PostgreSQL, Pydantic, SQLAlchemy

[Мои открытые Issues](https://github.com/Hazernit/operator-complex-python/issues?q=is%3Aissue+is%3Aopen+assignee%3AHazernit)

| Задача | Ответственный | Версия | Связанные Issues |
| --- | --- | :---: | --- |
| Проектирование границ Backend | Дмитрий | 0.5 | [#27](https://github.com/Hazernit/operator-complex-python/issues/27), [#34](https://github.com/Hazernit/operator-complex-python/issues/34) |
| Версионирование общих контрактов | Дмитрий | 0.5 | [#1](https://github.com/Hazernit/operator-complex-python/issues/1) |
| Независимые от языка JSON Schema | Дмитрий | 0.5 | [#1](https://github.com/Hazernit/operator-complex-python/issues/1) |
| Базовая структура FastAPI | Дмитрий | 0.5 | [#2](https://github.com/Hazernit/operator-complex-python/issues/2) |
| Конфигурация приложения | Дмитрий | 0.5 | [#34](https://github.com/Hazernit/operator-complex-python/issues/34) |
| API учебных записей | Дмитрий | 0.5 | [#44](https://github.com/Hazernit/operator-complex-python/issues/44) |
| Автоматическая документация OpenAPI | Дмитрий | 0.5 | [#2](https://github.com/Hazernit/operator-complex-python/issues/2) |
| Тестирование API | Дмитрий | 0.5 | [#2](https://github.com/Hazernit/operator-complex-python/issues/2) |
| Подключение PostgreSQL | Дмитрий | 0.6 | [#3](https://github.com/Hazernit/operator-complex-python/issues/3) |
| SQLAlchemy и Alembic | Дмитрий | 0.6 | [#3](https://github.com/Hazernit/operator-complex-python/issues/3) |
| Хранение истории и отчётов | Дмитрий | 0.6 | [#3](https://github.com/Hazernit/operator-complex-python/issues/3) |
| Вспомогательный сервис отчётов на Go | Дмитрий | 0.7 | [#45](https://github.com/Hazernit/operator-complex-python/issues/45) |
| Проверка совместимости Python и Go | Дмитрий | 0.7 | [#45](https://github.com/Hazernit/operator-complex-python/issues/45) |
| Оптимизация запросов к БД | Дмитрий | 0.8 | [#46](https://github.com/Hazernit/operator-complex-python/issues/46) |
| Мониторинг серверных приложений | Дмитрий | 0.9 | [#46](https://github.com/Hazernit/operator-complex-python/issues/46) |
| Финальная проверка Backend | Дмитрий | 1.0 | [#46](https://github.com/Hazernit/operator-complex-python/issues/46) |

**Практический опыт:** Backend-разработка, API, базы данных, модульный монолит, многоязычная архитектура, асинхронное программирование.

[↑ К оглавлению](#contents)

---

<a id="direction-3"></a>

## 3. Адаптеры и демонстрационные компоненты — Матвей

**Ответственный:** [@nefrvpene](https://github.com/nefrvpene) · **Стек:** Python, C++, pytest, CMake

[Мои открытые Issues](https://github.com/Hazernit/operator-complex-python/issues?q=is%3Aissue+is%3Aopen+assignee%3Anefrvpene)

| Задача | Ответственный | Версия | Связанные Issues |
| --- | --- | :---: | --- |
| Аудит существующих Mock-компонентов | Матвей | 0.5 | [#4](https://github.com/Hazernit/operator-complex-python/issues/4) |
| Документирование зависимостей | Матвей | 0.5 | [#4](https://github.com/Hazernit/operator-complex-python/issues/4), [#34](https://github.com/Hazernit/operator-complex-python/issues/34) |
| Адаптация структуры каталогов | Матвей | 0.5 | [#27](https://github.com/Hazernit/operator-complex-python/issues/27), [#34](https://github.com/Hazernit/operator-complex-python/issues/34) |
| Сохранение совместимости локального режима | Матвей | 0.5 | [#4](https://github.com/Hazernit/operator-complex-python/issues/4) |
| Тестирование существующих демонстрационных данных | Матвей | 0.5 | [#4](https://github.com/Hazernit/operator-complex-python/issues/4) |
| Изучение C++ и CMake | Матвей | 0.6 | [#47](https://github.com/Hazernit/operator-complex-python/issues/47) |
| Отдельные учебные примеры на C++ | Матвей | 0.6 | [#47](https://github.com/Hazernit/operator-complex-python/issues/47) |
| Сравнение Python и C++ | Матвей | 0.7 | [#48](https://github.com/Hazernit/operator-complex-python/issues/48) |
| Документирование результатов | Матвей | 0.7 | [#48](https://github.com/Hazernit/operator-complex-python/issues/48) |
| Регрессионное тестирование | Матвей | 0.8–1.0 | [#48](https://github.com/Hazernit/operator-complex-python/issues/48) |

**Практический опыт:** Python, C++, компиляция, управление зависимостями, компонентное проектирование и тестирование.

[↑ К оглавлению](#contents)

---

<a id="direction-4"></a>

## 4. Gazebo и учебная симуляция — Ssonamy

**Ответственный:** [@Ssonamy](https://github.com/Ssonamy) · **Стек:** Ubuntu, ROS 2, Gazebo, C++, CMake, colcon, XML, YAML, SDF, URDF

[Мои открытые Issues](https://github.com/Hazernit/operator-complex-python/issues?q=is%3Aissue+is%3Aopen+assignee%3ASsonamy)

| Задача | Ответственный | Версия | Связанные Issues |
| --- | --- | :---: | --- |
| Исследование совместимости версий Gazebo | Ssonamy, notorious-b-i-g | 0.5 | [#50](https://github.com/Hazernit/operator-complex-python/issues/50) |
| Подготовка учебного окружения | Ssonamy | 0.5 | [#50](https://github.com/Hazernit/operator-complex-python/issues/50) |
| Воспроизводимая установка | Ssonamy | 0.5 | [#50](https://github.com/Hazernit/operator-complex-python/issues/50) |
| Изучение форматов SDF и URDF | Ssonamy | 0.5 | [#50](https://github.com/Hazernit/operator-complex-python/issues/50) |
| Проверка лицензий учебных моделей | Ssonamy | 0.5 | [#50](https://github.com/Hazernit/operator-complex-python/issues/50) |
| Изучение стандартных учебных примеров ROS 2 | Матвей, Ssonamy | 0.6 | [#50](https://github.com/Hazernit/operator-complex-python/issues/50) |
| Изучение CMake и colcon | Матвей, Ssonamy | 0.6 | [#50](https://github.com/Hazernit/operator-complex-python/issues/50) |
| Документирование ограничений симуляции | Ssonamy | 0.7 | [#50](https://github.com/Hazernit/operator-complex-python/issues/50) |
| Проверка воспроизводимости учебной среды | Команда направления | 0.8–1.0 | [#50](https://github.com/Hazernit/operator-complex-python/issues/50) |

<a id="gazebo-05-historical"></a>

### Исторические требования #5 к ручному виртуальному НРТК

В 0.5 приняты наблюдение, запись и разбор полученных данных учебного Waffle. Исторический контур остаётся открытой работой. Статус остальных критериев приведён в [протоколе #5](qa/roadmap-05.md#исторические-требования-5).

| Требование | Вид работы | Условие начала или приёмки |
| --- | --- | --- |
| Граница виртуального управления, применимость `VehicleCommand`, разделение ответственности за обмен и защитную остановку | Архитектурное согласование | Рассмотреть с ответственными за Gazebo, Backend и QA по [#117](https://github.com/Hazernit/operator-complex-python/issues/117) и разделу контрактов [#194](https://github.com/Hazernit/operator-complex-python/issues/194). Назначение этапа реализации зависит от решения |
| Замкнутый ручной контур отдельного занятия с виртуальным НРТК | Дополнительная разработка | После допуска и утверждения контракта. Локальный запуск и запись из [#104](https://github.com/Hazernit/operator-complex-python/issues/104) связаны со сценарием. Разработку самого контура нужно оценить отдельно |
| Отображение заданной и фактической скорости, проверка остановки перед виртуальным препятствием | Дополнительная разработка и испытания | После согласования измерений, порога и поведения при отказе. Приёмка в изолированном симуляторе |
| Повторяемая инструкция и демонстрация ручного контура | Документация и приёмка | После реализации, с входами, журналами, контрольными суммами и независимой проверкой |

**Практический опыт:** Linux, ROS 2, Gazebo, C++, XML, YAML, системы сборки и работа с виртуальной учебной средой.

Другой участник исследования: [@notorious-b-i-g](https://github.com/notorious-b-i-g). Изучение ведётся в изолированной учебной среде.

[↑ К оглавлению](#contents)

---

<a id="direction-5"></a>

## 5. Интеграция и QA — распределённая команда

**Ответственный за QA и приёмку:** [@Hazernit](https://github.com/Hazernit); тестирование компонентов распределено между участниками · **Стек:** Python, TypeScript, SQL, pytest, Playwright, Allure, Postman

[QA #51](https://github.com/Hazernit/operator-complex-python/issues/51) · [#52](https://github.com/Hazernit/operator-complex-python/issues/52) · [#53](https://github.com/Hazernit/operator-complex-python/issues/53) · [#54](https://github.com/Hazernit/operator-complex-python/issues/54) · [#55](https://github.com/Hazernit/operator-complex-python/issues/55)

| Задача | Ответственный | Версия | Связанные Issues |
| --- | --- | :---: | --- |
| Аудит существующих тестов | Матвей | 0.5 | [#51](https://github.com/Hazernit/operator-complex-python/issues/51) |
| Регрессионное тестирование миграции | Матвей | 0.5 | [#51](https://github.com/Hazernit/operator-complex-python/issues/51) |
| Проверка совместимости компонентов | Дмитрий, Матвей | 0.5 | [#34](https://github.com/Hazernit/operator-complex-python/issues/34) |
| Разработка тестовых наборов данных | Матвей | 0.5 | [#51](https://github.com/Hazernit/operator-complex-python/issues/51) |
| Тестирование общих контрактов | @notorious-b-i-g | 0.5 | [#1](https://github.com/Hazernit/operator-complex-python/issues/1) |
| Проверка обработки ошибок приложения | Матвей | 0.5 | [#51](https://github.com/Hazernit/operator-complex-python/issues/51) |
| Тестирование REST API через Postman | @notorious-b-i-g | 0.6 | [#52](https://github.com/Hazernit/operator-complex-python/issues/52) |
| Автоматизация тестирования через pytest | @notorious-b-i-g | 0.6 | [#52](https://github.com/Hazernit/operator-complex-python/issues/52) |
| Тестирование React через Playwright | Даниил | 0.6 | [#55](https://github.com/Hazernit/operator-complex-python/issues/55) |
| Отчётность Allure | Даниил | 0.6 | [#55](https://github.com/Hazernit/operator-complex-python/issues/55) |
| Генеративное тестирование Hypothesis | Матвей | 0.7 | [#54](https://github.com/Hazernit/operator-complex-python/issues/54) |
| Нагрузочное тестирование вспомогательного API | Матвей, Дмитрий | 0.7 | [#54](https://github.com/Hazernit/operator-complex-python/issues/54) |
| Тестирование установки и обновления | Дмитрий + команда | 0.8 | [#55](https://github.com/Hazernit/operator-complex-python/issues/55) |
| Проверка стабильности приложения | Дмитрий + команда | 0.9 | [#55](https://github.com/Hazernit/operator-complex-python/issues/55) |
| Финальная приёмка релиза | Дмитрий + команда | 1.0 | [#55](https://github.com/Hazernit/operator-complex-python/issues/55) |

**Порядок:** #51 — Матвей после первичного аудита #4; #52 — notorious-b-i-g после основного исследования #24; #53 — Даниил после #40; #54 — Матвей с Team Lead после #47/#52; #55 — Team Lead с командой. Ssonamy помогает с воспроизводимостью учебной среды. Автор тестов не единственный принимающий; итоговую приёмку и merge контролирует Team Lead.

**Практический опыт:** QA Automation, тестирование API и UI, интеграционное и нагрузочное тестирование, составление тестовой документации.

[↑ К оглавлению](#contents)

---

<a id="direction-6"></a>

## 6. Установщик и выпуск приложения — Дмитрий

**Ответственный:** [@Hazernit](https://github.com/Hazernit) · **Стек:** Inno Setup, PyInstaller, .NET, GitHub Actions, PowerShell

[Мои открытые Issues](https://github.com/Hazernit/operator-complex-python/issues?q=is%3Aissue+is%3Aopen+assignee%3AHazernit)

| Задача | Ответственный | Версия | Связанные Issues |
| --- | --- | :---: | --- |
| Адаптация существующей системы сборки | Дмитрий | 0.5 | [#34](https://github.com/Hazernit/operator-complex-python/issues/34), [#15](https://github.com/Hazernit/operator-complex-python/issues/15) |
| Прототип Windows Setup.exe | Дмитрий | 0.5 | [#107](https://github.com/Hazernit/operator-complex-python/issues/107) |
| Упаковка Launcher | Дмитрий | 0.5 | [#107](https://github.com/Hazernit/operator-complex-python/issues/107) |
| Упаковка Python-приложения | Дмитрий | 0.5 | [#15](https://github.com/Hazernit/operator-complex-python/issues/15) |
| Автоматическая установка зависимостей | Дмитрий | 0.6 | [#107](https://github.com/Hazernit/operator-complex-python/issues/107) |
| Ярлыки и меню «Пуск» | Дмитрий | 0.6 | [#107](https://github.com/Hazernit/operator-complex-python/issues/107) |
| Штатное удаление приложения | Дмитрий | 0.6 | [#107](https://github.com/Hazernit/operator-complex-python/issues/107) |
| Проверка контрольных сумм | Дмитрий | 0.6 | [#15](https://github.com/Hazernit/operator-complex-python/issues/15) |
| Сборка установщика через GitHub Actions | Дмитрий | 0.6 | [#107](https://github.com/Hazernit/operator-complex-python/issues/107) |
| Установщик macOS DMG/PKG | Дмитрий | 0.7 | [#58](https://github.com/Hazernit/operator-complex-python/issues/58) |
| Упаковка Linux AppImage/DEB | Дмитрий | 0.8 | [#59](https://github.com/Hazernit/operator-complex-python/issues/59) |
| Механизм обновления приложения | Дмитрий | 0.8 | [#60](https://github.com/Hazernit/operator-complex-python/issues/60) |
| Проверка обновления и отката | Дмитрий | 0.9 | [#60](https://github.com/Hazernit/operator-complex-python/issues/60) |
| Исследование цифровой подписи | Дмитрий | 0.9 | [#60](https://github.com/Hazernit/operator-complex-python/issues/60) |
| Публикация стабильного релиза | Дмитрий | 1.0 | [#60](https://github.com/Hazernit/operator-complex-python/issues/60) |
| Совместимый Linux-запускатель из исходников | Дмитрий | 0.5 | [#20](https://github.com/Hazernit/operator-complex-python/issues/20) |

**Практический опыт:** Release Engineering, дистрибуция ПО, кроссплатформенные сборки, автоматизация установки и сопровождение релизов.

[↑ К оглавлению](#contents)

---

<a id="direction-7"></a>

## 7. DevOps и инфраструктура — Дмитрий

**Ответственный:** [@Hazernit](https://github.com/Hazernit) · **Стек:** Docker, Kubernetes, Helm, YAML, Bash, Prometheus, Grafana

[Мои открытые Issues](https://github.com/Hazernit/operator-complex-python/issues?q=is%3Aissue+is%3Aopen+assignee%3AHazernit)

| Задача | Ответственный | Версия | Связанные Issues |
| --- | --- | :---: | --- |
| Организация Monorepo | Дмитрий | 0.5 | [#27](https://github.com/Hazernit/operator-complex-python/issues/27), [#34](https://github.com/Hazernit/operator-complex-python/issues/34) |
| Независимые зависимости компонентов | Дмитрий | 0.5 | [#34](https://github.com/Hazernit/operator-complex-python/issues/34) |
| Проверки архитектурных границ | Дмитрий | 0.5 | [#34](https://github.com/Hazernit/operator-complex-python/issues/34) |
| Развитие GitHub Actions | Дмитрий | 0.5 | [#34](https://github.com/Hazernit/operator-complex-python/issues/34) |
| Автоматическая проверка качества кода | Дмитрий | 0.5 | [#34](https://github.com/Hazernit/operator-complex-python/issues/34) |
| Docker-контейнеризация вспомогательного API | Дмитрий | 0.6 | [#61](https://github.com/Hazernit/operator-complex-python/issues/61) |
| Dockerfile и контроль зависимостей | Дмитрий | 0.6 | [#61](https://github.com/Hazernit/operator-complex-python/issues/61) |
| Docker Compose | Дмитрий | 0.7 | [#62](https://github.com/Hazernit/operator-complex-python/issues/62) |
| Контейнеризация вспомогательного Go-сервиса | Дмитрий | 0.7 | [#62](https://github.com/Hazernit/operator-complex-python/issues/62) |
| Изучение kind / minikube | Дмитрий | 0.8 | [#63](https://github.com/Hazernit/operator-complex-python/issues/63) |
| Учебное развёртывание Kubernetes | Дмитрий | 0.8 | [#63](https://github.com/Hazernit/operator-complex-python/issues/63) |
| Helm Charts | Дмитрий | 0.9 | [#64](https://github.com/Hazernit/operator-complex-python/issues/64) |
| Prometheus | Дмитрий | 0.9 | [#64](https://github.com/Hazernit/operator-complex-python/issues/64) |
| Grafana | Дмитрий | 0.9 | [#64](https://github.com/Hazernit/operator-complex-python/issues/64) |
| Проверка обновлений и откатов | Дмитрий | 0.9 | [#64](https://github.com/Hazernit/operator-complex-python/issues/64) |
| Финализация CI/CD | Дмитрий | 1.0 | [#64](https://github.com/Hazernit/operator-complex-python/issues/64) |

**Практический опыт:** Контейнеризация, CI/CD, учебное развёртывание вспомогательных приложений, наблюдаемость, проверка обновлений.

Kubernetes — отдельный учебный профиль для вспомогательных приложений, а не зависимость пользовательского desktop-приложения.

[↑ К оглавлению](#contents)

---

<a id="direction-8"></a>

## 8. Управление проектом — Team Lead

**Ответственный:** [@Hazernit](https://github.com/Hazernit) · **Стек:** Software Architecture, GitHub, Technical Leadership

[Мои открытые Issues](https://github.com/Hazernit/operator-complex-python/issues?q=is%3Aissue+is%3Aopen+assignee%3AHazernit)

| Задача | Ответственный | Версия | Связанные Issues |
| --- | --- | :---: | --- |
| Архивирование предыдущих версий | Дмитрий | 0.5 | [#27](https://github.com/Hazernit/operator-complex-python/issues/27) |
| Актуализация архитектуры | Дмитрий | 0.5 | [#27](https://github.com/Hazernit/operator-complex-python/issues/27) |
| Актуализация задач участников | Дмитрий | 0.5 | [#27](https://github.com/Hazernit/operator-complex-python/issues/27) |
| Управление совместимостью версий | Дмитрий | 0.5–1.0 | [#34](https://github.com/Hazernit/operator-complex-python/issues/34) |
| Распределение ответственности | Дмитрий | 0.5–1.0 | [#27](https://github.com/Hazernit/operator-complex-python/issues/27) |
| Контроль зависимостей задач | Дмитрий | 0.5–1.0 | [#27](https://github.com/Hazernit/operator-complex-python/issues/27) |
| Peer Review | Команда | 0.5–1.0 | [#65](https://github.com/Hazernit/operator-complex-python/issues/65) |
| Еженедельная отчётность | Команда | 0.5–1.0 | [#25](https://github.com/Hazernit/operator-complex-python/issues/25) |
| Архитектурная документация | Дмитрий | 0.5–1.0 | [#27](https://github.com/Hazernit/operator-complex-python/issues/27) |
| Подготовка демонстраций | Команда | 0.5–1.0 | [#65](https://github.com/Hazernit/operator-complex-python/issues/65) |
| Финальная документация проекта | Команда | 1.0 | [#65](https://github.com/Hazernit/operator-complex-python/issues/65) |
| Защита проектной деятельности | Команда | 1.0 | [#65](https://github.com/Hazernit/operator-complex-python/issues/65) |

**Практический опыт:** Архитектурные решения, координация команды, контроль качества, управление релизами и защита проекта.

[↑ К оглавлению](#contents)


---

<a id="versions"></a>

## 9. Общая дорожная карта по версиям

| Версия | Этап | Результат |
| :---: | --- | --- |
| 0.5 | Архитектурный переход · согласованный объём принят | Миграция, совместимость, Backend, контракты, Launcher, установщики и первая React-панель |
| 0.6 | [Расширение технологического стека · в работе](#stage-06-progress) | PostgreSQL, C++, React, полноценный Windows-установщик, Docker, Playwright, Allure, границы занятия и просмотр согласованных тестовых кадров |
| 0.7 | Многоязычная интеграция | Go, Docker Compose, отчёты, расширенное тестирование, macOS-упаковка, первое виртуальное занятие при готовности ядра и после разрешения |
| 0.8 | Инфраструктурное развитие | Kubernetes, улучшение производительности, Linux-упаковка, обновления приложения, учебная площадка и история попыток, подготовка стенда и сопоставление данных |
| 0.9 | Стабилизация | Helm, Prometheus, Grafana, проверка надёжности и откатов, проверки восстановления и сверка готовности |
| 1.0 | Стабильный релиз | Финальная приёмка, документация, сборка, демонстрация и защита проекта, отдельная приёмка по согласованному протоколу |

```mermaid
flowchart LR
 A["0.5 · Миграция"] --> B["0.6 · Расширение стека"]
 B --> C["0.7 · Интеграция"]
 C --> D["0.8 · Инфраструктура"]
 D --> E["0.9 · Стабилизация"]
 E --> F["1.0 · Релиз"]
```

Совместимые входы Desktop 0.4 сохранены в принятой миграции. Версии компонентов определяет [контракт выпуска](RELEASES.md). Desktop 0.5.0 выпускается в канале DEV с Launcher 0.1.0. [Архив 0.4](https://github.com/Hazernit/operator-complex-python/tree/archive/v0.4-old) · [Архив 0.5 до расширения стека](https://github.com/Hazernit/operator-complex-python/tree/archive/v0.5-old). Планы сохраняют согласованные требования.

<a id="flight-camera"></a>

### ПД № 4 · учебный полёт, камеры и реальная платформа

[План и очередь задач #174](https://github.com/Hazernit/operator-complex-python/issues/174) · [Активный пул команды](https://github.com/Hazernit/operator-complex-python/issues?q=is%3Aissue+is%3Aopen+label%3A%22pool%3Aactive%22) · [Проект ADR-117](ADR-117-virtual-acceptance.md)

**Порядок старта.** [#174](https://github.com/Hazernit/operator-complex-python/issues/174) координирует направление; [#175](https://github.com/Hazernit/operator-complex-python/issues/175) готовит решение о границах занятия. По сверке меток 21.12.2026 обе задачи входят в активный пул, остальная очередь остаётся резервом, включая заблокированную #177. Нативный статус и метка #175 расходятся: перед началом уточнить статус у Team Lead. Назначения в таблице сверены с Issues на 21.12.2026; действующие назначения всегда смотрите в самих карточках. Разработка и испытания на оборудовании требуют отдельного согласования. Наличие строки или исполнителя не означает разрешения.

**Первый показ в 0.7.** Студент открывает занятие из Desktop, проверяет пульт, взлетает, переключается между видом с борта и внешней камерой, садится и начинает новую попытку. До оформления «Гавани» нужно проверить управляемость и задержку на простой площадке. Если готовность ядра или компьютера не подтверждена, переносим занятие и продолжаем обязательную приёмку.

| Этап | Результат | Исполнители | Приоритет | Что нужно получить |
| :---: | --- | --- | :---: | --- |
| 0.6 | [#175](https://github.com/Hazernit/operator-complex-python/issues/175) Границы занятия и критерии полёта | Hazernit, Ssonamy, Daniil-Ver-S | P1 | Схема сеанса и решение Team Lead |
| 0.6 | [#177](https://github.com/Hazernit/operator-complex-python/issues/177) Панель видео и состояния потоков | Hazernit, Daniil-Ver-S | P1 | [#175](https://github.com/Hazernit/operator-complex-python/issues/175), тестовые кадры |
| 0.7 | [#176](https://github.com/Hazernit/operator-complex-python/issues/176) USB-пульт и резервный ввод | Hazernit, Daniil-Ver-S | P2 | [#175](https://github.com/Hazernit/operator-complex-python/issues/175), допуск к USB |
| 0.7 | [#178](https://github.com/Hazernit/operator-complex-python/issues/178) Динамическая модель Gazebo | Hazernit, Ssonamy, Daniil-Ver-S | P2 | [#175](https://github.com/Hazernit/operator-complex-python/issues/175), проверенная среда [#50](https://github.com/Hazernit/operator-complex-python/issues/50) |
| 0.7 | [#179](https://github.com/Hazernit/operator-complex-python/issues/179) FPV и внешняя камера | Hazernit, Ssonamy, Daniil-Ver-S | P2 | [#177](https://github.com/Hazernit/operator-complex-python/issues/177), [#178](https://github.com/Hazernit/operator-complex-python/issues/178), единое время модели и камеры |
| 0.7 | [#180](https://github.com/Hazernit/operator-complex-python/issues/180) Первый свободный полёт в Desktop | Hazernit, Ssonamy, Daniil-Ver-S | P2 | [#176](https://github.com/Hazernit/operator-complex-python/issues/176), [#179](https://github.com/Hazernit/operator-complex-python/issues/179), совместимость с [#104](https://github.com/Hazernit/operator-complex-python/issues/104) и [#105](https://github.com/Hazernit/operator-complex-python/issues/105) |
| 0.8 | [#181](https://github.com/Hazernit/operator-complex-python/issues/181) Полигон и облёт «Гавани» | Hazernit, Ssonamy, Daniil-Ver-S | P2 | [#180](https://github.com/Hazernit/operator-complex-python/issues/180), проверенная задержка на простой площадке |
| 0.8 | [#182](https://github.com/Hazernit/operator-complex-python/issues/182) История попыток и разбор | Hazernit, Ssonamy, Daniil-Ver-S | P2 | [#180](https://github.com/Hazernit/operator-complex-python/issues/180), [#181](https://github.com/Hazernit/operator-complex-python/issues/181), события маршрута и идентификаторы попыток |
| 0.8 | [#184](https://github.com/Hazernit/operator-complex-python/issues/184) Физическая камера на стенде | Hazernit, notorious-b-i-g, Daniil-Ver-S | P2 | [#177](https://github.com/Hazernit/operator-complex-python/issues/177), паспорт источника и допуск |
| 0.8 | [#185](https://github.com/Hazernit/operator-complex-python/issues/185) Сопоставление источников и телеметрия | Hazernit, Daniil-Ver-S | P1 | [#116](https://github.com/Hazernit/operator-complex-python/issues/116), [#117](https://github.com/Hazernit/operator-complex-python/issues/117), [#118](https://github.com/Hazernit/operator-complex-python/issues/118), цифровые доказательства и разрешение на стенд |
| 1.0 | [#183](https://github.com/Hazernit/operator-complex-python/issues/183) Независимая проверка на трёх ОС | Hazernit, notorious-b-i-g, Ssonamy, Daniil-Ver-S | P2 | [#181](https://github.com/Hazernit/operator-complex-python/issues/181), [#182](https://github.com/Hazernit/operator-complex-python/issues/182), протоколы для [#107](https://github.com/Hazernit/operator-complex-python/issues/107) и [#109](https://github.com/Hazernit/operator-complex-python/issues/109) |
| 1.0 | [#186](https://github.com/Hazernit/operator-complex-python/issues/186) Приёмка задания на реальной платформе | Hazernit, Daniil-Ver-S | P1 | [#185](https://github.com/Hazernit/operator-complex-python/issues/185), допуск на конкретное задание и протокол завершения |

**Как распределена работа.** После [#175](https://github.com/Hazernit/operator-complex-python/issues/175) ввод, просмотр и динамику можно готовить параллельно. Работы Desktop идут по очереди от панели к полёту и разбору. Проверка видео на стенде зависит от просмотра, полигон для неё не нужен. В 0.9 проверяем восстановление после потери ввода и кадра, повторяем сценарии на доступных ОС и фиксируем пробелы перед 1.0.

**Обязательная приёмка ПД.** Для [#185](https://github.com/Hazernit/operator-complex-python/issues/185) цель 0.8 — сопоставить форматы и подготовить паспорт цифровой пары. Закрыть задачу можно только по результатам реального обмена. Для [#186](https://github.com/Hazernit/operator-complex-python/issues/186) нужны подтверждённая сквозная проверка трёх цифровых типов, согласованный сценарий и безопасное завершение на одной реальной платформе. Приоритет этих работ выше оформления полигона. Видео факультативно. Пульт действует только в выбранном виртуальном занятии. Отдельная диагностика [#173](https://github.com/Hazernit/operator-complex-python/issues/173) не блокирует первый полёт.

<a id="runtime-path"></a>

### Критический путь двух профилей установки

[Архитектура и владение процессами](SYSTEM_ARCHITECTURE.md) · [Матрица готовности](COMPONENT_READINESS.md) · [#27](https://github.com/Hazernit/operator-complex-python/issues/27)

Таблица ниже сохраняет исторические номера RT для сверки требований. Текущие карточки: среда [#50](https://github.com/Hazernit/operator-complex-python/issues/50) (принята), запуск и восстановление [#105](https://github.com/Hazernit/operator-complex-python/issues/105), визуальная приёмка [#55](https://github.com/Hazernit/operator-complex-python/issues/55) и поставка [#107](https://github.com/Hazernit/operator-complex-python/issues/107). Актуальных исполнителей смотрите в [By Assignee](https://github.com/users/Hazernit/projects/2/views/5).

**Desktop** можно проверять через прямой запуск и Launcher. [Runtime v1](runtime-v1.md) и [библиотека менеджера](../runtime/README.md) проверяются на общих примерах и тестовых процессах. [Маятник](../simulation/README.md) запускается из Desktop при наличии окружения Linux. Таблица описывает условия завершения этапов, включая поставку и восстановление.

Контракты Runtime v1 ([#150](https://github.com/Hazernit/operator-complex-python/pull/150)), библиотека менеджера ([#152](https://github.com/Hazernit/operator-complex-python/pull/152)) и первый сквозной урок Gazebo ([#154](https://github.com/Hazernit/operator-complex-python/pull/154)) вошли в main. Запуск обоих профилей через Launcher отслеживается в [#105](https://github.com/Hazernit/operator-complex-python/issues/105) (исходная #102 закрыта как дубликат), сохранение результата и каталог занятий — в #104. Визуальная приёмка единого рабочего пространства ведётся по [критериям #141](KHOKHLOMA_VISUAL_ACCEPTANCE.md).

| Этап и задачи | Что должно быть готово на входе | Что передать дальше |
| --- | --- | --- |
| 0.5 → 0.6 · P0 · [#97](https://github.com/Hazernit/operator-complex-python/issues/97) RT-02 | #27, #34, #39, [упаковка](RELEASES.md) | Схемы установки и событий, совместимость с ready v1, общие примеры и одинаковые решения Python/.NET. Черновик разблокирует ядро и UI |
| 0.6 · P0 · [#99](https://github.com/Hazernit/operator-complex-python/issues/99) RT-01 | Черновик #97 и тестовый провайдер | Менеджер переживает закрытие Launcher, исключает вторую сессию, отменяет частичный старт, освобождает свои ресурсы при выходе |
| 0.6 · P0 · [#98](https://github.com/Hazernit/operator-complex-python/issues/98) RT-05 и [#100](https://github.com/Hazernit/operator-complex-python/issues/100) RT-03 | Исследования #24/#30 стартуют независимо. Интерфейс по #97, затем интеграция с #99 | Отдельные провайдеры по ОС. Выбор пути Apple Silicon зависит от #98. На каждом заявленном стенде нужны пять реальных циклов без остатков |
| 0.6 → 0.8 · P0 · [#101](https://github.com/Hazernit/operator-complex-python/issues/101) RT-04 | Инвентаризация с #5/#24/#30/#49/#50, манифест #97, ограничения #98/#100 | Сначала прототип, затем воспроизводимый локальный комплект со всеми уроками и лицензиями. Передать установщику и проверяющим |
| 0.6 · P0 · [#102](https://github.com/Hazernit/operator-complex-python/issues/102) RT-06 | Существующие #38/#39/#68, события #97, менеджер #99. Для Simulation нужен #100 | Запуск выбранного профиля с ярлыка, реальный прогресс, передача фокуса, отмена и повтор. Пять запусков каждого профиля без терминала |
| 0.7 · P1 · [#103](https://github.com/Hazernit/operator-complex-python/issues/103) RT-07 | #56–59 и #97/#100–102. Начать можно с тестового набора | Один мастер на ОС, явное согласие, ремонт и переход Desktop → Simulation → Desktop с сохранением записей |
| 0.7 · P1 · [#104](https://github.com/Hazernit/operator-complex-python/issues/104) RT-08 | Демонстрация #10, согласованное обозначение живого источника, #100–102 и графика #98 для Mac | Из Desktop открыть одну сцену, сохранить и вновь открыть результат. Затем проверить весь утверждённый каталог, по три офлайн-прогона каждого обязательного занятия |
| 0.7 · P1 · [#105](https://github.com/Hazernit/operator-complex-python/issues/105) RT-09 | #97/#99/#100/#102, формат записей и диагностика #44/#46 | Параллельно с мастером и занятием проверить аварии до и после ready, защиту чужих ресурсов и восстановление без потери записей |
| 0.8 · P1 · [#106](https://github.com/Hazernit/operator-complex-python/issues/106) RT-10 | #15/#34/#60, согласованный комплект #97/#101/#103, проверки #99/#105 | На локальных кандидатах пройти N → N+1 → N → N+1 для обоих профилей с данными, включая сбои активации |
| 0.8 · P1 · [#107](https://github.com/Hazernit/operator-complex-python/issues/107) RT-11 | Пакеты #101–104, восстановление и откат #105–106 | Независимая [матрица ОС и профилей](COMPONENT_READINESS.md#profiles) по хешам конечных пакетов. Повторно использовать результаты #89–92 только для тех же артефактов |
| 0.9 → 1.0 · P1 · [#108](https://github.com/Hazernit/operator-complex-python/issues/108) RT-12 | #107, полный каталог и согласованный реестр требований | Репетиция и повтор на финальном комплекте, включая двухчасовую Simulation на каждой ОС. Отдельные выводы по Desktop, Simulation и всему проекту передать в #55 |

**Контроль на каждом этапе.** [#109](https://github.com/Hazernit/operator-complex-python/issues/109) действует после каждого значимого блока, объединения зависимых PR и перед выпуском. QG-01…06 охватывают этапы 0.5…1.0. Владельцы компонентов предоставляют результаты на точном SHA, независимый QA повторяет проверки, Team Lead принимает решение. Прохождение Runtime не закрывает остальные требования проекта. Для выпуска нужны все обязательные строки, отсутствие блокирующих дефектов и решение Team Lead.

**Ответственность.** Frontend ведёт UI Desktop, Launcher и Web, Backend — API и форматы данных, направление симуляции — проверку среды и ресурсов, DevOps — сборки и установку. Дмитрий (@Hazernit) координирует архитектуру и приёмку. На дату среза ему назначены #27, #97, #99, #102, #104 и #109. Предложения в остальных RT требуют подтверждения в GitHub. Таблица не меняет назначения.

<a id="stage-06-progress"></a>

### Результаты 0.6 на 20.12.2026

| Проверка | Доказательства и оставшиеся критерии |
| --- | --- |
| Dashboard API и PostgreSQL | [#213](https://github.com/Hazernit/operator-complex-python/pull/213) исправил ложный успех Newman при пропущенных assertions. [На `main`](https://github.com/Hazernit/operator-complex-python/actions/runs/50629133460) прошли `demo` и `empty`, по 7 запросов и 19 проверок. В [CI PostgreSQL 16](https://github.com/Hazernit/operator-complex-python/actions/runs/50593885842) прошли контрактные тесты. Независимый повтор и проверка владельцем остаются в [#52](https://github.com/Hazernit/operator-complex-python/issues/52) |
| Учебный C++ | [#204](https://github.com/Hazernit/operator-complex-python/pull/204) принят. Сборка C++17 и четыре проверки CTest прошли на Ubuntu. Эталонные скорости сверены с записью #4. [Команды сборки](../adapters/cpp-recording-example/README.md) |
| Записи и три источника | [#205](https://github.com/Hazernit/operator-complex-python/pull/205) исправил конфликтный повтор учебного обновления. [#215](https://github.com/Hazernit/operator-complex-python/pull/215) проверил совпадающий, чужой и отсутствующий мир до отображения маршрута. [#216](https://github.com/Hazernit/operator-complex-python/pull/216) подтвердил из установленного Ubuntu DEB три независимых учебных источника, обрыв и восстановление по локальному REST/WebSocket. В [#9](https://github.com/Hazernit/operator-complex-python/issues/9) остаются подтверждение происхождения и независимая проверка, в [#10](https://github.com/Hazernit/operator-complex-python/issues/10) — независимый протокол и сквозные нативные испытания трёх источников на Windows и macOS |
| Docker | [#206](https://github.com/Hazernit/operator-complex-python/pull/206) добавляет отдельный контейнер Backend. Linux CI проверяет сборку, UID, готовность, каталог и HTTP/WebSocket. Объём приёмки ведётся в [#61](https://github.com/Hazernit/operator-complex-python/issues/61) |
| Установщики Desktop | [DEV r264](https://github.com/Hazernit/operator-complex-python/releases/tag/v0.5.0-dev.20261220T074602Z.r264.a1.7d65336cf0ae) прошёл установку, запуск и удаление на трёх ОС в CI. Для macOS зафиксирован отказ Gatekeeper. Положительная приёмка требует Developer ID и нотарификации в [#60](https://github.com/Hazernit/operator-complex-python/issues/60) |
| Нативный Simulation | В [#100](https://github.com/Hazernit/operator-complex-python/issues/100) подтверждены пять циклов Ubuntu и возврат в Desktop после потери Gazebo GUI. Расхождение статуса готовности зарегистрировано в [#219](https://github.com/Hazernit/operator-complex-python/issues/219). [#217](https://github.com/Hazernit/operator-complex-python/pull/217) различает сбой запроса списка WSL и отсутствие Ubuntu. Запуск WSLg требует авторизованного Windows-стенда. Для [#98](https://github.com/Hazernit/operator-complex-python/issues/98) требуются пригодный комплект зависимостей Gazebo, стенд Apple Silicon и отдельные измерения путей A–D. [OSRF Homebrew #3702](https://github.com/osrf/homebrew-simulation/pull/3702) |
| Данные команд и оценка задания | Для [#116](https://github.com/Hazernit/operator-complex-python/issues/116) ожидаются отдельные пакеты БПЛА, НРТК и БЭК с подтверждениями владельцев. Для [#195](https://github.com/Hazernit/operator-complex-python/issues/195) нужны утверждённый профиль занятия и происхождение первичных событий [#119](https://github.com/Hazernit/operator-complex-python/issues/119). Коррекция сообщения о закрытии просмотра ведётся в [#220](https://github.com/Hazernit/operator-complex-python/issues/220) |
| Виртуальная приёмка и кадры | [#215](https://github.com/Hazernit/operator-complex-python/pull/215) уточнил доказательства проекта [ADR-117](ADR-117-virtual-acceptance.md). [#218](https://github.com/Hazernit/operator-complex-python/pull/218) предложил границы одного учебного наблюдения и тестовые случаи для [#177](https://github.com/Hazernit/operator-complex-python/issues/177). Требуются ответы владельцев, независимые протоколы и датированные решения Team Lead |

Приёмка [QG‑02](https://github.com/Hazernit/operator-complex-python/issues/109) остаётся открытой до совместного протокола и обязательных проверок этапа. Реестр [#194](https://github.com/Hazernit/operator-complex-python/issues/194) сохраняет отложенные требования и независимые проверки 0.5. Архитектурные решения по [#117](https://github.com/Hazernit/operator-complex-python/issues/117) и [#175](https://github.com/Hazernit/operator-complex-python/issues/175) имеют отдельный порядок согласования.

<a id="rfc-191-plan"></a>

### Учебная отчётность и разбор маршрутов

[ADR-191](ADR-191-route-decision.md) принят Team Lead 20.12.2026. Учебная отчётность, аналитика и исполнение имеют отдельные основания и проверки.

| Рубеж | Задачи и зависимости |
| --- | --- |
| 0.5 | [Принятый объём](qa/roadmap-05.md). Назначенные независимые проверки ведёт [#194](https://github.com/Hazernit/operator-complex-python/issues/194) |
| 0.6 · P1 | [#195](https://github.com/Hazernit/operator-complex-python/issues/195) разделяет прогресс DEMO, просмотр и подтверждённое выполнение. Входы — профиль занятия, первичные события #8/#9 и происхождение по #119 |
| 0.7 · обязательный Manual | [#196](https://github.com/Hazernit/operator-complex-python/issues/196) после ADR-191, минимальных полей #119, методики #120 и согласованной локальной записи. Интерфейс работает в существующем Desktop в режиме чтения |
| 0.8–0.9 · развитие анализа | По готовности Manual сравнить отклонения и покрытие в #121/#122/#123, зафиксировать протокол на тех же входах по #120/#109. Автономный MCAP остаётся в #124 |
| Backlog | [#197 Assisted](https://github.com/Hazernit/operator-complex-python/issues/197) после Manual и отдельного допуска. [#198 Automatic Simulation](https://github.com/Hazernit/operator-complex-python/issues/198) сохраняется как исследование без начала реализации |

Объём и [оценки на одного основного разработчика](research/simulation-studio/ROUTE_REVIEW.md#roadmap) учитывают тесты и регрессии. Team Lead может выполнить приёмку по воспроизводимым результатам на точном SHA. Ревью участника команды полезно при его доступности. Исследовательские расширения учитывают стабильность ядра и доступный ресурс.

<a id="roles"></a>

## 10. Распределение ролей команды

| Участник | Основная роль | Дополнительные роли | Быстрый переход |
| --- | --- | --- | --- |
| [Дмитрий / @Hazernit](https://github.com/Hazernit) | Team Lead | Backend, Architect, DevOps, Release Engineer | [Backend](#direction-2) · [Installer](#direction-6) · [DevOps](#direction-7) · [Управление](#direction-8) |
| [Даниил / @Daniil-Ver-S](https://github.com/Daniil-Ver-S) | Frontend Developer | Desktop, Web, C#/.NET Developer | [Frontend](#direction-1) |
| [Матвей / @nefrvpene](https://github.com/nefrvpene) | Software Developer | C++, демонстрационные компоненты | [Адаптеры](#direction-3) |
| [@Wisysr](https://github.com/Wisysr) | Robotics Simulation Engineer | Учебное моделирование · [открытые задачи](https://github.com/Hazernit/operator-complex-python/issues?q=is%3Aissue+is%3Aopen+assignee%3AWisysr) | [Симуляция](#direction-4) |
| [@Ssonamy](https://github.com/Ssonamy) | Simulation Developer | Учебная среда, Gazebo, ROS 2 | [Симуляция](#direction-4) |
| [@notorious-b-i-g](https://github.com/notorious-b-i-g) | Research | Исследование технологий и совместимости | [Симуляция](#direction-4) |
| [Арсений / @Arslange](https://github.com/Arslange) | Временно не участвует | Задачи перераспределены, роль сохранена в истории команды | [QA](#direction-5) |

Это распределение технических направлений, не полный список участников ПД. Назначения в GitHub имеют приоритет над планом.

<a id="technologies"></a>

## 11. Технологии и образовательная польза

| Область | Технологии |
| --- | --- |
| Языки программирования | Python, C++, C#, Go, TypeScript, JavaScript |
| Frontend | PySide6, Qt, React, Vite, Avalonia, XAML, HTML, CSS |
| Backend | FastAPI, Pydantic, SQLAlchemy, Alembic, PostgreSQL, OpenAPI |
| Учебная симуляция | ROS 2, Gazebo, CMake, colcon, SDF, URDF |
| QA | pytest, unittest, QtTest, Playwright, Allure, Postman, Hypothesis, k6 |
| DevOps | Docker, Docker Compose, Kubernetes, Helm, GitHub Actions, Prometheus, Grafana |
| Сборка и установка | Inno Setup, PyInstaller, .NET, PowerShell, Bash, DMG, AppImage |
| Архитектура и управление | SOLID, Hexagonal Architecture, Modular Monolith, Polyglot Architecture, Monorepo, Peer Review, CI/CD, SemVer |

Мы знакомимся с несколькими экосистемами на примере общего программного проекта, изучаем не только код, но и весь инженерный жизненный цикл: архитектуру, согласование форматов, тестирование, сборку, установку, контейнеризацию, документацию и выпуск. Каждый участник сможет получить практику в своей области и показать конкретный проверенный вклад в портфолио. Критерий успеха — работающий, документированный и протестированный компонент, а не число технологий в списке.

Новые технологии вводятся по мере готовности команды. Не нужно одновременно использовать все фреймворки или устанавливать Kubernetes обычному пользователю.

[↑ К оглавлению](#contents)
