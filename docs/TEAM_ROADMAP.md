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
- [5. Интеграция и QA — Арсений](#direction-5)
- [6. Установщик и выпуск приложения — Дмитрий](#direction-6)
- [7. DevOps и инфраструктура — Дмитрий](#direction-7)
- [8. Управление проектом — Team Lead](#direction-8)
- [9. Общая дорожная карта по версиям](#versions)
- [10. Распределение ролей](#roles)
- [11. Технологии и образовательная польза](#technologies)

## Как пользоваться страницей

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
| Разработка Launcher на C# / Avalonia | Даниил | 0.5 | — (план) |
| Приветственное окно с ФИО команды | Даниил | 0.5 | — (план) |
| Фактический экран загрузки | Даниил | 0.5 | — (план) |
| Первая информационная React-панель | Даниил | 0.5 | — (план) |
| Интеграция React и Qt WebEngine | Даниил | 0.6 | — (план) |
| Интерфейс истории учебных записей | Даниил | 0.6 | — (план) |
| Графики и статистика | Даниил | 0.6 | — (план) |
| Просмотр и экспорт отчётов | Даниил | 0.7 | — (план) |
| Настройки приложения | Даниил | 0.7 | — (план) |
| Улучшение производительности UI | Даниил | 0.8 | — (план) |
| Унификация дизайн-системы | Даниил | 0.9 | — (план) |
| Финальная проверка интерфейса | Даниил | 1.0 | — (план) |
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
| API учебных записей | Дмитрий | 0.5 | — (план) |
| Автоматическая документация OpenAPI | Дмитрий | 0.5 | [#2](https://github.com/Hazernit/operator-complex-python/issues/2) |
| Тестирование API | Дмитрий | 0.5 | [#2](https://github.com/Hazernit/operator-complex-python/issues/2) |
| Подключение PostgreSQL | Дмитрий | 0.6 | [#3](https://github.com/Hazernit/operator-complex-python/issues/3) |
| SQLAlchemy и Alembic | Дмитрий | 0.6 | [#3](https://github.com/Hazernit/operator-complex-python/issues/3) |
| Хранение истории и отчётов | Дмитрий | 0.6 | [#3](https://github.com/Hazernit/operator-complex-python/issues/3) |
| Вспомогательный сервис отчётов на Go | Дмитрий | 0.7 | — (план) |
| Проверка совместимости Python и Go | Дмитрий | 0.7 | — (план) |
| Оптимизация запросов к БД | Дмитрий | 0.8 | — (план) |
| Мониторинг серверных приложений | Дмитрий | 0.9 | — (план) |
| Финальная проверка Backend | Дмитрий | 1.0 | — (план) |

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
| Изучение C++ и CMake | Матвей | 0.6 | — (план) |
| Отдельные учебные примеры на C++ | Матвей | 0.6 | — (план) |
| Сравнение Python и C++ | Матвей | 0.7 | — (план) |
| Документирование результатов | Матвей | 0.7 | — (план) |
| Регрессионное тестирование | Матвей | 0.8–1.0 | — (план) |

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
| Изучение стандартных учебных примеров ROS 2 | Матвей, Ssonamy | 0.6 | — (план) |
| Изучение CMake и colcon | Матвей, Ssonamy | 0.6 | — (план) |
| Документирование ограничений симуляции | Ssonamy | 0.7 | — (план) |
| Проверка воспроизводимости учебной среды | Команда направления | 0.8–1.0 | — (план) |

**Практический опыт:** Linux, ROS 2, Gazebo, C++, XML, YAML, системы сборки и работа с виртуальной учебной средой.

Другой участник исследования: [@notorious-b-i-g](https://github.com/notorious-b-i-g). Изучение ведётся в изолированной учебной среде.

[↑ К оглавлению](#contents)

---

<a id="direction-5"></a>

## 5. Интеграция и QA — Арсений

**Ответственный:** [@Arslange](https://github.com/Arslange) · **Стек:** Python, TypeScript, SQL, pytest, Playwright, Allure, Postman

[Мои открытые Issues](https://github.com/Hazernit/operator-complex-python/issues?q=is%3Aissue+is%3Aopen+assignee%3AArslange)

| Задача | Ответственный | Версия | Связанные Issues |
| --- | --- | :---: | --- |
| Аудит существующих тестов | Арсений | 0.5 | — (план) |
| Регрессионное тестирование миграции | Арсений | 0.5 | — (план) |
| Проверка совместимости компонентов | Арсений | 0.5 | [#34](https://github.com/Hazernit/operator-complex-python/issues/34) |
| Разработка тестовых наборов данных | Арсений | 0.5 | — (план) |
| Тестирование общих контрактов | Арсений | 0.5 | [#1](https://github.com/Hazernit/operator-complex-python/issues/1) |
| Проверка обработки ошибок приложения | Арсений | 0.5 | — (план) |
| Тестирование REST API через Postman | Арсений | 0.6 | — (план) |
| Автоматизация тестирования через pytest | Арсений | 0.6 | — (план) |
| Тестирование React через Playwright | Арсений | 0.6 | — (план) |
| Отчётность Allure | Арсений | 0.6 | — (план) |
| Генеративное тестирование Hypothesis | Арсений | 0.7 | — (план) |
| Нагрузочное тестирование вспомогательного API | Арсений | 0.7 | — (план) |
| Тестирование установки и обновления | Арсений | 0.8 | — (план) |
| Проверка стабильности приложения | Арсений | 0.9 | — (план) |
| Финальная приёмка релиза | Арсений | 1.0 | — (план) |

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
| Прототип Windows Setup.exe | Дмитрий | 0.5 | — (план) |
| Упаковка Launcher | Дмитрий | 0.5 | — (план) |
| Упаковка Python-приложения | Дмитрий | 0.5 | [#15](https://github.com/Hazernit/operator-complex-python/issues/15) |
| Автоматическая установка зависимостей | Дмитрий | 0.6 | — (план) |
| Ярлыки и меню «Пуск» | Дмитрий | 0.6 | — (план) |
| Штатное удаление приложения | Дмитрий | 0.6 | — (план) |
| Проверка контрольных сумм | Дмитрий | 0.6 | [#15](https://github.com/Hazernit/operator-complex-python/issues/15) |
| Сборка установщика через GitHub Actions | Дмитрий | 0.6 | — (план) |
| Установщик macOS DMG/PKG | Дмитрий | 0.7 | — (план) |
| Упаковка Linux AppImage/DEB | Дмитрий | 0.8 | — (план) |
| Механизм обновления приложения | Дмитрий | 0.8 | — (план) |
| Проверка обновления и отката | Дмитрий | 0.9 | — (план) |
| Исследование цифровой подписи | Дмитрий | 0.9 | — (план) |
| Публикация стабильного релиза | Дмитрий | 1.0 | — (план) |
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
| Docker-контейнеризация вспомогательного API | Дмитрий | 0.6 | — (план) |
| Dockerfile и контроль зависимостей | Дмитрий | 0.6 | — (план) |
| Docker Compose | Дмитрий | 0.7 | — (план) |
| Контейнеризация вспомогательного Go-сервиса | Дмитрий | 0.7 | — (план) |
| Изучение kind / minikube | Дмитрий | 0.8 | — (план) |
| Учебное развёртывание Kubernetes | Дмитрий | 0.8 | — (план) |
| Helm Charts | Дмитрий | 0.9 | — (план) |
| Prometheus | Дмитрий | 0.9 | — (план) |
| Grafana | Дмитрий | 0.9 | — (план) |
| Проверка обновлений и откатов | Дмитрий | 0.9 | — (план) |
| Финализация CI/CD | Дмитрий | 1.0 | — (план) |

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
| Peer Review | Команда | 0.5–1.0 | — (план) |
| Еженедельная отчётность | Команда | 0.5–1.0 | [#25](https://github.com/Hazernit/operator-complex-python/issues/25) |
| Архитектурная документация | Дмитрий | 0.5–1.0 | [#27](https://github.com/Hazernit/operator-complex-python/issues/27) |
| Подготовка демонстраций | Команда | 0.5–1.0 | — (план) |
| Финальная документация проекта | Команда | 1.0 | — (план) |
| Защита проектной деятельности | Команда | 1.0 | — (план) |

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
| [Арсений / @Arslange](https://github.com/Arslange) | Integration Engineer | QA Automation, тестирование API и UI | [QA](#direction-5) |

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
