# Dashboard v2 для учебной Simulation

Dashboard v2 добавляет значение `simulation` для наблюдений текущей локальной
учебной сцены. `fixture` обозначает синтетический пример, `recording` —
воспроизведение сохранённых данных, включая запись прошлого занятия Simulation.
Единицы, обязательные поля, `null`, ноль и правила курсора описаны в
[Dashboard v1](dashboard-v1.md). Время наблюдения передаётся в UTC по часам
учебного источника. При неизвестном времени передаётся `null`.

| Граница | Dashboard v1 | Dashboard v2 |
| --- | --- | --- |
| Снимок | `GET /api/v1/vehicles` | `GET /api/v2/vehicles` |
| Поток | `/api/v1/telemetry/live` | `/api/v2/telemetry/live` |
| Версия всех конвертов | `schema_version: 1` | `schema_version: 2` |
| Источники | `fixture`, `recording` | `fixture`, `recording`, `simulation` |
| Клиент Desktop | `DashboardV1Client` | `DashboardV2Client` |

Валидируйте сообщения по [схемам v2](../contracts/dashboard/v2/) и используйте
[примеры](../contracts/dashboard/v2/examples/) в тестах потребителей. Оба клиента
проверяют ожидаемую версию. Новые производители передают целые токены для версии и
курсора и используют расширенную запись UTC, например `2026-12-12T12:00:01Z`.

## Подключение источника

1. Создайте `InMemoryVehicleRepositoryV2` с начальным `VehiclesSnapshotV2` и передайте его в
   `create_app(simulation_repository=repository)`. По умолчанию FastAPI регистрирует
   только v1. У маршрутов v1 и v2 отдельные репозитории и курсоры.
2. Учебный адаптер передаёт серверу полные записи `VehicleV2` через `replace()`.
   При смене сцены или набора объектов вызовите `start_session()`. Подписчики
   получат `resync_required` и запросят новый снимок.
3. Потребитель #104 передаёт снимок `DashboardV2Client`, подписывается по
   `cursor.subscription_path` и отмечает состояние источника через
   `DashboardView`. Происхождение каждой записи доступно в `platform.source`.
   При переходе между версиями создайте клиент нужной версии и получите свежий снимок.

Доступ к API только для чтения на локальном loopback. Удаление подключения
`simulation_repository` оставляет маршруты v1 доступными. Смешанные версии и
курсоры старых занятий отклоняются. Поставка Simulation, адаптер Gazebo и
штатный сетевой вызов из основного окна относятся к
[#104](https://github.com/Hazernit/operator-complex-python/issues/104).

## Воспроизведение

Из корня репозитория в окружении с Backend и Desktop выполните

```sh
python -m pip install -e . './backend[test]' -r tests/requirements-contracts.txt
python -m pytest -q tests/backend/contract_checks.py
python -m pytest -q tests/integration/test_dashboard_network.py -k simulation_source
```

Последний тест поднимает локальный FastAPI, передаёт снимок и два обновления
клиенту Desktop, сбрасывает сессию и проверяет повторную синхронизацию. Источником
служит тестовый репозиторий с общими примерами v2.
