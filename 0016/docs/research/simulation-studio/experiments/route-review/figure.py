"""Reproduce the two-panel figure from the public, synthetic TXT fixture."""
import csv
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

from review import DEMO_RECT, RECORDING, ROOT, TXT_RECT, analyse, inside

mpl.rcParams.update({"font.family": "DejaVu Sans", "svg.fonttype": "none",
                     "svg.hashsalt": "route-study-191", "font.size": 14})
data = analyse(RECORDING.read_bytes())
with RECORDING.open(encoding="utf-8") as f:
    rows = csv.DictReader(line for line in f if not line.startswith("#"))
    xy = [(float(r["x_m"]), float(r["y_m"])) for r in rows if r["type"] == "pose"]
fig, axes = plt.subplots(1, 2, figsize=(15, 6.65), facecolor="#faf9f5")
fig.subplots_adjust(left=.055, right=.985, bottom=.155, top=.8, wspace=.15)
ink, gold, red = "#232f38", "#926118", "#af392b"
for ax, rect, label, colour in zip(axes, [TXT_RECT, DEMO_RECT],
                                   ["Мир из записи", "Чужая преграда DEMO"], [gold, red]):
    x, y, x1, y1 = rect
    ax.set_facecolor("#faf9f5")
    ax.set(xlim=(18, 72), ylim=(12, 44), xlabel="X, м", ylabel="Y, м")
    ax.set_aspect("equal")
    ax.set_yticks([15, 20, 25, 30, 35, 40])
    ax.grid(color="#e0e1dc", linewidth=.9)
    ax.set_axisbelow(True)
    ax.tick_params(labelsize=12, colors="#46535d")
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["bottom", "left"]].set_color("#89949b")
    ax.add_patch(Rectangle((x, y), x1-x, y1-y, edgecolor=colour, facecolor=colour + "18",
                           hatch="///", linewidth=1.6))
    ax.plot(*zip(*xy), marker="o", markersize=4.5, color=ink, linewidth=1.6)
    hits = [p for p in xy if inside(p, rect)]
    if hits:
        ax.scatter(*zip(*hits), s=65, color=red, edgecolor="white", linewidth=.8, zorder=4)
        ax.annotate("7,50–12,75 с", xy=(37, 23), xytext=(47, 28), color=red,
                    arrowprops={"arrowstyle": "-", "color": red}, fontsize=14)
    ax.set_title(label, loc="left", fontsize=18, fontweight="bold", color=ink, pad=15)
    ax.set_title(f"{len(hits)} из {len(xy)}", loc="right", fontsize=18,
                 fontweight="bold", color=colour, pad=15)
fig.text(.055, .918, "Один трек на двух картах", fontsize=26, color=ink, weight="bold")
fig.text(.055, .045, "Точки обозначают положения модели через 0,75 с. Прямоугольник обозначает препятствие.",
         fontsize=14, color="#46535d")
out = ROOT / "docs" / "presentations" / "research" / "media" / "route-comparison.svg"
fig.savefig(out, metadata={"Date": None})
plt.close(fig)
out.write_text("\n".join(line.rstrip() for line in out.read_text().splitlines()) + "\n")
