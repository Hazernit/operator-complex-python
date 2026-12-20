"""Standalone Qt preview of fixed synthetic frames for #177."""

import argparse
from dataclasses import dataclass
import json
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QListWidget, QVBoxLayout, QWidget


FRAME_SIZE = (256, 144)
STALE_AFTER_MS = 250
SOURCES = (("a", "A · Учебная запись"), ("b", "B · Тестовые кадры"))
STEPS = (
    "Источники отсутствуют",
    "Ожидание первого кадра",
    "Показаны кадры A и B",
    "A потерян. Возраст B — 250 мс",
    "B устарел — 251 мс",
    "B восстановлен первым",
    "У A новая попытка. Старый кадр отклонён",
    "Кадр A повреждён",
    "A восстановлен",
    "Повтор кадра A отклонён",
)


@dataclass(frozen=True)
class Frame:
    source: str
    attempt: int
    sequence: int
    pixels: QImage
    pixel_format: str = "RGB32"


@dataclass
class Slot:
    source: str
    attempt: int | None = None
    frame: Frame | None = None
    received_ms: int | None = None
    disconnected: bool = False
    invalid: bool = False

    def begin(self, attempt):
        self.attempt = attempt
        self.frame = None
        self.received_ms = None
        self.disconnected = False
        self.invalid = False

    def receive(self, frame, now_ms):
        if frame.source != self.source or frame.attempt != self.attempt or self.disconnected:
            return False
        if self.frame and frame.sequence <= self.frame.sequence:
            return False
        if (frame.sequence < 1 or frame.pixel_format != "RGB32" or frame.pixels.isNull()
                or frame.pixels.format() != QImage.Format.Format_RGB32
                or (frame.pixels.width(), frame.pixels.height()) != FRAME_SIZE):
            self.invalid = True
            return False
        self.frame = frame
        self.received_ms = now_ms
        self.invalid = False
        return True

    def observation(self, now_ms):
        age = None if self.received_ms is None else now_ms - self.received_ms
        if self.attempt is None:
            return "Нет источника", None, None
        if self.disconnected:
            return "Источник потерян", age, None
        if self.frame is None:
            label = "Кадр отклонён" if self.invalid else "Ожидание кадра"
            return label, None, None
        if age > STALE_AFTER_MS:
            return "Кадр устарел", age, None
        return "Кадр доступен", age, self.frame


def synthetic_frame(source, attempt, number):
    frame = QImage(*FRAME_SIZE, QImage.Format.Format_RGB32)
    frame.fill(QColor("#173956" if source == "a" else "#245444"))
    painter = QPainter(frame)
    painter.setPen(QColor("#ffffff"))
    painter.setFont(QFont("DejaVu Sans", 12, QFont.Weight.Bold))
    kind = "УЧЕБНАЯ ЗАПИСЬ" if source == "a" else "ТЕСТОВЫЙ КАДР"
    painter.drawText(16, 29, kind)
    painter.setFont(QFont("DejaVu Sans", 27, QFont.Weight.Bold))
    painter.drawText(16, 85, f"{source.upper()} · {number:02d}")
    painter.setFont(QFont("DejaVu Sans", 11))
    painter.drawText(16, 124, f"Синтетика · попытка {attempt}")
    painter.end()
    return Frame(source, attempt, number, frame)


def replay_step(position):
    a, b = Slot("a"), Slot("b")
    ticks = (0, 0, 0, 250, 251, 300, 320, 350, 370, 380)
    if position >= 1:
        a.begin(1)
        b.begin(1)
    if position >= 2:
        a.receive(synthetic_frame("a", 1, 1), 0)
        b.receive(synthetic_frame("b", 1, 1), 0)
    if position >= 3:
        a.disconnected = True
    if position >= 5:
        b.receive(synthetic_frame("b", 1, 2), 300)
    if position >= 6:
        a.begin(2)
        a.receive(synthetic_frame("a", 1, 7), 320)
    if position >= 7:
        a.receive(Frame("a", 2, 1, QImage()), 350)
    if position >= 8:
        a.receive(synthetic_frame("a", 2, 1), 370)
    if position >= 9:
        a.receive(synthetic_frame("a", 2, 1), 380)
    return (a, b), ticks[position]


class SourceCard(QFrame):
    def __init__(self, caption):
        super().__init__(objectName="sourceCard")
        self.setAccessibleName(caption)
        layout = QVBoxLayout(self)
        title = QLabel(caption, objectName="sourceTitle")
        layout.addWidget(title)
        self.status = QLabel()
        self.status.setAccessibleName(f"Состояние источника {caption}")
        layout.addWidget(self.status)
        self.frame_view = QLabel(alignment=Qt.AlignmentFlag.AlignCenter, objectName="frameView")
        self.frame_view.setMinimumSize(*FRAME_SIZE)
        layout.addWidget(self.frame_view)
        self.detail = QLabel()
        self.detail.setWordWrap(True)
        layout.addWidget(self.detail)

    def display(self, source, now_ms):
        state, age, frame = source.observation(now_ms)
        self.status.setText(state)
        self.frame_view.clear()
        if frame:
            self.frame_view.setPixmap(QPixmap.fromImage(frame.pixels))
            self.frame_view.setAccessibleName(f"Синтетика, попытка {frame.attempt}, кадр {frame.source.upper()} №{frame.sequence}")
        else:
            self.frame_view.setText("Изображение недоступно")
            self.frame_view.setAccessibleName("Изображение недоступно")
        age_text = "неизвестен" if age is None else f"{age} мс"
        self.detail.setText(f"Возраст с получения — {age_text}\nЗадержка источника — неизвестна")


class Preview(QWidget):
    def __init__(self):
        super().__init__(objectName="preview")
        self.setWindowTitle("Стенд просмотра учебных кадров")
        self.resize(930, 460)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Просмотр учебных кадров", objectName="title"))
        layout.addWidget(QLabel("Изолированный сценарий · фиксированные синтетические данные"))
        content = QHBoxLayout()
        self.timeline = QListWidget()
        self.timeline.setAccessibleName("Сценарии просмотра")
        self.timeline.addItems(STEPS)
        self.timeline.setMinimumWidth(295)
        content.addWidget(self.timeline, 1)
        cards = QHBoxLayout()
        self.cards = [SourceCard(caption) for _, caption in SOURCES]
        for card in self.cards:
            cards.addWidget(card, 1)
        content.addLayout(cards, 2)
        layout.addLayout(content, 1)
        self.setStyleSheet("""
            QWidget#preview { background: #e7eef4; color: #162938; }
            QLabel#title { font-size: 19px; font-weight: 700; }
            QLabel#sourceTitle { font-size: 14px; font-weight: 700; }
            QFrame#sourceCard, QListWidget { background: #f9fbfd; border: 1px solid #8799a6; }
            QLabel#frameView { background: #dce5ec; color: #213949; }
        """)
        self.timeline.currentRowChanged.connect(self.render)
        self.timeline.setCurrentRow(0)
        self.timeline.setFocus()

    def render(self, row):
        sources, now_ms = replay_step(row)
        for card, source in zip(self.cards, sources, strict=True):
            card.display(source, now_ms)


def check(app, preview, output):
    expected = (
        ("Нет источника", "Нет источника", None, None),
        ("Ожидание кадра", "Ожидание кадра", None, None),
        ("Кадр доступен", "Кадр доступен", "A №1", "B №1"),
        ("Источник потерян", "Кадр доступен", None, "B №1"),
        ("Источник потерян", "Кадр устарел", None, None),
        ("Источник потерян", "Кадр доступен", None, "B №2"),
        ("Ожидание кадра", "Кадр доступен", None, "B №2"),
        ("Кадр отклонён", "Кадр доступен", None, "B №2"),
        ("Кадр доступен", "Кадр доступен", "A №1", "B №2"),
        ("Кадр доступен", "Кадр доступен", "A №1", "B №2"),
    )
    result = []
    if output:
        output.mkdir(parents=True, exist_ok=True)
    for number, (a, b, af, bf) in enumerate(expected):
        if number:
            QTest.keyClick(preview.timeline, Qt.Key.Key_Down)
        app.processEvents()
        assert preview.timeline.currentRow() == number
        cards = preview.cards
        names = [card.frame_view.accessibleName() for card in cards]
        assert [card.status.text() for card in cards] == [a, b]
        for card, name, wanted in zip(cards, names, (af, bf), strict=True):
            assert card.frame_view.pixmap().isNull() == (wanted is None)
            if wanted:
                assert name.endswith(wanted)
            assert "Задержка источника — неизвестна" in card.detail.text()
            assert card.frame_view.width() >= FRAME_SIZE[0] and card.frame_view.height() >= FRAME_SIZE[1]
        if number in (3, 4):
            assert f"Возраст с получения — {250 if number == 3 else 251} мс" in cards[1].detail.text()
        if number >= 8:
            assert "попытка 2" in names[0]
        if number == 9:
            assert "Возраст с получения — 10 мс" in cards[0].detail.text()
        result.append({"step": number, "states": [a, b], "shown": names})
        if output and number in (0, 2, 3, 4, 8):
            assert preview.grab().save(str(output / f"{number:02d}.png"))

    slot = Slot("a")
    slot.begin(2)
    for bad in (Frame("a", 2, 1, QImage(1, 1, QImage.Format.Format_RGB32)),
                Frame("a", 2, 1, synthetic_frame("a", 2, 1).pixels, "unknown"),
                Frame("a", 2, 1, QImage(*FRAME_SIZE, QImage.Format.Format_ARGB32)),
                synthetic_frame("b", 2, 1)):
        assert not slot.receive(bad, 0) and slot.frame is None
    print(json.dumps({"device_scale": preview.devicePixelRatioF(), "states": result}, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="repeat the scenario with Qt keyboard events")
    parser.add_argument("--screenshots", type=Path, help="write evidence from --check to this folder")
    args = parser.parse_args()
    if args.screenshots and not args.check:
        parser.error("--screenshots requires --check")
    app = QApplication([])
    preview = Preview()
    preview.show()
    if args.check:
        app.processEvents()
        check(app, preview, args.screenshots)
        preview.close()
        return 0
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
