# Проверка контрактов Dashboard по #52

Проверяем локальный read-only API на фиксированных учебных данных. [Задача #52](https://github.com/Hazernit/operator-complex-python/issues/52) · [Dashboard v1](../dashboard-v1.md) · [Dashboard v2](../dashboard-v2.md) · [Схемы и примеры](../../contracts/README.md)

## Что проверяет каждый инструмент

| Проверка | Где выполняется |
| --- | --- |
| OpenAPI 3.1, снимок Dashboard v1, пустой набор, повтор чтения после ошибки 422, каталог и карточка записи, ошибка 404 | [Коллекция Postman](../../tests/backend/postman/dashboard-readonly.postman_collection.json) через Newman по HTTP к временному слушателю Backend на `127.0.0.1`. Запускаются профили `demo` и `empty` |
| Полный контракт ответа, границы полей, `null` и нулевые значения, ошибки репозитория и недопустимые методы | pytest и HTTPX через ASGI. Используются [тесты API снимка](../../tests/backend/test_vehicles_api.py) и [тесты API каталога](../../tests/backend/test_recordings_api.py) |
| REST и WebSocket v1/v2, совместимость с клиентами и общими схемами, `vehicle_update`, пересинхронизация, смена эпохи и недоступный курсор | [Проверки контрактов](../../tests/backend/contract_checks.py) и [тесты потока](../../tests/backend/test_telemetry_live.py) |
| HTTP и WebSocket по сокетам, повторное подключение и отображение учебных данных | [Тесты локальной панели Dashboard](../../tests/integration/test_live_dashboard.py) и Qt в режиме `offscreen` |

Коллекция добавляет независимый от Python-клиента способ проверить HTTP-ответы запущенного сервера. В ней семь GET-запросов. `demo` проверяет снимок из трёх платформ, включая нулевую скорость и неизвестные показания, каталог и запись `lidar-room`. `empty` проверяет пустые снимок и каталог. Ожидаемые ошибки 404 и 422 входят в сценарий. За WebSocket, недопустимые JSON-примеры и валидацию по полным JSON Schema отвечают указанные наборы pytest. Ни один запуск не требует физической платформы, Gazebo или внешнего сервера.

## pytest

Из корня репозитория с Python 3.11 или новее установите зависимости в отдельное виртуальное окружение и выполните целевые проверки.

```sh
python -m pip install . './backend[test]' -r tests/integration/requirements.txt -r tests/requirements-contracts.txt
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q -p anyio.pytest_plugin \
  tests/backend/test_vehicles_api.py tests/backend/test_recordings_api.py \
  tests/backend/test_telemetry_live.py tests/backend/contract_checks.py \
  tests/integration/test_live_dashboard.py
```

## Postman и Newman

Для ручного просмотра импортируйте коллекцию в Postman. В переменной `baseUrl` укажите адрес отдельно запущенного локального API, а в `fixtureProfile` — `demo` или `empty` по данным сервера. Запустите всю коллекцию по порядку. Повторный GET сравнивает ответ со снимком из начала того же прогона. По умолчанию указаны `http://127.0.0.1:8000` и `demo`.

Для автоматического прогона установите Newman 6.2.1 и зафиксированные транзитивные зависимости из npm lock-файла во временном каталоге. [Скрипт запуска](../../tests/backend/run_postman_contracts.py) поднимет локальное приложение отдельно для каждого профиля. Передайте путь к Newman и укажите новый каталог для проверки. В нём сохраняются отчёты `demo.json` и `empty.json`. Python-окружение должно содержать Backend из шага выше. [Документация Newman](https://learning.postman.com/docs/reference/newman-cli/installing-running-newman/)

```sh
qa_dir="$(mktemp -d)"
mkdir "$qa_dir/newman"
cp tests/backend/postman/{package.json,package-lock.json} "$qa_dir/newman/"
npm ci --prefix "$qa_dir/newman" --ignore-scripts --no-audit --no-fund
python tests/backend/run_postman_contracts.py --newman "$qa_dir/newman/node_modules/.bin/newman" --output "$qa_dir/newman-results"
```

Для каждого профиля нужны семь выполненных запросов и 19 проверок без ошибок и пропусков. Скрипт проверяет отдельные записи `executions` в отчёте. Newman 6.2.1 для `pm.test.skip` сохраняет `pending=0`, поэтому одно поле статистики не выявляет пропуски. Скрипт пытается выполнить оба профиля и возвращает ошибку, если хотя бы один не прошёл.

[Dashboard Newman CI](../../.github/workflows/dashboard-newman.yml) запускает оба профиля на Ubuntu в отдельном сетевом пространстве только с `lo`. Артефакт содержит SHA checkout, версии инструментов, журнал и необработанные JSON. Сбой сохраняет статус ошибки и оставляет доступные отчёты для диагностики.

## Результаты и передача на независимую проверку

Прогон автоматизации выполнен на Ubuntu 24.04.5 x64 с Python 3.12.16, Node.js 24.22.3 и Newman 6.2.1. Основа — коммит `00b6ef7f88dd8faf31184fc21f3f7c871cfd0b79` с рабочими изменениями #52. Проверки шли в сетевом пространстве `unshare -Urn`. Команда `ip -br address` показала только интерфейс `lo`.

| Набор | Результат | Доказательства |
| --- | --- | --- |
| pytest, контракты REST/WS, схемы и локальная панель | 158 тестов прошли. Одно ранее известное предупреждение Starlette/httpx | Вывод pytest |
| Newman, профиль `demo` | 7 запросов, 19 успешных проверок, ошибок нет | `demo.json` |
| Newman, профиль `empty` | 7 запросов, 19 успешных проверок, ошибок нет | `empty.json` |

При повторе укажите SHA исходников, ОС, версии Python и Newman, команды и итог каждого набора. Приложите исходные отчёты. Неудачу прогона фиксируйте отдельно от случая, когда тест не запускался.

Независимую проверку по #52 проводит @notorious-b-i-g. Заключение и результаты привязываются к SHA и общим примерам #1/#146. Интеграционный прогон от имени владельца подтверждает автоматические проверки на указанной среде. Статус независимого QA и согласование форматов фиксируются отдельными результатами в [#52](https://github.com/Hazernit/operator-complex-python/issues/52) и [реестре #194](https://github.com/Hazernit/operator-complex-python/issues/194).
