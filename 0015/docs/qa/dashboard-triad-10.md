# Три учебных источника в одной панели Dashboard по #10

Проверка из исходников использует три фиксированные записи из [#4](https://github.com/Hazernit/operator-complex-python/issues/4). Тест открывает панель Dashboard через главное окно Qt. Панель получает снимок REST и обновления WebSocket от штатного приложения Backend с временным хранилищем в памяти. Backend и Qt соединяются по TCP на `127.0.0.1`. [Тест](../../tests/integration/test_live_dashboard.py#L139) · [Источники записей](../../adapters/README.md) · [Задача #10](https://github.com/Hazernit/operator-complex-python/issues/10)

## Сценарий

Тест считывает каждую запись через её адаптер, который проверяет контрольную сумму файла. Поскольку записи имеют собственные курсоры, тест заранее формирует общий начальный снимок и передаёт последующие наблюдения в последовательный поток `triad-lesson`. Содержимое `vehicle`, ID, источник и UTC-время берутся из записей. Дочерний Backend получает обновления через принадлежащий тесту канал. Панель использует обычное подключение в режиме чтения.

| Время занятия, с | БПЛА | НРТК | БЭК |
| --- | --- | --- | --- |
| 0 | Актуальные данные | Актуальные данные, связь равна нулю | Нет данных |
| 1,25 | Координата X меняется. Скорость равна нулю, курс и связь неизвестны | Без изменений | Нет данных |
| 2 | Данные актуальны | Данные актуальны | Появляется первое наблюдение и маркер |
| 3 | Данные актуальны | Поступает новое наблюдение с координатой `0 / -2.5` | Данные актуальны |
| 4 до нового наблюдения | Данные устарели, строка сохранена, маркер скрыт | Данные актуальны | Данные актуальны, маркер сохранён |
| 4 после нового наблюдения | Данные актуальны, маркер возвращён | Данные актуальны | Данные актуальны |

Подмена часов свежести в клиентском потоке позволяет сохранить временные метки занятия. На переходе к устареванию тест не отправляет сообщение и не разрывает соединение. В каждой фазе сверяются состояние соединения, идентификаторы, время наблюдений, источники, все 21 значение таблицы и точные позиции ожидаемых маркеров. Отрицательная координата Y НРТК лежит за границей локальной карты, поэтому её показания остаются в таблице. Дополнительно проверяются история наблюдений, итоговый REST-снимок и сохранность локального задания и маршрута Desktop. Закрытие панели завершает её поток и сохраняет работоспособность локального Backend до завершения тестовой среды.

## Воспроизведение на Ubuntu

Из корня репозитория подготовьте зависимости в отдельном виртуальном окружении. Для сетевой изоляции нужны `unshare` и `ip`. Временный каталог из команды содержит протоколы и снимки автоматически запущенного окна Qt.

```bash
python -m pip install . './backend[test]' -r tests/integration/requirements.txt -r tests/requirements-contracts.txt
qa_dir="$(mktemp -d)"
mkdir -p "$qa_dir"/{config,data,cache,runtime,screens}
chmod 700 "$qa_dir/runtime"
set -o pipefail
env -u DISPLAY -u WAYLAND_DISPLAY unshare -Urn bash -c '
set -euo pipefail
ip link set lo up
ip -br address
test "$(ip -o link | wc -l)" = 1
export QT_QPA_PLATFORM=offscreen PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
export OPERATOR_INTEGRATION_BACKEND_ROOT="$PWD"
export XDG_CONFIG_HOME="$1/config" XDG_DATA_HOME="$1/data" XDG_CACHE_HOME="$1/cache" XDG_RUNTIME_DIR="$1/runtime"
export OPERATOR_QA_SCREENSHOTS="$1/screens"
python --version
python -m pytest -q -p anyio.pytest_plugin \
  tests/integration/test_live_dashboard.py::test_three_recorded_sources_in_one_live_dashboard \
  --junitxml="$1/triad.xml" 2>&1 | tee "$1/triad.log"
unset OPERATOR_QA_SCREENSHOTS
python -m pytest -q -p anyio.pytest_plugin tests/test_platform_adapters.py \
  tests/integration/test_mock_mission.py tests/integration/test_dashboard_network.py \
  tests/integration/test_live_dashboard.py --junitxml="$1/related.xml" 2>&1 | tee "$1/related.log"
' bash "$qa_dir"
```

## Результат и границы

Автоматический прогон выполнен на Ubuntu 24.04.5 x86‑64, Python 3.12.16, PySide6 и Qt 6.12.1. Основа исходников `3ec76b5ae17c0522bc634ee59d3cf3d7f5687130` с добавленным тестом #10. Сетевое пространство содержало только `lo`.

| Набор | Результат | Доказательства |
| --- | --- | --- |
| Три источника в штатной панели | 1 прошёл за 1,56 с | `triad.xml`, `triad.log`, `dashboard-triad.json` с шестью состояниями панели и три PNG |
| Адаптеры, учебная миссия, Dashboard по сети и интеграционные тесты штатной панели | 42 прошли за 16,98 с, включая сценарий #10. Одно известное предупреждение Starlette/httpx | `related.xml`, `related.log` |

Установленный Linux Desktop, Windows, macOS и физические платформы требуют собственных испытаний. Результат относится к учебной телеметрии в режиме чтения. Для передачи команд, подключения оборудования и проверки режимов управления требуется отдельное архитектурное решение. Испытания Gazebo из этапа 0.5 в этот прогон не входят. [Контракт Dashboard](../dashboard-v1.md) · [QA Dashboard #96](https://github.com/Hazernit/operator-complex-python/issues/96) · [Границы интеграции #117](https://github.com/Hazernit/operator-complex-python/issues/117) · [Реестр #194](https://github.com/Hazernit/operator-complex-python/issues/194)
