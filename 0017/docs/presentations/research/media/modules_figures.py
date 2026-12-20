"""Generate two editable stage C figures with Python 3, without network access.

Run from any directory. Input is the set of checked-in coexistence CSV files.
Each text label and shape remains separately editable in the SVG.
"""

import csv
from html import escape
from pathlib import Path
from statistics import median
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[2] / "research/simulation-studio/experiments/coexistence/results"
INK, NOTE, GRID = "#203639", "#435B60", "#CDDCD9"
TEAL, AMBER, WHITE = "#00665F", "#A45B05", "#FFFFFF"
PALE, MIST, WARM = "#E6F3F0", "#F2F7F6", "#FFF4E4"


def number(value, digits):
    return f"{value:,.{digits}f}".replace(",", " ").replace(".", ",")


def rows(name):
    with (DATA / f"{name}.csv").open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


class Drawing:
    def __init__(self, title, description):
        self.items = [
            '<svg xmlns="http://www.w3.org/2000/svg" width="178mm" height="90mm" '
            'viewBox="0 0 1080 546" role="img" aria-labelledby="title desc">',
            f'<title id="title">{escape(title)}</title><desc id="desc">{escape(description)}</desc>',
            '<rect width="100%" height="100%" fill="white"/>',
            '<g font-family="Lato, DejaVu Sans, sans-serif">',
        ]
        self.text(24, 40, title, 30, INK, True)

    def text(self, x, y, label, size=20, color=INK, bold=False, anchor="start"):
        self.items.append(
            f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" fill="{color}" '
            f'font-weight="{700 if bold else 400}" text-anchor="{anchor}">'
            f"{escape(str(label))}</text>"
        )

    def line(self, x1, y1, x2, y2, color=GRID, width=1.5):
        self.items.append(
            f'<path d="M{x1:.2f} {y1:.2f} L{x2:.2f} {y2:.2f}" '
            f'stroke="{color}" stroke-width="{width}" fill="none"/>'
        )

    def rect(self, x, y, width, height, fill, border="none", radius=0):
        self.items.append(
            f'<rect x="{x:.2f}" y="{y:.2f}" width="{width:.2f}" height="{height:.2f}" '
            f'rx="{radius}" fill="{fill}" stroke="{border}" stroke-width="1.5"/>'
        )

    def right(self, x1, x2, y):
        self.line(x1, y, x2 - 7, y, TEAL, 2.5)
        self.items.append(f'<path d="M{x2-10} {y-6} v12 l10 -6 Z" fill="{TEAL}"/>')

    def group(self, name):
        self.items.append(f'<g id="{name}">')

    def close(self):
        self.items.append("</g>")

    def save(self, filename, note):
        self.line(24, 490, 1056, 490)
        self.text(24, 524, note, 19, NOTE)
        result = "\n".join(self.items + ["</g></svg>", ""])
        ET.fromstring(result)
        (HERE / filename).write_text(result, encoding="utf-8")


def cost():
    resources = {r["window"]: float(r["peak_rss_mib"]) for r in rows("resources")}
    runs = [r for r in rows("runs") if r["name"].startswith("s")]
    pairs = rows("overlap")
    switches = rows("switches")
    groups = [
        ("Gazebo", "name", [r for r in runs if r["engine"] == "gazebo"]),
        ("Webots", "name", [r for r in runs if r["engine"] == "webots"]),
        ("Оба вместе", "pair", pairs),
    ]
    if [len(g[2]) for g in groups] != [6, 5, 6] or len(switches) != 10:
        raise ValueError("Check stage C sample sizes before publishing.")
    if any(int(r["exit"]) or int(r["frames"]) != 110 for r in runs):
        raise ValueError("Unexpected incomplete trial.")
    chart = Drawing(
        "Память при запуске и время перехода между движками",
        "Медианы пиков суммы RSS дерева процессов за весь запуск и за рабочее окно. "
        "Справа показаны пять переходов в каждом направлении от последнего принятого "
        "кадра предыдущего запуска до первого принятого кадра следующего.",
    )
    chart.text(24, 77, "Ubuntu 24.04  ·  Виртуальный экран Xvfb  ·  Камера 640 × 360", 20, NOTE)
    chart.line(24, 95, 1056, 95)
    chart.line(562, 116, 562, 467)
    chart.group("peak-rss")
    chart.text(24, 132, "Медианы пиков RSS, МиБ", 24, INK, True)
    for x, label, color in [(24, "За весь запуск", TEAL), (252, "Рабочее окно", AMBER)]:
        chart.rect(x, 153, 20, 13, color)
        chart.text(x + 30, 167, label, 20, color, True)
    for i, (name, key, group) in enumerate(groups):
        y = 206 + 97 * i
        full = median(float(r["full_peak_mib"]) for r in group)
        work = median(resources[r[key]] for r in group)
        if not 0 < work <= full <= 1470:
            raise ValueError("The RSS range has changed.")
        chart.text(24, y, f"{name}  ·  n = {len(group)}", 20, INK, True)
        for j, (value, color) in enumerate([(full, TEAL), (work, AMBER)]):
            width = value * 0.31
            top = y + 10 + j * 25
            chart.rect(24, top, width, 15, color)
            chart.text(35 + width, top + 15, number(value, 1), 20, color, True)
    chart.close()
    chart.group("transition-delay")
    chart.text(591, 132, "От кадра до кадра, с", 24, INK, True)
    chart.text(591, 166, "Каждая точка — один переход", 20, NOTE)

    def scale(t):
        if not 3.0 <= t <= 3.4:
            raise ValueError("Transition outside the current axis.")
        return 610 + 1050 * (t - 3.0)

    for i in range(5):
        t = 3 + i / 10
        x = scale(t)
        for top in (223, 345):
            chart.line(x, top, x, top + 77)
        chart.text(x, 457, number(t, 1), 19, NOTE, False, "middle")
    for i, (direction, label) in enumerate([("g-w", "Gazebo → Webots"), ("w-g", "Webots → Gazebo")]):
        timings = [float(r["last_to_first_s"]) for r in switches if r["direction"] == direction]
        if len(timings) != 5:
            raise ValueError("Expected five switches in each direction.")
        y = 207 + i * 122
        chart.text(591, y, label, 21, INK, True)
        chart.text(1055, y, f"Медиана {number(median(timings), 3)} с", 21, TEAL, True, "end")
        for j, t in enumerate(timings):
            cy = y + 23 + 16 * j
            chart.line(610, cy, 1030, cy, "#E4ECEA", 1)
            chart.items.append(
                f'<circle cx="{scale(t):.2f}" cy="{cy}" r="6" fill="{TEAL}">'
                f'<title>{escape(label)}, {j+1} · {number(t,5)} с</title></circle>'
            )
    chart.close()
    chart.save(
        "modules-cost.svg",
        "Сумма RSS может повторно учитывать общие страницы. Переходы измерены без Launcher.",
    )


def architecture():
    chart = Drawing(
        "Установка компонентов и выбор занятия",
        "Предложение. Пресеты и настройка компонентов используют общий установщик. "
        "Desktop предлагает урок. Launcher и Runtime Manager запускают один выбранный "
        "путь. Отдельные записи и внешние результаты сравниваются без общих часов.",
    )
    chart.text(1056, 39, "Предложение к ADR-115", 19, NOTE, False, "end")

    def box(x, y, w, h, first, second, fill=MIST, color=TEAL, head=22):
        chart.rect(x, y, w, h, fill, GRID, 9)
        chart.text(x + w / 2, y + h / 2 - 4, first, head, color, True, "middle")
        chart.text(x + w / 2, y + h / 2 + 23, second, 19, INK, False, "middle")

    chart.group("component-management")
    chart.text(24, 83, "1. Установка и обновление", 23, INK, True)
    box(24, 98, 325, 80, "Пресет или флажки", "Настройки → Компоненты")
    chart.right(354, 381, 138)
    box(386, 98, 290, 80, "Общий Installer", "Каталог и зависимости", PALE)
    chart.right(681, 708, 138)
    box(713, 98, 343, 80, "Проверка и откат", "Только выбранные пакеты")
    chart.close()

    chart.group("session")
    chart.text(24, 216, "2. Запуск занятия", 23, INK, True)
    chart.text(1056, 216, "Runtime v1  ·  Два профиля", 19, NOTE, False, "end")
    box(24, 236, 206, 126, "Desktop", "Выбор урока")
    chart.right(235, 260, 299)
    box(264, 236, 250, 126, "Launcher", "Runtime Manager", PALE)
    chart.line(519, 299, 530, 299, TEAL, 2.5)
    chart.line(530, 258, 530, 327, TEAL, 2.5)
    chart.right(530, 551, 258)
    chart.right(530, 551, 327)
    chart.rect(555, 232, 501, 52, MIST, GRID, 9)
    chart.text(574, 265, "desktop", 21, TEAL, True)
    chart.text(703, 265, "Записи, Replay и анализ", 20)
    chart.rect(555, 294, 501, 75, PALE, GRID, 9)
    chart.text(574, 324, "simulation", 21, TEAL, True)
    chart.text(703, 324, "Один владелец урока обязателен", 19)
    chart.text(703, 351, "Gazebo + Jazzy или Webots", 20, INK, True)
    chart.close()

    chart.group("independent-results")
    chart.text(24, 405, "3. Сравнение независимых результатов", 23, INK, True)
    chart.rect(24, 420, 1032, 55, WARM, "none", 9)
    chart.text(42, 454, "Записи  ·  Расчёт MuJoCo  ·  Файлы внешней лаборатории RTX", 20, INK)
    chart.right(726, 772, 447)
    chart.text(915, 455, "Comparison Lab", 22, AMBER, True, "middle")
    chart.close()
    chart.save(
        "modules-architecture.svg",
        "MuJoCo и RTX необязательны. У каждого опыта собственные часы, журнал и источник.",
    )


if __name__ == "__main__":
    cost()
    architecture()
