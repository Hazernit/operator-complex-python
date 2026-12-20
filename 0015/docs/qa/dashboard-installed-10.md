# REST и WebSocket в установленном Ubuntu Desktop по #10

**PASS для опубликованного DEB r264 на Ubuntu.** Штатная панель получила по REST снимок трёх учебных платформ и приняла обновления через WebSocket. Когда данные БПЛА устарели, НРТК и БЭК продолжили обновляться. Следующее наблюдение восстановило БПЛА. Прямой вход установленного Desktop запущен без параметров, панель открыта через «Учебная телеметрия API», порт введён в штатном поле. [Задача #10](https://github.com/Hazernit/operator-complex-python/issues/10) · [DEV r264](https://github.com/Hazernit/operator-complex-python/releases/tag/v0.5.0-dev.20261220T074602Z.r264.a1.7d65336cf0ae)

## Сценарий и вопрос о времени

Тестовый Backend запускает штатное приложение из тех же исходников с репозиторием в памяти. ОС назначает свободный порт сокету на `127.0.0.1`. Тест передаёт наблюдения по каналу межпроцессного обмена, доступному только стенду. Приложение использует общедоступные маршруты чтения. Три записи загружаются обычными адаптерами #4 с проверкой файлов. Стенд объединяет их в один поток и отмечает воспроизведённые наблюдения текущим UTC. Исходные метки также записаны в артефакт. Нули, `null`, идентификаторы и значения измерений сохраняются. Переход в «Данные устарели» наступает по штатным часам установленного клиента. [Учебные адаптеры](../../adapters/README.md) · [Тестовый Backend](../../tests/integration/dashboard_test_backend.py)

| Фаза | БПЛА | НРТК | БЭК |
| --- | --- | --- | --- |
| `initial` | Актуальные данные | Актуальные данные, связь и скорость равны нулю | Нет данных |
| `all-current` | Скорость равна нулю, курс и связь неизвестны | Обновление позиции `0 / -2.5` | Первое наблюдение, позиция `8 / 11` |
| `uav-stale` | Устаревшие данные, маркер скрыт | Актуальные данные | Актуальные данные, маркер сохранён |
| `recovered` | Актуальные данные, маркер возвращён в `22.5 / 50` | Актуальные данные | Актуальные данные |

Через AT-SPI прочитаны все 21 значение таблицы в каждой фазе. Маркеры видны на подлинных снимках X11. Отрицательные Y НРТК остаются в таблице за пределами карты. Журнал Backend содержит один запрос `GET /api/v1/vehicles`, одну подписку `/api/v1/telemetry/live?stream_id=installed-triad-10&after=2` и её штатное завершение. После закрытия панели контрольный GET проверил итоговый снимок и доступность Backend. Главное окно оставалось открытым и затем вышло по штатному закрытию с кодом `0`. [Исполняемый тест](../../tests/integration/check_installed_dashboard.py)

## Испытание и доказательства

- Ubuntu 24.04.5 `x86_64`, Python 3.12.16 для стенда, Pillow 13.0.0, FastAPI 0.168.0, Uvicorn 0.56.0, websockets 17.4. Пакеты Ubuntu `python3-gi`, `gir1.2-atspi-2.0`, `at-spi2-core` уже были доступны. Итоговый прогон выполнен с UID 1000, без переопределения песочницы WebEngine, в частных Xvfb, D‑Bus и XDG. Сетевое пространство содержало только `lo`.
- Подлинный DEB r264 установлен через `dpkg --root` в частный каталог. `dpkg-query` подтвердил `0.5.0~dev.20261220T074602Z.r264.a1.7d65336cf0ae`, SHA исходников `7d65336cf0ae2246e12b44780a8cd1f17543a4ae`, SHA‑256 DEB `04c8c1e73ca56731d50e167ce8dd590d79dd8dc93beb0d0cf438168c0d2c790a`.
- Новый сквозной сценарий прошёл. Изменение тестового Backend проверено целевой регрессией `tests/integration/test_dashboard_network.py` и `tests/integration/test_live_dashboard.py`. Прошли 27 тестов. Инструмент AT-SPI получил данные, хотя Qt вывел диагностическое сообщение `GetApplicationBusAddress`.
- Доказательства включают `network.jsonl`, `dashboard-state.json`, `synthetic-updates.json`, четыре PNG 990 × 555, `desktop-process.log`, `related.xml` и журналы установки и изоляции.

Перенос проверки на Windows и Apple Silicon требует нативного чтения элементов UI и своих прогонов. [#208](https://github.com/Hazernit/operator-complex-python/pull/208) подтверждает учебную офлайн-фикстуру из установщиков всех трёх платформ. Прогон r264 подтверждает здесь отдельный сетевой сценарий установленного Ubuntu Desktop. Исторический командный контур, физические платформы и независимая приёмка остаются в [#10](https://github.com/Hazernit/operator-complex-python/issues/10) и [#194](https://github.com/Hazernit/operator-complex-python/issues/194).

## Повтор в нативном тесте Ubuntu

После проверки DEB подготовьте частную установку. Используйте отдельный Python 3.12 с `./backend` и `Pillow==13.0.0`, пакеты `python3-gi`, `gir1.2-atspi-2.0`, `at-spi2-core` и инструменты X11 `xvfb-run`, Openbox, `xdotool`, `xprop`, `xauth`. Стенд использует `xdotool` из `PATH` и PyGObject из системного пакета. В нативном CI этот тест запускается до удаления частного пакета через опцию `--dashboard-evidence`. Для офлайн-доказательства выполняйте команду в тестовом пространстве с единственным `lo`.

В корне исходников задайте `desktop` абсолютным путём к установленному `OperatorComplexNewInterface`, а `qa` новым каталогом вне установки. Виртуальное окружение должно быть активировано до запуска Xvfb.

```bash
python -m pip install ./backend Pillow==13.0.0
mkdir -p "$qa"/{home,config,data,cache,runtime}
chmod 700 "$qa/runtime"
export HOME="$qa/home" XDG_CONFIG_HOME="$qa/config" XDG_DATA_HOME="$qa/data"
export XDG_CACHE_HOME="$qa/cache" XDG_RUNTIME_DIR="$qa/runtime"
xvfb-run -a -s '-screen 0 1600x1000x24 -nolisten tcp' dbus-run-session -- bash -ec '
openbox &
manager=$!
trap "kill $manager" EXIT
export QT_QPA_PLATFORM=xcb QT_ACCESSIBILITY=1 QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1
gdbus call --session --dest org.a11y.Bus --object-path /org/a11y/bus \
  --method org.freedesktop.DBus.Properties.Set org.a11y.Status IsEnabled "<true>"
gdbus call --session --dest org.a11y.Bus --object-path /org/a11y/bus \
  --method org.freedesktop.DBus.Properties.Set org.a11y.Status ScreenReaderEnabled "<true>"
python tests/integration/check_installed_dashboard.py "$1" --evidence "$2/dashboard"
' bash "$desktop" "$qa"
```
