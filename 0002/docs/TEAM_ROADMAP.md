# Дорожная карта команды — Operator Complex 0.5–1.0

**Единая страница для всей команды:** задачи, ответственные, технологии, целевые версии и переходы к GitHub Issues.

> [!IMPORTANT]
> Актуальный план от 07.12.2026. Версии ниже — предварительные целевые этапы разработки, не обещанные сроки и не подтверждённые релизы. Строки со ссылкой ведут к существующим связанным Issues; одна Issue может охватывать несколько пунктов. «— (план)» означает, что отдельная задача ещё не заведена. Таблица не меняет назначения и сроки в действующих Issues автоматически. Имена в таблице для будущих задач — предлагаемое распределение, пока не назначены в Issues. Робототехническая часть ограничена учебной виртуальной средой; новые пункты по программным компонентам относятся к учебным записям, информационному UI, тестированию и инфраструктуре.

[Все открытые Issues](https://github.com/Hazernit/operator-complex-python/issues?q=is%3Aissue+is%3Aopen) · [Технологический стек](TECH_STACK.md) · [Архитектурная схема](SYSTEM_ARCHITECTURE.md) · [Правила разработки](../CONTRIBUTING.md)

<a id="contents"></a>

## Оглавление

- [1. Frontend — Даниил](#direction-1)
- [2. Backend и контракты — Дмитрий](#direction-2)
- [3. Адаптеры и демонстрационные компоненты — Матвей](#direction-3)
- [4. Gazebo и учебная симуляция — Ssonamy](#direction-4)
- [5. Интеграция и QA — распределённая команда](#direction-5)
- [6. Установщик и выпуск приложения — Дмитрий](#direction-6)
- [7. DevOps и инфраструктура — Дмитрий](#direction-7)
- [8. Управление проектом — Team Lead](#direction-8)
- [9. Общая дорожная карта по версиям](#versions)
- [10. Распределение ролей](#roles)
- [11. Технологии и образовательная польза](#technologies)

## Как пользоваться страницей

**Обновление 07.12.2026:** [методичка стажёра](INTERN_PLAYBOOK.md) — обязательный стандарт для новых задач. Все плановые строки связаны с Issues; несколько строк могут относиться к одной задаче. #6 доводит Team Lead, Даниил начинает #7 с fixtures, пока #1–3 не готовы. QA #51–55 перераспределены между действующими участниками; Арсений временно не участвует. Team Lead отвечает за итоговую приёмку.

1. Найти своё направление, открыть связанную Issue или список своих задач.
2. Проверить целевую версию, текущего исполнителя, зависимости, критерии приёмки и комментарии непосредственно в Issue.
3. Сначала завершать совместимость и миграцию 0.5, затем вводить новый стек отдельными PR. Не начинать все будущие задачи одновременно.
4. Если у пункта нет Issue, согласовать её создание с Team Lead; не считать пункт назначенной или завершённой задачей. Фактический статус отслеживается в Issues/PR, а не по наличию строки.

<a id="direction-1"></a>

## 1. Frontend — Даниил

**Ответственный:** [@Daniil-Ver-S](https://github.com/Daniil-Ver-S) · **Стек:** Python, PySide6, TypeScript, React, C#, Avalonia, XAML

[Мои открытые Issues](https://github.com/Hazernit/operator-complex-python/issues?q=is%3Aissue+is%3Aopen+assignee%3ADaniil-Ver-S)

| Задача | Ответственный | Версия | Связанные Issues |
| --- | --- | :---: | --- |
| Перенос существующего UI в новую структуру | Даниил | 0.5 | [#33](https://github.com/Hazernit/operator-complex-python/issues/33) |
| Адаптация существующих виджетов | Даниил | 0.5 | [#33](https://github.com/Hazernit/operator-complex-python/issues/33) |
| Сохранение совместимости интерфейса 0.4 | Даниил | 0.5 | [#33](https://github.com/Hazernit/operator-complex-python/issues/33), [#18](https://github.com/Hazernit/operator-complex-python/issues/18) |
| Разработка Launcher на C# / Avalonia | Даниил | 0.5 | [#38](https://github.com/Hazernit/operator-complex-python/issues/38) |
| Приветственное окно с ФИО команды | Даниил | 0.5 | [#38](https://github.com/Hazernit/operator-complex-python/issues/38) |
| Фактический экран загрузки | Даниил | 0.5 | [#39](https://github.com/Hazernit/operator-complex-python/issues/39) |
| Первая информационная React-панель | Даниил | 0.5 | [#40](https://github.com/Hazernit/operator-complex-python/issues/40) |
| Интеграция React и Qt WebEngine | Даниил | 0.6 | [#41](https://github.com/Hazernit/operator-complex-python/issues/41) |
| Интерфейс истории учебных записей | Даниил | 0.6 | [#41](https://github.com/Hazernit/operator-complex-python/issues/41) |
| Графики и статистика | Даниил | 0.6 | [#41](https://github.com/Hazernit/operator-complex-python/issues/41) |
| Просмотр и экспорт отчётов | Даниил | 0.7 | [#42](https://github.com/Hazernit/operator-complex-python/issues/42) |
| Настройки приложения | Даниил | 0.7 | [#42](https://github.com/Hazernit/operator-complex-python/issues/42) |
| Улучшение производительности UI | Даниил | 0.8 | [#43](https://github.com/Hazernit/operator-complex-python/issues/43) |
| Унификация дизайн-системы | Даниил | 0.9 | [#43](https://github.com/Hazernit/operator-complex-python/issues/43) |
| Финальная проверка интерфейса | Даниил | 1.0 | [#43](https://github.com/Hazernit/operator-complex-python/issues/43) |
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
| Исследование совместимости версий Gazebo | Ssonamy, notorious-b-i-g | 0.5 | [#24](https://github.com/Hazernit/operator-complex-python/issues/24) |
| Подготовка учебного окружения | Ssonamy | 0.5 | [#30](https://github.com/Hazernit/operator-complex-python/issues/30) |
| Воспроизводимая установка | Ssonamy | 0.5 | [#24](https://github.com/Hazernit/operator-complex-python/issues/24), [#30](https://github.com/Hazernit/operator-complex-python/issues/30) |
| Изучение форматов SDF и URDF | Ssonamy | 0.5 | [#24](https://github.com/Hazernit/operator-complex-python/issues/24), [#30](https://github.com/Hazernit/operator-complex-python/issues/30) |
| Проверка лицензий учебных моделей | Ssonamy | 0.5 | [#30](https://github.com/Hazernit/operator-complex-python/issues/30) |
| Изучение стандартных учебных примеров ROS 2 | Матвей, Ssonamy | 0.6 | [#49](https://github.com/Hazernit/operator-complex-python/issues/49) |
| Изучение CMake и colcon | Матвей, Ssonamy | 0.6 | [#49](https://github.com/Hazernit/operator-complex-python/issues/49) |
| Документирование ограничений симуляции | Ssonamy | 0.7 | [#50](https://github.com/Hazernit/operator-complex-python/issues/50) |
| Проверка воспроизводимости учебной среды | Команда направления | 0.8–1.0 | [#50](https://github.com/Hazernit/operator-complex-python/issues/50) |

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
| Тестирование React через Playwright | Даниил | 0.6 | [#53](https://github.com/Hazernit/operator-complex-python/issues/53) |
| Отчётность Allure | Даниил | 0.6 | [#53](https://github.com/Hazernit/operator-complex-python/issues/53) |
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
| Прототип Windows Setup.exe | Дмитрий | 0.5 | [#56](https://github.com/Hazernit/operator-complex-python/issues/56) |
| Упаковка Launcher | Дмитрий | 0.5 | [#56](https://github.com/Hazernit/operator-complex-python/issues/56) |
| Упаковка Python-приложения | Дмитрий | 0.5 | [#15](https://github.com/Hazernit/operator-complex-python/issues/15) |
| Автоматическая установка зависимостей | Дмитрий | 0.6 | [#57](https://github.com/Hazernit/operator-complex-python/issues/57) |
| Ярлыки и меню «Пуск» | Дмитрий | 0.6 | [#57](https://github.com/Hazernit/operator-complex-python/issues/57) |
| Штатное удаление приложения | Дмитрий | 0.6 | [#57](https://github.com/Hazernit/operator-complex-python/issues/57) |
| Проверка контрольных сумм | Дмитрий | 0.6 | [#15](https://github.com/Hazernit/operator-complex-python/issues/15) |
| Сборка установщика через GitHub Actions | Дмитрий | 0.6 | [#57](https://github.com/Hazernit/operator-complex-python/issues/57) |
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
| 0.5 | Архитектурный переход | Миграция, совместимость, Backend, контракты, Launcher, прототип установщика, первая React-панель |
| 0.6 | Расширение технологического стека | PostgreSQL, C++, React, полноценный Windows-установщик, Docker, Playwright, Allure |
| 0.7 | Многоязычная интеграция | Go, Docker Compose, отчёты, расширенное тестирование, macOS-упаковка |
| 0.8 | Инфраструктурное развитие | Kubernetes, улучшение производительности, Linux-упаковка, обновления приложения |
| 0.9 | Стабилизация | Helm, Prometheus, Grafana, проверка надёжности и откатов |
| 1.0 | Стабильный релиз | Финальная приёмка, документация, сборка, демонстрация и защита проекта |

```mermaid
flowchart LR
 A["0.5 · Миграция"] --> B["0.6 · Расширение стека"]
 B --> C["0.7 · Интеграция"]
 C --> D["0.8 · Инфраструктура"]
 D --> E["0.9 · Стабилизация"]
 E --> F["1.0 · Релиз"]
```

Совместимость: desktop runtime 0.4 сохраняется до подтверждённой миграции. Версии 0.5–1.0 — план, а не номера уже выпущенных бинарников. [Архив 0.4](https://github.com/Hazernit/operator-complex-python/tree/archive/v0.4-old) · [Архив 0.5 до расширения стека](https://github.com/Hazernit/operator-complex-python/tree/archive/v0.5-old). Планы не отменяют уже согласованные задачи и критерии приёмки. 

<a id="roles"></a>

## 10. Распределение ролей команды

| Участник | Основная роль | Дополнительные роли | Быстрый переход |
| --- | --- | --- | --- |
| [Дмитрий / @Hazernit](https://github.com/Hazernit) | Team Lead | Backend, Architect, DevOps, Release Engineer | [Backend](#direction-2) · [Installer](#direction-6) · [DevOps](#direction-7) · [Управление](#direction-8) |
| [Даниил / @Daniil-Ver-S](https://github.com/Daniil-Ver-S) | Frontend Developer | Desktop, Web, C#/.NET Developer | [Frontend](#direction-1) |
| [Матвей / @nefrvpene](https://github.com/nefrvpene) | Software Developer | C++, демонстрационные компоненты | [Адаптеры](#direction-3) |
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
