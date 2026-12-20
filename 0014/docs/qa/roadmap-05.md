# Контрольная точка дорожной карты 0.5

20 декабря 2026 года · [Milestone v0.5](https://github.com/Hazernit/operator-complex-python/milestone/1) · [матрица компонентов](../COMPONENT_READINESS.md) · [правила выпуска](../RELEASES.md)

**Этап открыт.** Критерии относятся к учебной виртуальной среде. Необходимы независимая проверка и решения участников. Состав DEV сохраняет Desktop 0.4.0, Launcher 0.1.0, отдельные версии Backend и Runtime. Номер этапа не меняет версии бинарных файлов.

## Основание для продолжения

[Сравнение #75](desktop-beta-comparison-18.md) фиксирует SHA-256 опубликованных Windows-архивов Technical 0.3.0-beta.1 и New Interface 0.4.0-beta.1, запуск обоих EXE, общие записи и различия экранов. Для [DEV r226](https://github.com/Hazernit/operator-complex-python/releases/tag/v0.4.0-dev.20261220T025148Z.r226.a1.b1ee3b534d78) на подготовленной Ubuntu 24.04.5 x86-64 проверен реальный DEB. SHA-256 равен `255f1eabee7d7fa3992ff3a6a18dddf62180b07e40ddd793eaea5d1a01227b11`. Установка PackageKit прошла, версия подтверждена dpkg. Запуск через `operator-complex.desktop` открыл Launcher, Desktop и трёхмерную гавань. После подтверждения предупреждения об OpenGL журнал показал `checks=3/3 outcome=ready`.

Прежние беты сохраняются. Открытые требования сравнения и миграции перенесены в #51. Повторный выпуск беты 0.4 не требуется для разработки 0.5. Это решение не означает стабильности всей линии 0.4.

## Шесть обязательств

| Issue | Проверяемая часть | Граница приёмки |
| --- | --- | --- |
| [#1](https://github.com/Hazernit/operator-complex-python/issues/1) | [Схема, источники и контекст записи](../training-data-v1.md), [проверки](../../tests/backend/contract_checks.py). Три платформы, четыре обновления и полный локальный экспорт | Участникам нужно согласовать форматы и границу команд. В #52 переданы общие примеры. Независимый Postman-отчёт не подменяется pytest |
| [#4](https://github.com/Hazernit/operator-complex-python/issues/4) | [Три сменных источника](../../adapters/), [проверка чтения, REST, WS и Qt](recorded-missions-4-8.md) | В текущей методичке предусмотрены фиксированные записи. Приёмка относится к чтению, без физического обмена |
| [#5](https://github.com/Hazernit/operator-complex-python/issues/5) | [Два повтора Waffle](gazebo-5-50/), четыре канала и 1 800 значений дальности за повтор | Для закрытия нужен согласованный объём с учётом #24 и #30. Ручное управление и остановка из исторического описания не включены |
| [#8](https://github.com/Hazernit/operator-complex-python/issues/8) | [Переходы и ошибки](../../contracts/recorded-playback.md), [маршрут и учебный просмотр](recorded-missions-4-8.md) | Состояние плеера отделено от выполнения маршрута. Исторический объём и решение QA требуют отдельной сверки |
| [#50](https://github.com/Hazernit/operator-complex-python/issues/50) | [Протокол Gazebo, Jazzy и colcon](gazebo-5-50/). Сохраняет обязательства #24, #30 и #49 | Нужны согласование выводов #24 исполнителем, повтор Gazebo и colcon на чистой машине другого участника и приёмка Team Lead |
| [#51](https://github.com/Hazernit/operator-complex-python/issues/51) | [Сравнение экранов, перенос и совместимость](desktop-migration-51/). Сохраняет #18 и #33 | Нужны решение по экранам, независимая QA и проверка поставляемых точек входа на заявленных ОС. Полная матрица поставки остаётся в #107 |

## Как повторить

В checkout с установленными зависимостями Desktop, Backend и `tests/requirements-contracts.txt` выполните

```bash
python scripts/release_preflight.py
python scripts/ci_test_runner.py
python main.py --smoke-test
python -m adapters uav
python -m pytest -q tests
python -m pytest -q tests/backend/contract_checks.py tests/dashboard_schema_test.py
dotnet test tests/launcher/OperatorComplex.Launcher.Tests.csproj -c Release -p:RestoreLockedMode=true
dotnet test tests/runtime-manager/OperatorComplex.Runtime.Tests.csproj -c Release -p:RestoreLockedMode=true
```

[CI](../../.github/workflows/tests.yml) показывает подготовку PostgreSQL 16, локального API, колесного пакета Python и проверку Runtime двумя реализациями. Для проверки Gazebo используйте [отдельную изолированную инструкцию](gazebo-5-50/). Отсутствие машины второго участника не заменяется повторными запусками от одного имени.

На машине с NVIDIA корневое окно X11 не давало контекст GL, хотя сама сцена работала. В проверяемой версии Launcher создаёт невидимое окно GTK и запрашивает профиль выше 3.3. На том же дисплее проверка с копией комплекта вернула OpenGL 4.2.0. Сравнение учитывает старшую и младшую компоненты версии. Для 3.3.0 остаётся предупреждение. Изменения драйвера не требуются.

В локальной сборке с миграцией интерфейса дважды пройдены оба профиля через `gtk-launch` в отдельном Xvfb без внешней сети. Зафиксированы готовность, изменение пикселей окон Qt и Gazebo, сохранение выбора, штатная остановка и отсутствие дочерних процессов после выхода. Для этой проверки использовался локальный манифест. Последующая правка импорта маршрута отклоняет `true` и `1.0` вместо целого номера версии и проверена [регрессией](../../tests/test_desktop_migration.py). Итоговую поставку проверяем заново по SHA из CI.

## Следующая контрольная точка

Сверить опубликованный SHA и installer QA каждой ОС, приложить ссылки к карточкам, получить решения по открытым критериям. Не закрывать Milestone по одному успешному CI. Архив [исследований A–C](../research/simulation-studio/ARCHIVE_INDEX.md) сохраняет предложения об альтернативных симуляторах, Component Manager, пресетах и Comparison Lab. Их внедрение не входит в эту приёмку.
