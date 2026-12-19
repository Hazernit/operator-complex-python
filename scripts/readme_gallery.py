"""Refresh only the approved gallery region. Run from the repository root."""
import hashlib
from pathlib import Path

START = "<!-- readme-gallery:start -->"
END = "<!-- readme-gallery:end -->"
DEST = Path("docs/readme-gallery")
CAPTURES = ("overview-1440x900", "telemetry", "sensors", "web", "report", "history", "settings")
SOURCES = {name: Path("output/screenshots") / f"{name}.png" for name in CAPTURES}
SOURCES["launcher"] = Path("launcher/screenshots/launcher-waiting-linux.png")


def gallery():
    return """![Скриншот нового рабочего пространства 0.4](docs/readme-gallery/overview-1440x900.png)

[Карта и датчики](docs/readme-gallery/sensors.png) · [Телеметрия](docs/readme-gallery/telemetry.png) · [Подробное руководство](docs/PROTOTYPE_GUIDE.md) · [Задачи проекта](https://github.com/Hazernit/operator-complex-python/issues)

### Окна и дизайн интерфейса

| [Запуск приложения](launcher/README.md) | [Веб-панель учебных записей](frontend/web/README.md) |
| :---: | :---: |
| [![Проверки перед запуском Desktop](docs/readme-gallery/launcher.png)](docs/readme-gallery/launcher.png) | [![Сводка и график длительности записей](docs/readme-gallery/web.png)](docs/readme-gallery/web.png) |
| Перед открытием рабочего окна Launcher показывает ход проверок. | На вкладке «Обзор» можно сравнить длительность записей. Фильтры и отчёты открываются в отдельных разделах. |

<details>
<summary><b>Рабочее окно</b> · Датчики и телеметрия</summary>

При смене вкладки боковые панели остаются на месте. В центре можно посмотреть карту с данными записи или таблицу показателей.

| Датчики | Телеметрия |
| :---: | :---: |
| ![Карта и шкала воспроизведения](docs/readme-gallery/sensors.png) | ![Показатели и единицы измерения](docs/readme-gallery/telemetry.png) |

</details>

<details>
<summary><b>Веб-панель</b> · Отчёт по записи и настройки в узком окне</summary>

В браузере можно выбрать учебную запись и скачать её показатели в JSON. В узком окне параметры записи располагаются друг под другом.

![Отчёт по выбранной записи](docs/readme-gallery/report.png)

| История записей | Настройки панели |
| :---: | :---: |
| <img src="docs/readme-gallery/history.png" width="235" alt="Фильтры и история в узком окне"> | <img src="docs/readme-gallery/settings.png" width="235" alt="Число записей на странице и выбор графика"> |

</details>"""


def update():
    readme = Path("README.md")
    original = readme.read_bytes().decode("utf-8")
    if original.count(START) != 1 or original.count(END) != 1 or original.index(START) >= original.index(END):
        raise ValueError("Missing, duplicated or reversed gallery markers")
    before = original.split(START)[0]
    after = original.split(END)[1]
    images = {}
    digest = hashlib.sha256()
    for name, source in SOURCES.items():
        data = source.read_bytes()
        if not data.startswith(b"\x89PNG\r\n\x1a\n") or len(data) > 5_000_000:
            raise ValueError(f"Unexpected screenshot: {source}")
        images[name] = data
        digest.update(data)
    DEST.mkdir(parents=True, exist_ok=True)
    for name, data in images.items():
        (DEST / f"{name}.png").write_bytes(data)
    block = f"{START}\n<!-- sha256: {digest.hexdigest()} -->\n{gallery()}\n{END}"
    readme.write_bytes((before + block + after).encode())


if __name__ == "__main__":
    update()
