# Методичка стажёра — Operator Complex

**Для всех ролей, этапы 0.5–1.0.** Целевая версия — не выпущенная версия приложения. Изучение ведётся на учебных данных, информационных компонентах и изолированных виртуальных примерах; физическое оборудование не подключается.

## С чего начать

| Роль | Ближайшая работа | Следующие этапы |
|---|---|---|
| Даниил / @Daniil-Ver-S | #7, согласовать #33; #6 доводит Team Lead | #38–43 |
| Матвей / @nefrvpene | #4, согласовать #5 | #47–48 |
| @Ssonamy | #24, #30, согласовать #5 | #49–50 |
| @notorious-b-i-g | #24: сравнение версий, источники и ограничения | Следующий этап согласовать с Team Lead |
| Арсений / @Arslange | #51 после решения вопроса доступа | #52–55 |
| Дмитрий / @Hazernit | #1, #2, #34, #15, PR #36/#37 | #44–46, #56–65 |

[Полная дорожная карта](TEAM_ROADMAP.md) · [Все Issues](https://github.com/Hazernit/operator-complex-python/issues)

## Рабочий процесс

1. Открыть свою Issue, прочитать её актуальную методичку, затем [ADR](ADR-001-component-architecture.md), [архитектуру](SYSTEM_ARCHITECTURE.md), [стек](TECH_STACK.md).
2. Изучить ресурсы задачи, написать план: файлы, зависимости, вход/выход, критерии, вопросы. Не менять согласованный контракт без решения Team Lead.
3. Сохранить текущие наработки. При чистом рабочем дереве выполнить git status, git fetch origin, git switch -c feature/<номер>-<название> origin/main; если ветка существует, использовать её. Не пушить в main, не force push.
4. Выполнить один небольшой вертикальный срез. Разделить интерфейс, данные, прикладную логику и инфраструктуру; не импортировать внутренности других компонентов. Проверять ошибки, пустые данные, отсутствие зависимости. Не делать фальшивых заглушек, выдающих успех.
5. Добавить тесты; для desktop сохранить существующий unittest и GUI smoke. При наличии scripts/release_preflight.py запустить его до push. Указать READY, BLOCKED или UNVERIFIED и реальные ОС/версии.
6. git status, git diff, git add конкретных файлов, git diff --cached, commit, push в свою ветку. Не публиковать секреты и окружения.
7. PR с Refs #номер, описанием, тестами, скриншотами и ограничениями. Ревью не равно merge. Принимает Team Lead.

## Как писать Issue

Цель, версия, исполнитель, зависимости и порядок, ресурсы с пояснением, разрешённые файлы, что нельзя менять, шаги реализации, тесты (happy path и ошибки), DoD, сдача и блокеры. Предыдущую постановку сохранять в details при обновлении. Не назначать все будущие задачи как текущие.

## Источники для старта

- [Git](https://git-scm.com/book/ru/v2), [GitHub PR](https://docs.github.com/pull-requests).
- [Python](https://docs.python.org/3/tutorial/), [Qt](https://doc.qt.io/qtforpython-6/), [Avalonia](https://docs.avaloniaui.net/), [React](https://react.dev/learn).
- [FastAPI](https://fastapi.tiangolo.com/tutorial/), [JSON Schema](https://json-schema.org/learn), [PostgreSQL](https://www.postgresql.org/docs/).
- [CMake](https://cmake.org/cmake/help/latest/guide/tutorial/), [Gazebo](https://gazebosim.org/docs/harmonic/), [ROS 2](https://docs.ros.org/en/jazzy/).
- [pytest](https://docs.pytest.org/), [Playwright](https://playwright.dev/docs/intro), [GitHub Actions](https://docs.github.com/actions), [Docker](https://docs.docker.com/).

Не нужно осваивать весь стек сразу. Сначала обязательные материалы конкретной задачи. Задачи остаются открытыми до фактической приёмки. Старые беты и защищённая main сохраняются.
