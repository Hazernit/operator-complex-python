"""Generate an editable SVG for the proposed Runtime v1 study paths.

Usage: python3 profiles.py [output.svg]
Every label stays an independent SVG text element. Only the standard library
is used. The diagram describes a proposal, not the contents of a release.
"""

from html import escape
from pathlib import Path
import sys
import xml.etree.ElementTree as ET


INK, NOTE, RULE = "#203639", "#435B60", "#ABC1BE"
TEAL, AMBER, WHITE = "#00665F", "#894B05", "#FFFFFF"
PALE, LIGHT, WARM = "#E6F3F0", "#F2F7F6", "#FFF4E4"
TITLE = "Один Desktop и два профиля Runtime v1"
DESC = (
    "Предложение к ADR-115. Launcher передаёт выбор занятия в Runtime Manager. "
    "Профиль desktop открывает запись или Mock. Профиль simulation предназначен "
    "для основного занятия Gazebo или экспериментального практикума Webots. "
    "Внешняя RTX-лаборатория предоставляет только разрешённые файлы. "
    "Общий просмотр и анализ выполняются в Desktop, который можно открыть напрямую."
)
elements = [
    '<svg xmlns="http://www.w3.org/2000/svg" width="178mm" height="90mm" '
    'viewBox="0 0 1080 546" role="img" aria-labelledby="name description">',
    f'<title id="name">{escape(TITLE)}</title>',
    f'<desc id="description">{escape(DESC)}</desc>',
    '<g font-family="Lato, DejaVu Sans, sans-serif">',
]


def start(name):
    elements.append(f'<g id="{name}">')


def end():
    elements.append("</g>")


def rect(x, y, w, h, fill=WHITE, stroke="none", radius=10, dashed=False):
    dash = ' stroke-dasharray="7 5"' if dashed else ""
    elements.append(
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" '
        f'fill="{fill}" stroke="{stroke}" stroke-width="1.8"{dash}/>'
    )


def text(x, y, value, size=21, color=INK, bold=False, anchor="middle"):
    elements.append(
        f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
        f'font-weight="{700 if bold else 400}" text-anchor="{anchor}">'
        f"{escape(value)}</text>"
    )


def arrow_down(x, top, bottom, color=TEAL):
    elements.append(
        f'<path d="M{x} {top} V{bottom-7}" stroke="{color}" stroke-width="2.7"/>'
        f'<path d="M{x-7} {bottom-10} h14 l-7 10 Z" fill="{color}"/>'
    )


def arrow_right(x1, x2, y):
    elements.append(
        f'<path d="M{x1} {y} H{x2-7}" stroke="{TEAL}" stroke-width="2.7"/>'
        f'<path d="M{x2-10} {y-7} v14 l10 -7 Z" fill="{TEAL}"/>'
    )


def card(cx, title, first, second, accent=TEAL):
    text(cx, 290, title, 26, accent, True)
    text(cx, 326, first, 20)
    text(cx, 354, second, 20)


def render(out):
    start("heading")
    rect(0, 0, 1080, 546, radius=0)
    text(24, 40, TITLE, 32, INK, True, "start")
    text(1056, 39, "Предложение к ADR-115", 20, NOTE, False, "end")
    end()

    start("local-entry")
    rect(24, 69, 766, 86, LIGHT, RULE)
    text(163, 104, "Launcher", 26, TEAL, True)
    text(163, 134, "Выбор занятия", 20)
    arrow_right(288, 354, 112)
    text(558, 104, "Runtime Manager", 26, TEAL, True)
    text(558, 134, "Проверка среды и запуск", 20)
    elements.append(
        f'<path d="M538 155 V170 H146 V179" fill="none" stroke="{TEAL}" '
        'stroke-width="2.7" stroke-linejoin="round"/>'
    )
    arrow_down(146, 177, 190)
    arrow_down(538, 170, 190)
    end()

    start("desktop-profile")
    rect(24, 192, 244, 191, WHITE, RULE)
    rect(25, 193, 242, 51, PALE, radius=9)
    text(146, 227, "desktop", 24, TEAL, True)
    card(146, "Анализ", "Запись или Mock", "Без симулятора")
    arrow_down(146, 384, 418)
    end()

    start("simulation-profile")
    rect(286, 192, 504, 191, WHITE, RULE)
    rect(287, 193, 502, 51, PALE, radius=9)
    text(538, 227, "simulation", 24, TEAL, True)
    elements.append(f'<path d="M538 263 V365" stroke="{RULE}" stroke-width="1.6"/>')
    card(412, "Gazebo", "Harmonic и Jazzy", "Основной путь")
    card(664, "Webots", "Практикум без ROS", "Эксперимент", AMBER)
    arrow_down(412, 384, 418)
    arrow_down(664, 384, 418)
    end()

    start("external-laboratory")
    rect(812, 69, 244, 314, WARM, AMBER, dashed=True)
    text(934, 104, "Внешний стенд", 23, AMBER, True)
    text(934, 134, "Эксперимент", 20, AMBER)
    elements.append(f'<path d="M831 157 H1037" stroke="{AMBER}" opacity=".45"/>')
    text(934, 209, "Лаборатория", 25, INK, True)
    text(934, 240, "RTX", 25, INK, True)
    text(934, 289, "Isaac Sim", 22, AMBER, True)
    text(934, 326, "Только разрешённые", 19)
    text(934, 354, "файлы", 20)
    arrow_down(934, 384, 418, AMBER)
    end()

    start("shared-view")
    rect(24, 420, 1032, 80, TEAL)
    text(540, 454, "Desktop  ·  Общий просмотр и анализ", 27, WHITE, True)
    text(540, 483, "Источник данных, время, пропуски и журнал занятия", 20, WHITE)
    text(540, 532, "Desktop доступен напрямую. При смене источника начинается новый сеанс.", 20, NOTE)
    end()

    result = "\n".join(elements + ["</g></svg>", ""])
    ET.fromstring(result)
    out.write_text(result, encoding="utf-8")


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("4.svg")
    render(target)
