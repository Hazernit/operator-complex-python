# Общие контракты данных

## Runtime v1

[Дополнение к ADR-001](../docs/runtime-v1.md) определяет локальный Runtime для Desktop и
Simulation. Схемы и примеры лежат в [runtime/v1](runtime/v1/). Python и .NET проверяют
[один набор fixtures](../tests/runtime/cases.json).

## Dashboard v1

[Решение #7](https://github.com/Hazernit/operator-complex-python/issues/7#issuecomment-7651975550)
и [задача #1](https://github.com/Hazernit/operator-complex-python/issues/1) задают обмен
локальными учебными данными только для чтения. Схемы JSON Schema Draft 2020-12 можно
использовать из любого языка. Версия обмена независима от версии приложения.

| Документ | Назначение | Пример |
| --- | --- | --- |
| [vehicle](dashboard/v1/vehicle.schema.json) | Полная запись внутри обоих транспортных сообщений | [Запись с нулями](dashboard/v1/examples/valid/vehicle.json) |
| [snapshot](dashboard/v1/snapshot.schema.json) | Согласованный список с курсором | [Три объекта](dashboard/v1/examples/valid/snapshot.json) · [Пустой](dashboard/v1/examples/valid/snapshot-empty.json) |
| [vehicle_update](dashboard/v1/vehicle_update.schema.json) | Полная замена одной записи по ID | [Следующее обновление](dashboard/v1/examples/valid/vehicle_update.json) |
| [resync_required](dashboard/v1/resync_required.schema.json) | Запрос нового снимка с причиной, без обязательного sequence | [Курсор недоступен](dashboard/v1/examples/valid/resync_required.json) |

[Аудит, единицы, версионирование и инструкция Backend / Frontend](../docs/dashboard-v1.md)

### Проверка из корня репозитория

В отдельном окружении Python 3.12 выполните следующие команды.

```sh
python -m pip install -r tests/requirements-contracts.txt
python -m pytest -q tests/dashboard_schema_test.py tests/test_dashboard_contract.py
python -m unittest discover -s tests -p "test_dashboard*.py" -v
```

После установки проверки работают офлайн. Pytest валидирует схемы, примеры и границы.
Штатный unittest также воспроизводит примеры через DashboardV1Client без зависимости
от jsonschema. Текущий workflow Python tests запускает только unittest. Для проверки
схем нужен отдельный запуск pytest. Для Qt-демонстрации с установленными зависимостями
desktop используйте `python main.py --dashboard-fixture --smoke-test`.

Файлы из [invalid](dashboard/v1/examples/invalid/) должны отклоняться схемами.
В [semantic](dashboard/v1/examples/semantic/) лежат структурно корректные документы.
Снимок с повторным ID недопустим. Обновление 14 сразу после снимка 12 требует
повторной синхронизации. Имя до первого дефиса соответствует имени схемы.
