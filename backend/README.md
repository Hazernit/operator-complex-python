# Backend · Dashboard v1

Локальный модуль FastAPI возвращает снимок учебной сессии по `GET /api/v1/vehicles`.
По умолчанию в памяти три синтетических объекта. Для работы достаточно Python
и зависимостей [этого пакета](pyproject.toml). Desktop запускается независимо.

## Установка и запуск

Запускайте команды из корня репозитория. Поддерживается Python 3.11+, рекомендуется 3.12.
Используйте отдельное окружение, чтобы сохранить автономную установку Desktop.

**macOS и Linux**

```sh
python3.12 -m venv backend/.venv
source backend/.venv/bin/activate
python -m pip install "./backend[test]"
python -m uvicorn backend.main:create_app --factory --host 127.0.0.1 --port 8000 --workers 1
```

**Windows PowerShell**

```powershell
py -3.12 -m venv backend\.venv
.\backend\.venv\Scripts\python.exe -m pip install "./backend[test]"
.\backend\.venv\Scripts\python.exe -m uvicorn backend.main:create_app --factory --host 127.0.0.1 --port 8000 --workers 1
```

Для запуска без тестовых зависимостей достаточно `python -m pip install ./backend`.
Остановка сервера — `Ctrl+C`. Используйте один процесс на `127.0.0.1`.
У каждого процесса своя память и собственный `stream_id`. Аутентификации нет.
При перезапуске создаётся новая сессия с начальным `sequence = 0`.

[Swagger UI](http://127.0.0.1:8000/docs) · [OpenAPI JSON](http://127.0.0.1:8000/openapi.json).

## Запрос и ответ

Во втором терминале выполните команду ниже. В Windows используйте `curl.exe`.

```sh
curl -i http://127.0.0.1:8000/api/v1/vehicles
```

HTTP 200, `Content-Type: application/json`, `Cache-Control: no-store`.
Значение `stream_id` меняется при создании сессии.

```json
{
  "schema_version": 1,
  "stream_id": "f960444a8eec4340b67fe945efa48169",
  "sequence": 0,
  "vehicles": [
    {
      "id": "fixture-uav", "label": "БПЛА", "source": "fixture",
      "observed_at": "2026-12-12T12:00:01Z", "position": {"x_m": 18.0, "y_m": 50.0},
      "heading_deg": 90.0, "speed_mps": 1.2, "battery_pct": 85.0, "link_pct": 90.0
    },
    {
      "id": "fixture-ugv", "label": "НРТК", "source": "fixture",
      "observed_at": "2026-12-12T12:00:01Z", "position": {"x_m": 18.0, "y_m": 30.0},
      "heading_deg": 45.0, "speed_mps": 0.0, "battery_pct": 76.0, "link_pct": 88.0
    },
    {
      "id": "fixture-usv", "label": "БЭК", "source": "fixture",
      "observed_at": null, "position": null,
      "heading_deg": null, "speed_mps": null, "battery_pct": null, "link_pct": null
    }
  ]
}
```

Пустой источник также возвращает HTTP 200.

```json
{"schema_version":1,"stream_id":"empty","sequence":0,"vehicles":[]}
```

По [согласованному контракту #7](https://github.com/Hazernit/operator-complex-python/issues/7#issuecomment-7651975550)
все поля записи обязательны. `null` означает отсутствие показания, ноль сохраняет
своё значение. `position` содержит пару локальных координат в метрах либо `null`
целиком. Курс — в градусах [0, 360), скорость — в м/с от нуля, заряд и связь —
от 0 до 100 %. `observed_at` передаётся в UTC с `Z`. Для оценки свежести нужны
часы учебного воспроизведения. Историческая дата фикстуры сохраняется.

| HTTP | Когда возвращается | Пример |
| --- | --- | --- |
| 404 | Такого маршрута нет | `GET /api/v1/vehicles/unknown` |
| 405 | Метод не поддерживается, ответ содержит `Allow: GET` | `POST /api/v1/vehicles` |
| 422 | Запрос содержит параметры, у полного снимка их нет | `GET /api/v1/vehicles?after=12` |
| 500 | Данные источника нарушают контракт | Повторяющийся ID |
| 503 | Источник временно недоступен | Ошибка чтения |

Ошибки возвращают JSON с полем `detail`. Например, для `?after=12` ответ имеет вид
`{"detail":"Некорректные параметры запроса"}`. Параметры подписки относятся к
потоку [#3](https://github.com/Hazernit/operator-complex-python/issues/3).

## Структура и замена источника

| Модуль | Ответственность |
| --- | --- |
| [main.py](main.py) | `create_app(repository=None)` создаёт приложение и внедряет хранилище на время сессии |
| [vehicles/router.py](vehicles/router.py), [errors.py](errors.py) | HTTP, `Depends`, OpenAPI и обработка ошибок |
| [vehicles/service.py](vehicles/service.py) | Одна операция чтения, проверка всего снимка, преобразование ошибок источника |
| [vehicles/models.py](vehicles/models.py) | Строгие неизменяемые DTO Pydantic 2 для Dashboard v1 |
| [vehicles/repository.py](vehicles/repository.py) | Интерфейс `VehicleRepository.snapshot()` |
| [vehicles/memory.py](vehicles/memory.py), [vehicles/fixtures.py](vehicles/fixtures.py) | Состояние учебной сессии и начальные записи |

Каждое чтение получает один неизменяемый снимок вместе с парой `stream_id`
и `sequence`. Внутренний метод `replace` под той же блокировкой формирует
и проверяет полную замену одной записи и увеличивает общий счётчик на единицу.
При ошибке состояние сохраняется. Сериализация выполняется после освобождения
блокировки. Старые читатели продолжают видеть соответствующую им версию.
Менять состав объектов можно только в новой сессии.

Чтобы использовать локальную учебную запись, передайте фабрике свой репозиторий.
Файл должен содержать полный снимок v1 с источниками `fixture` или `recording`.
Пример создаёт приложение на пустом наборе.

```python
from backend.main import create_app
from backend.vehicles.memory import InMemoryVehicleRepository
from backend.vehicles.models import VehiclesSnapshot

initial = VehiclesSnapshot(schema_version=1, stream_id="empty", sequence=0, vehicles=())
app = create_app(InMemoryVehicleRepository(initial))
```

Для файла замените создание `initial` на `VehiclesSnapshot.model_validate_json(path.read_bytes())`,
где `path` — локальный `pathlib.Path`. HTTP-загрузка файлов, команды, WebSocket,
постоянное хранение и доступ к оборудованию в этот модуль не входят.

## Проверки

В окружении Backend из корня репозитория выполните

```sh
python -m pip check
python -m pytest -q tests/backend
python scripts/release_preflight.py
```

HTTPX обращается к приложению через ASGI. Тесты передают байты ответа в
`DashboardV1Client`, проверяют конкурирующие операции, ошибки и схему OpenAPI.
В [Python tests](../.github/workflows/tests.yml) отдельное задание Backend проверяет
установленный пакет без Desktop и запускает pytest на Python 3.11 и 3.12.
При наличии общих схем оно также проверяет HTTP-ответы по Dashboard v1.

Для совместной проверки с [#1](https://github.com/Hazernit/operator-complex-python/issues/1)
нужны `contracts/dashboard/v1/` и тестовые зависимости той ветки. После появления
этих файлов в общей копии выполните отдельный прогон

```sh
python -m pip install -r tests/requirements-contracts.txt
python -m pytest -q tests/backend/contract_checks.py tests/dashboard_schema_test.py tests/test_dashboard_contract.py
```

Схемы и примеры читаются с диска. В отдельном окружении Desktop с установленным
корневым пакетом проверьте автономный запуск при остановленном сервере

```sh
python -m unittest discover -s tests -v
python main.py --smoke-test
python main.py --dashboard-fixture --smoke-test
```

[ADR-001](../docs/ADR-001-component-architecture.md) · [Стек](../docs/TECH_STACK.md) ·
[Архитектура](../docs/SYSTEM_ARCHITECTURE.md)
