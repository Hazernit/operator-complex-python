# Проверка источников и воспроизведения учебного маршрута

[№ 4](https://github.com/Hazernit/operator-complex-python/issues/4) · [№ 8](https://github.com/Hazernit/operator-complex-python/issues/8) · [Таблица зависимостей](../../adapters/README.md) · [Контракт воспроизведения](../../contracts/recorded-playback.md)

## Пример из исходного дерева

Запустите из корня проекта с Python 3.11 или новее. Чтение и просмотр проходят в памяти.
План состоит из двух точек на локальном поле Desktop. Время и показания принадлежат записи.

```python
import json
from adapters import MockUSV
from operator_stub.models import Point
from operator_stub.recorded_mission import MissionDraft
from operator_stub.recorded_playback import PlaybackEvent as Event

source = MockUSV()
lesson = json.loads(source.read_recording())
plan = MissionDraft(source.platform_id, (Point(2, 3), Point(4, 5)))
session = plan.prepare(lesson)
assert session.vehicle["position"] is None
session = session.transition(Event.START)
for frame in lesson["updates"]:
    session = session.transition(Event.RECORD, sequence=frame["sequence"])
    print(session.state.sequence, session.vehicle["position"])
session = session.transition(Event.FINISH)
print(session.state.status.value)
```

Ожидаются номер 1, положение X = 8 м и Y = 11 м, затем `COMPLETED`.
Это завершение просмотра. Данных о достижении точек в записи нет.

## Что проверяет модель

[MissionDraft](../../operator_stub/recorded_mission.py) представляет черновик в памяти.
Импорт и экспорт `operator-stub-route` v1 сохраняют порядок и повторяющиеся точки
в `demo-local`. Для планов Desktop действуют лимит 500 точек и границы поля
X от 0 до 100 м, Y от 0 до 70 м включительно. Эти границы не применяются к
наблюдениям Dashboard. У черновика могут отсутствовать точки и подсказка
`platform_id`. Для привязки плана к просмотру нужны хотя бы одна точка и платформа
из начального снимка.

При подготовке [DashboardV1Client](../../operator_stub/dashboard_v1.py) проверяет снимок
и все обновления, в том числе для остальных платформ. Ошибка сообщения, пропуск в
исходном файле, смена потока, неизвестный ID и запрос повторной синхронизации
отклоняют подготовку до `READY`. Точный повтор уже принятого обновления пропускается.
Повтор с изменёнными данными того же номера отклоняется до `READY`. Первичный снимок
сохраняет прежнее правило совместимости для обновления на его номере. Повтор раньше
начального снимка или для неизвестной платформы отклоняется.
Курсор общий для потока. Наблюдение другой платформы оставляет показания выбранной
платформы прежними. Изменения входного словаря после подготовки не влияют на сеанс.
Подробнее о результатах проверки событий в [протоколе #9](recorded-events-9.md).

## Проверяемые переходы

[Автомат из № 153](../../operator_stub/recorded_playback.py) остаётся единственным
источником правил переходов. Таблица ниже относится к [общей записи](../../tests/integration/fixtures/dashboard_lesson.json).

| Перед действием | Действие | Ожидаемый результат |
| --- | --- | --- |
| Черновик | Подготовить план без платформы или точек | `ValueError`, сеанс не создан |
| Черновик | Подготовить план и корректную запись | `READY`, курсор 12 |
| `READY` | `RECORD 13` до старта | `INVALID_TRANSITION`, курсор 12 |
| `READY` | `START` | `RUNNING`, курсор 12 |
| `RUNNING`, 12 | `RECORD 14` | `OUT_OF_ORDER`, можно повторить с 13 |
| `RUNNING`, 12 | `FINISH` | `INCOMPLETE_RECORDING`, сеанс продолжается |
| `RUNNING` | `PAUSE` | `PAUSED`, курсор сохранён |
| `PAUSED` | Следующий `RECORD` | `INVALID_TRANSITION` |
| `PAUSED` | `RESUME` | `RUNNING` с прежнего номера |
| `RUNNING`, 12 | Принять 13, 14, 15, 16 по порядку | `RUNNING`, курсор 16 |
| `RUNNING`, 16 | `FINISH` | `COMPLETED` |
| Любое активное | `FAIL` или `CANCEL` | `FAILED` или `CANCELLED`, курсор сохранён |
| Любое | Повтор принятого номера в пределах записи | Тот же объект сеанса |
| Терминальное | Повтор завершившего события | Тот же объект сеанса |
| Терминальное | `START` | `TERMINAL_STATE`. Для повтора откройте новый сеанс. |

Состояния проигрывателя не записываются в [формат учебной миссии](../training-data-v1.md).
Для статического плана `status`, `waypoint_index` и `observed_at` остаются `null`.
Просмотр не запускает движение, не рассчитывает прогресс по координатам и не меняет
`RecordingPlayer` или локальные модели Desktop. Управление устройствами, отдельные
сетевые процессы и проверка физического оборудования сюда не входят.

## Повторная проверка

Стандартной библиотеки достаточно для источников, маршрута и переходов.

```sh
python -S -m unittest discover -s tests -p test_platform_adapters.py -v
python -S -m unittest discover -s tests -p 'test_recorded_*.py' -v
```

Для полной проверки нужны зависимости Desktop, Backend и JSON Schema из
[набора Python tests](../../.github/workflows/tests.yml). В Linux можно использовать
отдельный профиль и платформу Qt offscreen. Команды ниже выполняются в Bash.

```sh
profile=$(mktemp -d)
export HOME="$profile" XDG_CONFIG_HOME="$profile/config" XDG_DATA_HOME="$profile/data"
export XDG_CACHE_HOME="$profile/cache" QT_QPA_PLATFORM=offscreen
python -m pytest -v tests/integration/test_mock_mission.py --basetemp "$profile/rows"
python main.py --smoke-test --screenshot "$profile/local.png"
python main.py --dashboard-fixture --smoke-test --screenshot "$profile/dashboard.png"
python scripts/release_preflight.py
```

[Сквозная проверка](../../tests/integration/test_mock_mission.py) использует штатный
Backend с отдельным хранилищем в памяти. HTTP и WebSocket проходят через ASGI
TestClient внутри процесса без слушающего порта. Снимок и обновления сверяются с
файлами источников и схемами Dashboard v1. Для каждой платформы проверяются проекции
телеметрии и маршрута по схеме training v1. В трёх тестах Qt сравниваются все семь
колонок каждой строки. Снимки `lesson-*.png` остаются в подкаталогах `$profile/rows`.
Полный прогон даёт десять успешных тестов без пропусков. Минимальное окружение
`./backend[test]` позволяет выполнить четыре теста обмена и отказа. Ещё по три
теста требуют соответственно JSON Schema и PySide6. При отсутствии этих зависимостей
pytest показывает пропуски.

У промежуточного кадра БПЛА должны отображаться скорость 0 и прочерки вместо курса
и связи. У первой строки НРТК связь равна 0. У БЭК сначала видна надпись «Нет данных»,
а после обновления появляются координаты 8 / 11. Обычный запуск Desktop и собственная
демонстрация Dashboard проверяются двумя отдельными командами. Проверка сетевого
режима из № 7 требует самостоятельного прогона с реальным транспортом.

## Независимость трёх подписок при сбое

В одном процессе открываются три клиента ASGI, три подписки WebSocket и три
сеанса просмотра с независимыми хранилищами в памяти. По запросу второго
обновления БПЛА тестовое хранилище выбрасывает `OSError`. Штатный обработчик
закрывает только этот канал с кодом 1013. Тест явно передаёт `FAIL` проигрывателю
БПЛА и проверяет сохранность первого принятого кадра. Затем обе оставшиеся
подписки получают свои обновления. Их курсоры совпадают с последними номерами
записей, и после явного `FINISH` оба сеанса переходят в `COMPLETED`.

Проверка подтверждает независимость трёх учебных сеансов и обработку ошибки
чтения внутри одного процесса. Она не проверяет изоляцию трёх процессов Gazebo, сбой
операционной системы или физическую связь. Для повтора
только этого случая достаточно окружения Backend с тестовыми зависимостями.

```sh
python -m pytest -v tests/integration/test_mock_mission.py -k three_open_streams
```
