"""Draw the three stage B SVG figures from measured data, using Python 3 only.

Run: python3 build_charts.py /path/to/series/summary.csv /path/to/isaac
Both input paths are read-only. The second folder contains the OpenUSD result
and the oc-drop-1 JSON fixture. Files are written next to this script by default.
"""

import argparse
import csv
import hashlib
import json
import math
from html import escape
from pathlib import Path
from statistics import median

WIDTH, HEIGHT = 1080, 546
TEAL, AMBER = "#00665F", "#A45B05"
INK, MUTED = "#203639", "#435B60"
GRID, PAIR = "#D5E0DF", "#9CB2AF"
ALERT = "#506C6A"


def number(value, decimals=0):
    return f"{value:.{decimals}f}".replace(".", ",").replace("-", "−")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


class Chart:
    def __init__(self, title, description):
        self.items = [
            '<svg xmlns="http://www.w3.org/2000/svg" width="178mm" height="90mm" '
            f'viewBox="0 0 {WIDTH} {HEIGHT}" role="img">',
            f"<title>{escape(title)}</title><desc>{escape(description)}</desc>",
            '<rect width="100%" height="100%" fill="#FFFFFF"/>',
            '<g font-family="Lato, DejaVu Sans, sans-serif">',
        ]
        self.text(24, 39, title, 30, INK, 700)

    def text(self, x, y, label, size=19, color=INK, weight=400, anchor="start"):
        self.items.append(
            f'<text x="{x:.2f}" y="{y:.2f}" fill="{color}" font-size="{size}" '
            f'font-weight="{weight}" text-anchor="{anchor}">{escape(str(label))}</text>'
        )

    def line(self, x1, y1, x2, y2, color=GRID, width=1.3, dash=""):
        extra = f' stroke-dasharray="{dash}"' if dash else ""
        self.items.append(
            f'<path d="M{x1:.2f},{y1:.2f} L{x2:.2f},{y2:.2f}" fill="none" '
            f'stroke="{color}" stroke-width="{width}"{extra}/>'
        )

    def point(self, x, y, series):
        if series == 0:
            self.items.append(
                f'<circle cx="{x:.2f}" cy="{y:.2f}" r="6.8" fill="{TEAL}"/>'
            )
        else:
            self.items.append(
                f'<path d="M{x:.2f},{y-8.3:.2f} l8.3,8.3 -8.3,8.3 -8.3,-8.3 Z" '
                f'fill="{AMBER}"/>'
            )

    def legend(self, second, note, labels):
        for i, x in enumerate((32, second)):
            self.point(x, 76, i)
            self.text(x + 16, 83, labels[i], 21, [TEAL, AMBER][i], 700)
        self.text(1056, 82, note, 19, MUTED, 400, "end")
        self.line(24, 103, 1056, 103)

    def save(self, path, note):
        self.line(24, 490, 1056, 490)
        self.text(24, 525, note, 19, MUTED)
        path.write_text("\n".join(self.items + ["</g></svg>", ""]), encoding="utf-8")


def paired_panel(chart, pos, title, data, limits, ticks, decimals, digits=0, limit=None):
    """Draw one dumbbell per paired trial. Dots encode positions, not bar lengths."""
    left, right = [(82, 519), (606, 1043)][pos]
    top, bottom = 194, 443
    lo, hi = limits

    def x(v):
        if not lo <= v <= hi:
            raise ValueError(f"{title}: {v} outside chart bounds {limits}")
        return left + (v - lo) / (hi - lo) * (right - left)

    chart.text(left, 134, title, 23, INK, 700)
    chart.text(left, 168, "Медианы", 19, MUTED)
    for i, offset in enumerate((122, 245)):
        chart.point(left + offset, 161, i)
        chart.text(left + offset + 15, 169, number(median(data[i]), decimals),
                   23, [TEAL, AMBER][i], 700)
    for tick in ticks:
        threshold = tick == limit
        chart.line(x(tick), top, x(tick), bottom,
                   ALERT if threshold else GRID, 1.8 if threshold else 1.2,
                   "6 5" if threshold else "")
        chart.text(x(tick), 471, number(tick, digits), 18,
                   ALERT if threshold else MUTED, 700 if threshold else 400, "middle")
    for n, (a, b) in enumerate(zip(*data), 1):
        y = top + 12 + (n - 1) * 25
        chart.text(left - 20, y + 6, n, 17, MUTED, 400, "end")
        offset = 5 if abs(x(a) - x(b)) < 14 else 0
        chart.line(x(a), y - offset, x(b), y + offset, PAIR, 2.4)
        chart.point(x(a), y - offset, 0)
        chart.point(x(b), y + offset, 1)


def paired(csv_path, out):
    with csv_path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    groups = [
        sorted((r for r in rows if r["engine"] == engine), key=lambda r: int(r["pair"]))
        for engine in ("gazebo", "webots")
    ]
    if len(rows) != 20 or any(
        [int(r["pair"]) for r in group] != list(range(1, 11)) for group in groups
    ):
        raise ValueError("Expected complete runs for the ten pairs")
    if any(int(r["frames"]) != 110 or int(r["exit"]) != 0 for r in rows):
        raise ValueError("The study contained an incomplete run")

    def get(key):
        return [[float(r[key]) for r in group] for group in groups]

    startup, rss, fps, x11 = map(get, ("first_s", "peak_rss_mib", "fps", "x11_ms"))
    labels = ("Gazebo", "Webots")
    faster = sum(w < g for g, w in zip(*startup))
    lighter = sum(w < g for g, w in zip(*rss))
    if (faster, lighter) != (10, 10):
        raise ValueError("The first chart headline needs revision")
    chart = Chart(
        "Во всех 10 парах Webots стартовал быстрее при меньшем пике RSS",
        "Каждая строка — пара запусков. Время до первого принятого RGB-кадра "
        "и пиковая сумма RSS дерева процессов. Xvfb, llvmpipe на рабочей станции.",
    )
    chart.legend(192, "Рабочая станция  ·  Xvfb и llvmpipe  ·  640 × 360", labels)
    paired_panel(chart, 0, "До первого RGB-кадра, с", startup, (0.9, 3.3),
                 [1, 1.5, 2, 2.5, 3], 2, 1)
    paired_panel(chart, 1, "Пиковая сумма RSS, МиБ", rss, (360, 900),
                 [400, 500, 600, 700, 800, 900], 1)
    chart.save(out / "1.svg",
               "Webots снизил качество графики. В сумме RSS возможен повторный учёт общих страниц.")

    low, high = min(fps[1]), max(fps[1])
    chart = Chart(
        f"Частота кадров Webots — от {number(low, 2)} до {number(high, 2)} Гц",
        "Слева — темп приёма за 99 интервалов. Справа — медиана времени от "
        "получения RGB до чтения маркера X11 в каждом из десяти запусков. "
        "Для совпадающих точек использован только вертикальный сдвиг.",
    )
    chart.legend(192, "100 кадров после прогрева  ·  Xvfb и llvmpipe  ·  640 × 360", labels)
    paired_panel(chart, 0, "Приём RGB, кадров/с", fps, (19.3, 25.3),
                 [20, 21, 22, 23, 24, 25], 2, 0, 25)
    paired_panel(chart, 1, "До маркера X11, мс", x11, (1.1, 3.1),
                 [1.2, 1.6, 2, 2.4, 2.8], 2, 1)
    chart.save(out / "2.svg",
               "Датчик настроен на 25 Гц. Время до маркера X11 не включает вывод на физический экран.")


def draw_targets(chart, spec, left, top, factor):
    """Project centres of the same 13 targets plus the sphere. No rendering."""
    width, height = spec["width"], spec["height"]
    scale = 445 / width
    f = width / (2 * math.tan(spec["fov"] / 2))
    chart.items.append(
        f'<rect x="{left}" y="{top}" width="{width*scale}" height="{height*scale}" '
        'fill="#F4F8F7" stroke="#C1D2D1" stroke-width="1.8"/>'
    )
    chart.line(left + 222.5, top + 8, left + 222.5, top + scale * height - 8,
               PAIR, 1.4, "4 5")
    chart.line(left + 8, top + 125.16, left + 437, top + 125.16, PAIR, 1.4, "4 5")
    for name, pos, size, _ in spec["boxes"] + [spec["ball"]]:
        if name in {"floor", "back"}:
            continue
        x, y, z = [factor * (p - c) for p, c in zip(pos, spec["camera"])]
        px = left + scale * (width / 2 - f * y / x)
        py = top + scale * (height / 2 - f * z / x)
        if name.startswith("mark"):
            chart.items.append(
                f'<rect x="{px-5:.2f}" y="{py-5:.2f}" width="10" height="10" fill="{MUTED}"/>'
            )
        elif name == "ball":
            chart.point(px, py, 1)
        else:
            chart.point(px, py, 0)


def usd(root, out):
    source = root / "scene.json"
    spec = read(source)
    result = read(root / "result.json")
    if result["input_sha256"] != hashlib.sha256(source.read_bytes()).hexdigest():
        raise ValueError("Mismatch between OpenUSD report and scene")
    base = result["max_pixel_error"]
    control = result["control_meters_per_unit_0.01"]
    if result["rendered"] or result["projection_point_count"] != 118:
        raise ValueError("Unexpected projection test")
    if base != control["max_pixel_error"] or not 1e-6 <= base < 1e-5:
        raise ValueError("Check error labels")
    length = next(d[0] for name, _, d, _ in spec["boxes"] if name == "floor")
    delta = control["max_center_or_size_component_error_m"]
    if not math.isclose(length * 0.99, delta):
        raise ValueError("Unexpected size difference")
    chart = Chart(
        "Масштаб изменился в 100 раз, проекция сохранилась",
        "Математическая проекция 14 центров контрольных объектов, без рендера. "
        "Слева 1 м на единицу, справа 0,01 м. По всем 118 точкам "
        "максимальное расхождение с расчётом одинаково.",
    )
    chart.text(24, 80, "OpenUSD 26.11  ·  Центры 9 меток, 4 блоков и шара  ·  Расчёт без рендера", 21, MUTED)
    chart.line(24, 103, 1056, 103)
    for left, factor, label in [
        (55, 1, "Исходная сцена"),
        (580, 0.01, "Ошибка в единицах"),
    ]:
        chart.text(left, 134, label, 23, INK, 700)
        draw_targets(chart, spec, left, 150, factor)
        chart.text(left, 434, "Длина пола", 21, MUTED)
        value = number(length * factor, 0 if factor == 1 else 2) + " м"
        chart.text(left + 445, 434, value, 25, TEAL if factor == 1 else AMBER, 700, "end")
        chart.line(left, 462, left + 445, 462, GRID, 13)
        chart.line(left, 462, left + 445 * factor, 462, TEAL if factor == 1 else AMBER, 13)
    chart.save(out / "3.svg",
               f"Ошибка длины — {number(delta, 2)} м. В обоих случаях ошибка проекции 118 точек ≤ 0,000005 пикселя.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("series_csv", type=Path)
    parser.add_argument("isaac", type=Path)
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    paired(args.series_csv, args.out)
    usd(args.isaac, args.out)
