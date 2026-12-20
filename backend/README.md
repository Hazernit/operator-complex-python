# Backend · Dashboard v1

Локальный модуль FastAPI возвращает снимок учебной сессии по `GET /api/v1/vehicles`
и публикует обновления по `/api/v1/telemetry/live`.
По умолчанию в памяти три синтетических объекта. Для локального запуска достаточно Python
и зависимостей [этого пакета](pyproject.toml). PostgreSQL не требуется. Desktop запускается независимо.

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

Во втором терминале запросите снимок, проверьте ошибки маршрута и параметров и получите
спецификацию OpenAPI. В Windows используйте `curl.exe`.

```sh
curl -i http://127.0.0.1:8000/api/v1/vehicles
curl -i http://127.0.0.1:8000/api/v1/vehicles/unknown
curl -i 'http://127.0.0.1:8000/api/v1/vehicles?after=12'
curl -i http://127.0.0.1:8000/openapi.json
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
| 500 | Снимок нарушает контракт или произошла внутренняя ошибка | Повторяющийся ID или сбой репозитория |
| 503 | Источник временно недоступен | Ошибка чтения |

Ошибки возвращают JSON с полем `detail`. Для неизвестного маршрута это
`{"detail":"Not Found"}`, для `?after=12` — `{"detail":"Некорректные параметры запроса"}`.
Параметры подписки относятся к потоку [#3](https://github.com/Hazernit/operator-complex-python/issues/3).

## Структура и замена источника

| Модуль | Ответственность |
| --- | --- |
| [main.py](main.py) | `create_app(repository=None)` создаёт приложение и внедряет хранилище на время сессии |
| [vehicles/router.py](vehicles/router.py), [errors.py](errors.py) | HTTP, `Depends`, OpenAPI и обработка ошибок |
| [vehicles/service.py](vehicles/service.py) | Одна операция чтения, проверка всего снимка, преобразование ошибок источника |
| [vehicles/models.py](vehicles/models.py) | Строгие неизменяемые DTO Pydantic 2 для Dashboard v1 |
| [vehicles/repository.py](vehicles/repository.py) | Интерфейсы чтения снимка и следующего события |
| [vehicles/memory.py](vehicles/memory.py), [vehicles/fixtures.py](vehicles/fixtures.py) | Снимок, ограниченная история и начальные записи |
| [live.py](live.py), [demo.py](demo.py) | WebSocket и опциональное синтетическое воспроизведение |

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
где `path` — локальный `pathlib.Path`. Фабрика подключает WebSocket, когда репозиторий
реализует `TelemetryRepository`. Для источника с одним методом `snapshot()` доступен REST.

## WebSocket учебной телеметрии

`GET /api/v1/vehicles` возвращает снимок и курсор `(stream_id, sequence)`. Откройте
`/api/v1/telemetry/live?stream_id=<id>&after=<sequence>`, подставив оба поля из этого
снимка. Сервер передаст сохранённые события с номерами строго больше `after` и продолжит
передачу новых. Поле `vehicle` содержит полную запись, включая `null` в отсутствующих
показаниях. Клиенту следует заменять запись целиком.

Для демонстрации запустите отдельную фабрику приложения с синтетическим обновлением раз
в секунду. Выполняйте команды из корня репозитория в виртуальном окружении.

```bash
python -m pip install -e './backend[test]'
python -m uvicorn backend.demo:create_demo_app --factory --host 127.0.0.1 --port 8000 --workers 1
```

В другом терминале того же окружения выполните пример. Курсор для WebSocket берётся из
фактического REST-ответа.

```bash
python - <<'PY'
import asyncio
from urllib.parse import urlencode

import httpx
from websockets.asyncio.client import connect


async def main():
    async with httpx.AsyncClient(base_url="http://127.0.0.1:8000", trust_env=False) as http:
        response = await http.get("/api/v1/vehicles")
        response.raise_for_status()
        snapshot = response.json()
    query = urlencode({"stream_id": snapshot["stream_id"], "after": snapshot["sequence"]})
    print("REST", snapshot["stream_id"], snapshot["sequence"])
    async with connect(f"ws://127.0.0.1:8000/api/v1/telemetry/live?{query}", proxy=None) as ws:
        print("WS", await asyncio.wait_for(ws.recv(), timeout=5))


asyncio.run(main())
PY
```

Например, для снимка с `sequence=12` клиент подписывается с `after=12` и получает
`vehicle_update` с `sequence=13`, затем с `sequence=14`, если оба обновления появились
в этой сессии. Полные документы есть в
[примерах Dashboard v1](../contracts/dashboard/v1/examples/valid).

Если курсор опережает текущий, вышел за пределы истории или относится к другой сессии,
сервер отправляет `resync_required` с текущим `stream_id` и
`reason="cursor_unavailable"`, затем закрывает соединение с кодом `1000`. Клиент запрашивает
новый REST-снимок и открывает WebSocket с новым курсором. Внутренний источник публикует
полные записи через `InMemoryVehicleRepository.replace()`. Смена состава объектов
выполняется через `start_session()`, который выдаёт новый `stream_id` и начинает с
`sequence=0`.

История хранит 256 событий на процесс. Для каждого соединения сервер держит максимум
один кадр в отправке и ждёт новые события без отдельной очереди. Клиент, отставший за
пределы истории, получает `resync_required`. Если отправка заблокирована дольше 10 секунд,
сервер пытается закрыть соединение с кодом `1013`. После перезапуска процесса открывается
новая сессия. Прототип рассчитан на один Uvicorn worker и локальные учебные данные.

При временной недоступности источника сервер завершает WebSocket с кодом `1013`, при
ошибке DTO или последовательности — с `1011`. Кадр данных от клиента завершает
соединение с кодом `1008`. После разрыва Dashboard помечает предыдущие показания как
устаревшие и при восстановлении заново запрашивает REST-снимок перед подпиской. Клиент,
сохранивший снимок и курсор, также может запросить пропущенные обновления из буфера.
Сервер сохраняет `observed_at` записи и явные `null`. Свежесть показаний определяется
относительно часов учебного воспроизведения, независимо от состояния соединения.

## Dashboard v2

Для наблюдений локальной учебной Simulation используется отдельная
[версия контракта](../docs/dashboard-v2.md). Параметр
`create_app(simulation_repository=...)` включает маршруты v2 рядом с обычным API v1.
Учебный источник публикует данные внутри сервера через `InMemoryVehicleRepositoryV2`.
Запуск обычного сервера сохраняет набор маршрутов v1.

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
При наличии общих схем оно также проверяет ответы REST и WebSocket по обеим версиям.

Для проверки по схемам [#1](https://github.com/Hazernit/operator-complex-python/issues/1)
установите тестовые зависимости и выполните

```sh
python -m pip install -r tests/requirements-contracts.txt
python -m pytest -q tests/backend/contract_checks.py tests/dashboard_schema_test.py tests/test_dashboard_contract.py
```

Схемы и примеры читаются с диска. Для интеграционного прогона на Linux в тестовом
окружении с установленными Backend и Desktop выполните из корня репозитория

```sh
python -m pip install . -r tests/integration/requirements.txt
QT_QPA_PLATFORM=offscreen OPERATOR_INTEGRATION_BACKEND_ROOT="$PWD" python -m pytest -q tests/integration
```

Этот набор поднимает проектный FastAPI на loopback и проверяет обмен с Dashboard
по HTTP и WebSocket. В отдельном окружении Desktop с установленным корневым пакетом
проверьте автономный запуск при остановленном сервере

```sh
python -m unittest discover -s tests -v
python main.py --smoke-test
python main.py --dashboard-fixture --smoke-test
```

## Опциональное хранение в PostgreSQL

Профиль PostgreSQL использует те же REST и WebSocket Dashboard v1. Установите
серверный extra и задайте `OPERATOR_POSTGRES_URL` в окружении. Для него подходит
URL вида `postgresql+psycopg://user@127.0.0.1/dbname`. Обычная фабрика
`backend.main:create_app` использует данные в памяти. Desktop запускается отдельно.

```bash
python -m pip install './backend[postgres]'
python -m alembic -c backend/alembic.ini upgrade head
python -m uvicorn backend.postgres:create_postgres_app --factory --host 127.0.0.1 --port 8000
```

Первый запуск создаёт сессию с тремя синтетическими объектами. При перезапуске
сервер читает сохранённые снимок, курсор и историю. Учебный источник может передавать
записи через `PostgresVehicleRepository.replace()` и менять состав через
`start_session()`. Например, пока сервер запущен, можно записать одно синтетическое
обновление из другого процесса и увидеть его в WebSocket.

```python
from backend.vehicles.postgres import PostgresVehicleRepository, create_postgres_engine

engine = create_postgres_engine()
try:
    repository = PostgresVehicleRepository(engine)
    snapshot = repository.snapshot()
    example = snapshot.vehicles[0].model_copy(update={"battery_pct": 80})
    repository.replace(example)
    print(repository.history(snapshot.stream_id, after=snapshot.sequence))
finally:
    engine.dispose()
```

Текущий снимок и полное обновление записываются в одной транзакции. Блокировка
строки активной сессии упорядочивает параллельные публикации. Первичный ключ истории
`(stream_id, sequence)` обслуживает чтение следующего события и постраничное чтение
завершённых сессий через `history()`. WebSocket проверяет наличие новых событий
каждые 250 мс, освобождая соединение с БД между опросами. Старый курсор завершённой
сессии получает `resync_required`, даже если её история доступна. Сеансы БД и метки
записи используют UTC, а исходные `observed_at` и `null` сохраняются в данных.
История хранится без автоматического удаления. `alembic downgrade base` удаляет
таблицы этого профиля вместе с историей.

Для тестов задайте `OPERATOR_TEST_POSTGRES_URL` на отдельный локальный тестовый
сервер. Для каждой проверки роль с правом `CREATEDB` создаёт и удаляет отдельную
случайно названную БД. Миграции и тесты используют эти временные БД.

```bash
python -m pip install './backend[test,postgres]'
python -m pytest -q tests/backend/test_postgres_vehicle_repository.py
```

[ADR-001](../docs/ADR-001-component-architecture.md) · [Стек](../docs/TECH_STACK.md) ·
[Архитектура](../docs/SYSTEM_ARCHITECTURE.md)

## Каталог учебных записей v1

Тот же сервер без PostgreSQL отдаёт метаданные трёх [примеров](../examples/).
Список совпадает с [автономным каталогом Web](../frontend/web/src/data/demo-recordings.json).
Его [копия в пакете Backend](demo-recordings.json) проверяется тестом на совпадение
при каждом изменении. Установка одного пакета не требует исходников другого.

```sh
curl -i http://127.0.0.1:8000/api/v1/recordings
curl -i http://127.0.0.1:8000/api/v1/recordings/lidar-room
```

Первый запрос возвращает объект с полями `schemaVersion` и `recordings`.
Второй возвращает одну запись.

```json
{"id":"lidar-room","title":"Сканирование помещения","file":"lidar-room.txt","sensors":["lidar"],"durationSeconds":20,"frameCount":41}
```

Поиск выполняется по ID, без чтения пути из запроса. Для отсутствующего ID сервер
возвращает 404, для неверного формата или параметра запроса — 422. Поддерживается
только чтение. В памяти допускается до 500 описаний, входной JSON ограничен 256 КиБ.
Состав каталога при создании приложения можно задать через `create_app(recordings=...)`.
Проверка из корня проекта — `python -m pytest -q tests/backend/test_recordings_api.py`.

### Проверка локальной учебной записи rosbag2

На стенде Ubuntu с ROS 2 Jazzy, `rosbag2_py`, PyYAML и плагином хранилища
выполните из корня проекта две команды.

```bash
source /opt/ros/jazzy/setup.bash
/usr/bin/python3 -m backend.bag_audit ~/lesson ~/lesson-counts.json
```

Для проверки подходит закрытая доверенная запись из лаборатории с `metadata.yaml`
до 64 КиБ и одним файлом SQLite3 или MCAP до 64 МиБ без внешнего сжатия.
Утилита последовательно читает изолированную копию (до 1 млн сообщений),
не публикует данные в ROS и не переписывает оригиналы. Выберите новое имя JSON.
Код выхода 0 означает совпадение, 1 — расхождение с сохранением отчёта, 2 — ошибку.

Откройте JSON в разделе «Отчёты». Для анализа используйте фактическое
число сообщений `readMessages`. Общий счётчик `metadataMessages`, сумма
по темам `topicMessages` и сумма по файлам `fileMessages` сохранены раздельно.
В некоторых записях Jazzy на 420 прочитанных сообщений приходится 840 по файлам.
Универсального коэффициента пересчёта нет. SHA-256 относится к файлу хранилища.
Совпадение чисел не доказывает подлинность архива или полноту поступления данных.

В локальный каталог `InMemoryRecordings` можно включить до 32 таких отчётов
в необязательном массиве `audits`. API отдаёт их при чтении каталога.
Старый формат сохраняется при отсутствии массива. HTTP не принимает пути,
архивы или команды. Число кадров TXT в `recordings` учитывается отдельно.
