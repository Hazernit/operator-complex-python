"""Printable A4 companion to the Markdown digest, with links back to GitHub."""
import os
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

NAVY, BLUE, MUTED, LINE = "#142D46", "#115ABC", "#485F76", "#D7E1EC"
W, H = A4
LEFT, RIGHT = 36, W - 36


def wrap(text, width):
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if pdfmetrics.stringWidth(trial, "Sans", 9) > width:
            if line:
                lines.append(line)
            line = ""
            for char in word:
                if pdfmetrics.stringWidth(line + char, "Sans", 9) > width:
                    lines.append(line)
                    line = ""
                line += char
        else:
            line = trial
    return lines + [line]


def write_pdf(path, week, stamp, parts):
    fonts = Path(os.getenv("REPORT_FONTS", "/usr/share/fonts/truetype/dejavu"))
    for face, suffix in (("Sans", ""), ("Bold", "-Bold")):
        pdfmetrics.registerFont(TTFont(face, str(fonts / f"DejaVuSans{suffix}.ttf")))
    pdf = Canvas(str(path), pagesize=A4, invariant=True)
    pdf.setTitle(f"{week.title} · {week.dates}")
    pdf.setAuthor("Единый операторский комплекс")

    def label(x, y, text, size=9, color=NAVY, face="Sans", right=False):
        pdf.setFillColor(color)
        pdf.setFont(face, size)
        (pdf.drawRightString if right else pdf.drawString)(x, y, text)

    def page():
        pdf.setStrokeColor(LINE)
        pdf.setLineWidth(0.6)
        label(LEFT, H - 40, "ПРОЕКТ 4    /    ЕДИНЫЙ ОПЕРАТОРСКИЙ КОМПЛЕКС", 9, BLUE, "Bold")
        label(RIGHT, H - 40, stamp, 8, MUTED, right=True)
        label(LEFT, H - 76, week.title, 22, face="Bold")
        label(RIGHT, H - 74, week.dates, 12, right=True)
        pdf.line(LEFT, H - 92, RIGHT, H - 92)
        pdf.line(LEFT, 50, RIGHT, 50)
        label(LEFT, 32, "Время указано по Москве. Нажмите на строку, чтобы открыть её на GitHub.", 8, MUTED)
        label(RIGHT, 32, str(pdf.getPageNumber()), 9, BLUE, "Bold", True)
        return H - 113

    def heading(y, title, count, note):
        label(LEFT, y, title, 13, face="Bold")
        label(RIGHT, y, str(count), 13, BLUE, "Bold", True)
        label(LEFT, y - 15, note, 8, MUTED)
        return y - 34

    notes = ["С понедельника, от новых изменений к ранним",
             "Последний запуск за неделю для каждой проверки основной ветки",
             "Предложения на момент формирования отчёта, включая черновики"]
    y = page()
    for (title, rows, empty), note in zip(parts, notes, strict=True):
        if not rows:
            if y < 115:
                pdf.showPage()
                y = page()
            y = heading(y, title, 0, note)
            label(LEFT, y, empty, color=MUTED)
            y -= 36
        for index, row in enumerate(rows):
            lines = wrap(row.title, RIGHT - LEFT - 164)
            height = 11 * len(lines) + 10
            if y - height - (34 if not index else 0) < 56:
                pdf.showPage()
                y = page()
                if index:
                    y = heading(y, title + " · продолжение", len(rows), note)
            if not index:
                y = heading(y, title, len(rows), note)
            label(LEFT, y, row.label, 8.5, BLUE, "Bold")
            for offset, line in enumerate(lines):
                label(LEFT + 62, y - 11 * offset, line)
            label(RIGHT, y, row.detail, 8.5, MUTED, right=True)
            pdf.linkURL(row.url, (LEFT, y - height + 12, RIGHT, y + 10), relative=0)
            y -= height
            pdf.line(LEFT, y + 12, RIGHT, y + 12)
        if rows:
            y -= 16
    pdf.save()
