"""Edit a local, data-only model catalogue without loading the simulator in Qt."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import stat
from tempfile import NamedTemporaryFile

from PySide6.QtCore import QLocale, QSize, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractSpinBox, QCheckBox, QComboBox, QColorDialog, QDialog, QDoubleSpinBox, QFileDialog, QFrame, QGridLayout,
    QHBoxLayout, QLabel, QLineEdit, QPushButton, QSizePolicy, QVBoxLayout, QWidget,
)

from .design import COLORS, STYLE, icon

_LIMIT = 32 * 1024
_TYPES = {
    "uav": ("БПЛА", "Аэросъёмка", "#E85A23"),
    "ugv": ("НРТК", "Грузовой робот", "#E7A417"),
    "usv": ("БЭК", "Плавучая лаборатория", "#116897"),
}
_COLOR = re.compile(r"#[a-fA-F0-9]{6}")


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("В JSON повторяется одно из полей.")
        result[key] = value
    return result


def _number(value, low, high):
    return type(value) in (float, int) and low <= value <= high


def _check_part(part):
    if not isinstance(part, dict) or set(part) != {"shape", "size", "xyz", "color"}:
        raise ValueError("Для детали задайте форму, размер, положение и цвет.")
    shape = part["shape"]
    if shape not in ("box", "cylinder", "sphere"):
        raise ValueError("Допустимые формы деталей — box, cylinder и sphere.")
    count = {"box": 3, "cylinder": 2, "sphere": 1}[shape]
    for key, length, low, high in (("size", count, 0.01, 0.6), ("xyz", 3, -0.8, 0.8)):
        values = part[key]
        if (not isinstance(values, list) or len(values) != length
                or not all(_number(v, low, high) for v in values)):
            raise ValueError(f"Проверьте поле {key} детали. Нужно {length} значений от {low} до {high}.")
    if not isinstance(part["color"], str) or not _COLOR.fullmatch(part["color"]):
        raise ValueError("Цвет детали задаётся в формате #RRGGBB.")


def _validate(doc):
    # The independent controller rechecks this same v1 data before generating SDF.
    if (not isinstance(doc, dict) or set(doc) != {"schema_version", "models"}
            or type(doc["schema_version"]) is not int or doc["schema_version"] != 1):
        raise ValueError("Выберите каталог моделей в формате JSON версии 1.")
    models = doc["models"]
    if not isinstance(models, list) or not 1 <= len(models) <= 3:
        raise ValueError("Выберите от одной до трёх платформ.")
    seen = set()
    for model in models:
        if (not isinstance(model, dict) or not {"id", "name", "color"} <= set(model)
                or set(model) - {"id", "name", "color", "scale", "parts"}):
            raise ValueError("Проверьте поля модели. Обязательны id, name и color.")
        key = model["id"]
        if not isinstance(key, str) or key not in _TYPES or key in seen:
            raise ValueError("Допускается по одной модели каждого типа — uav, ugv и usv.")
        seen.add(key)
        label = _TYPES[key][0]
        name = model["name"]
        if (not isinstance(name, str) or not 1 <= len(name) <= 48 or name.strip() != name
                or any(not c.isalnum() and c not in " ._-()«»" for c in name)):
            raise ValueError(f"{label} · Укажите название до 48 знаков без пробелов по краям. "
                             "Допустимы буквы, цифры, пробелы и ._-()«».")
        if not isinstance(model["color"], str) or not _COLOR.fullmatch(model["color"]):
            raise ValueError(f"{label} · Укажите цвет в формате #RRGGBB.")
        if not _number(model.get("scale", 1), 0.75, 1.25):
            raise ValueError(f"{label} · Задайте масштаб от 0,75 до 1,25.")
        parts = model.get("parts", [])
        if not isinstance(parts, list) or len(parts) > 12:
            raise ValueError(f"{label} · Допустимо до 12 дополнительных деталей.")
        for part in parts:
            _check_part(part)
    return models


def _read(path):
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError("Выберите обычный файл JSON без символической ссылки.")
    flags = getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
    with open(path, "rb", opener=lambda p, f: os.open(p, f | flags)) as src:
        if not stat.S_ISREG(os.fstat(src.fileno()).st_mode):
            raise ValueError("Выберите обычный файл JSON.")
        raw = src.read(_LIMIT + 1)
    if len(raw) > _LIMIT:
        raise ValueError("Файл каталога превышает 32 КиБ.")
    try:
        doc = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("Проверьте формат JSON и кодировку UTF-8.") from exc
    return _validate(doc)


def _write_copy(output_dir, models):
    doc = {"schema_version": 1, "models": models}
    _validate(doc)
    data = (json.dumps(doc, ensure_ascii=False, allow_nan=False, indent=2) + "\n").encode()
    if len(data) > _LIMIT:
        raise ValueError("Размер сохранённого каталога превысит 32 КиБ.")
    output_dir.mkdir(parents=True, exist_ok=True)
    # Exclusive creation also protects an imported file already inside output_dir.
    stream = NamedTemporaryFile(dir=output_dir, prefix="fleet-", suffix=".json", delete=False)
    path = Path(stream.name)
    try:
        with stream:
            stream.write(data)
    except OSError:
        path.unlink(missing_ok=True)
        raise
    return path


class PartEditor(QDialog):
    """Edit a detached copy. Numeric dimensions are metres before applying model scale."""

    shapes = {"box": ("Брусок", ("Длина", "Ширина", "Высота")),
              "cylinder": ("Цилиндр", ("Радиус", "Высота")),
              "sphere": ("Сфера", ("Радиус",))}

    def __init__(self, parent, title, parts):
        super().__init__(parent)
        self.setWindowTitle(f"Детали · {title}")
        self.parts = list(parts)
        self.setMinimumWidth(580)
        body = QVBoxLayout(self)
        body.setContentsMargins(22, 18, 22, 18)
        body.setSpacing(12)
        top = QHBoxLayout()
        self.select = QComboBox()
        self.select.setAccessibleName("Выбранная деталь")
        self.add = QPushButton("Добавить")
        self.remove = QPushButton("Удалить")
        top.addWidget(self.select, 1)
        top.addWidget(self.add)
        top.addWidget(self.remove)
        body.addLayout(top)
        self.panel = QFrame(objectName="surface")
        grid = QGridLayout(self.panel)
        grid.setContentsMargins(15, 15, 15, 15)
        grid.setSpacing(10)
        self.shape = QComboBox()
        self.shape.setAccessibleName("Форма детали")
        for key, (label, _) in self.shapes.items():
            self.shape.addItem(label, key)
        grid.addWidget(self.shape, 0, 0, 1, 2)
        self.color = QPushButton("Цвет")
        self.color.setAccessibleName("Цвет детали")
        grid.addWidget(self.color, 0, 2)
        self.dimensions, self.captions, self.coords = [], [], []
        for i in range(3):
            title = QLabel()
            grid.addWidget(title, 1, i)
            self.captions.append(title)
            for row, fields in ((2, self.dimensions), (4, self.coords)):
                field = QDoubleSpinBox()
                field.setLocale(QLocale(QLocale.Language.Russian))
                field.setDecimals(4)
                field.setSingleStep(.01)
                field.setSuffix(" м")
                field.setRange(*((.01, .6) if row == 2 else (-.8, .8)))
                grid.addWidget(field, row, i)
                fields.append(field)
                field.valueChanged.connect(self._store)
            label = "Смещение " + "XYZ"[i]
            grid.addWidget(QLabel(label), 3, i)
            self.coords[-1].setAccessibleName(label)
        body.addWidget(self.panel)
        note = QLabel("До 12 декоративных деталей. Размеры задаются до масштабирования. "
                      "Центр отсчёта — корпус модели. Детали не меняют физику.", objectName="muted")
        note.setWordWrap(True)
        body.addWidget(note)
        actions = QHBoxLayout()
        cancel = QPushButton("Отмена")
        done = QPushButton("Применить", objectName="primary")
        actions.addStretch()
        actions.addWidget(cancel)
        actions.addWidget(done)
        body.addLayout(actions)
        for button in (self.add, self.remove, self.color, done, cancel):
            button.setAutoDefault(False)
        cancel.clicked.connect(self.reject)
        done.clicked.connect(self.accept)
        self.color.clicked.connect(self._color)
        self.add.clicked.connect(self._add)
        self.remove.clicked.connect(self._remove)
        self.select.currentIndexChanged.connect(self._show_part)
        self.shape.currentIndexChanged.connect(self._store)
        self._refresh(0)

    def _refresh(self, index):
        self.select.blockSignals(True)
        self.select.clear()
        for i, part in enumerate(self.parts):
            self.select.addItem(f'{i + 1} · {self.shapes[part["shape"]][0]}')
        self.select.setPlaceholderText("Дополнительных деталей нет")
        self.select.setCurrentIndex(min(index, len(self.parts) - 1))
        self.select.blockSignals(False)
        self.add.setEnabled(len(self.parts) < 12)
        self.remove.setEnabled(bool(self.parts))
        self.panel.setEnabled(bool(self.parts))
        self._show_part(self.select.currentIndex())

    def _add(self):
        if len(self.parts) < 12:
            self.parts.append(dict(shape="box", size=[.14, .12, .08], xyz=[0, 0, .2], color="#E85A23"))
            self._refresh(len(self.parts) - 1)

    def _remove(self):
        i = self.select.currentIndex()
        if i >= 0:
            self.parts.pop(i)
            self._refresh(i)

    def _show_part(self, index):
        self._busy = True
        part = self.parts[index] if index >= 0 else dict(shape="box", size=[], xyz=[0, 0, 0], color="#203346")
        self.color.setText(part["color"])
        self.shape.setCurrentIndex(self.shape.findData(part["shape"]))
        for field, value in zip(self.dimensions, part["size"] + [.1, .1, .1]):
            field.setValue(value)
        for field, value in zip(self.coords, part["xyz"]):
            field.setValue(value)
        self._labels()
        self._busy = False

    def _labels(self):
        names = self.shapes[self.shape.currentData()][1]
        for i, (caption, field) in enumerate(zip(self.captions, self.dimensions)):
            caption.setVisible(i < len(names))
            field.setVisible(i < len(names))
            if i < len(names):
                caption.setText(names[i])
                field.setAccessibleName(names[i])
        color = self.color.text()
        self.color.setStyleSheet(f"border-left: 18px solid {color};")
        return len(names)

    def _store(self):
        index = self.select.currentIndex()
        if self._busy or index < 0:
            return
        count = self._labels()
        self.parts[index] = dict(shape=self.shape.currentData(), color=self.color.text(),
                                 size=[x.value() for x in self.dimensions[:count]],
                                 xyz=[x.value() for x in self.coords])
        self.select.setItemText(index, f"{index + 1} · {self.shape.currentText()}")

    def _color(self):
        chosen = QColorDialog.getColor(QColor(self.color.text()), self, "Цвет детали")
        if chosen.isValid():
            self.color.setText(chosen.name().upper())
            self._store()


class _Row:
    def __init__(self, key, grid, index, changed):
        self.key = key
        self.title, _, self.default_color = _TYPES[key]
        self.enabled = QCheckBox(self.title, objectName=f"{key}Enabled")
        self.enabled.setIconSize(QSize(24, 24))
        self.name = QLineEdit(objectName=f"{key}Name")
        self.name.setMinimumWidth(186)
        self.name.setAccessibleName(f"Название модели {self.title}")
        self.name.setClearButtonEnabled(True)
        self.color = QLineEdit(objectName=f"{key}Color")
        self.color.setFixedWidth(96)
        self.color.setAccessibleName(f"Код цвета {self.title}")
        self.swatch = QPushButton(objectName=f"{key}Swatch")
        self.swatch.setFixedSize(32, 32)
        self.swatch.setAccessibleName(f"Выбрать цвет {self.title}")
        self.swatch.setToolTip("Выбрать цвет корпуса")
        self.swatch.setAutoDefault(False)
        self.swatch.clicked.connect(self._pick_color)
        colors = QHBoxLayout()
        colors.setSpacing(6)
        colors.addWidget(self.swatch)
        colors.addWidget(self.color)
        self.scale = QDoubleSpinBox(objectName=f"{key}Scale")
        self.scale.setLocale(QLocale(QLocale.Language.Russian))
        self.scale.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.scale.setRange(0.75, 1.25)
        self.scale.setSingleStep(0.05)
        self.scale.setSuffix(" ×")
        self.scale.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sizes = QHBoxLayout()
        sizes.setSpacing(4)
        self.smaller = QPushButton("−")
        self.larger = QPushButton("+")
        for button, label, step in ((self.smaller, "Уменьшить", self.scale.stepDown),
                                    (self.larger, "Увеличить", self.scale.stepUp)):
            button.setAccessibleName(f"{label} масштаб {self.title}")
            button.setStyleSheet("padding: 0px; font-size: 17px;")
            button.setAutoDefault(False)
            button.setAutoRepeat(True)
            button.setFixedSize(26, 32)
            button.clicked.connect(step)
        sizes.addWidget(self.smaller)
        sizes.addWidget(self.scale)
        sizes.addWidget(self.larger)
        self.scale.setAccessibleName(f"Масштаб {self.title}")
        self.scale.setToolTip("От 0,75 до 1,25. Масштаб применяется и к дополнительным деталям.")
        self.details = QPushButton()
        self.details.setAutoDefault(False)
        self.details.setAccessibleName(f"Изменить детали · {self.title}")
        self.details.setMinimumWidth(62)
        self.details.clicked.connect(self._edit_parts)
        self.changed = changed
        grid.addWidget(self.enabled, index, 0)
        grid.addWidget(self.name, index, 1)
        grid.addLayout(colors, index, 2)
        grid.addLayout(sizes, index, 3)
        grid.addWidget(self.details, index, 4)
        self.enabled.toggled.connect(changed)
        self.color.textChanged.connect(changed)
        self.name.textChanged.connect(changed)
        self.scale.valueChanged.connect(changed)

    def set_model(self, model):
        self.original = model or {}
        self.enabled.setChecked(model is not None)
        self.name.setText(self.original.get("name", _TYPES[self.key][1]))
        self.color.setText(self.original.get("color", self.default_color))
        self.scale.setValue(self.original.get("scale", 1))
        self.initial_scale = self.scale.value()
        parts = self.original.get("parts", [])
        self.details.setText(str(len(parts)) if parts else "+")
        self.details.setToolTip("Добавить или изменить детали корпуса")

    def _edit_parts(self):
        dialog = PartEditor(self.details.window(), self.title, self.original.get("parts", []))
        try:
            if dialog.exec() == QDialog.DialogCode.Accepted:
                self.original = dict(self.original, parts=dialog.parts)
                self.details.setText(str(len(dialog.parts)) if dialog.parts else "+")
                self.changed()
        finally:
            dialog.deleteLater()

    def model(self):
        data = dict(self.original, id=self.key, name=self.name.text(), color=self.color.text())
        if self.scale.value() != self.initial_scale:
            data["scale"] = self.scale.value()
        return data

    def refresh(self):
        active = self.enabled.isChecked()
        for widget in (self.name, self.swatch, self.color, self.scale, self.details):
            widget.setEnabled(active)
        self.smaller.setEnabled(active and self.scale.value() > self.scale.minimum())
        self.larger.setEnabled(active and self.scale.value() < self.scale.maximum())
        value = self.color.text()
        color = value if _COLOR.fullmatch(value) and active else COLORS["control"]
        self.enabled.setIcon(icon(self.title, color, 24))
        self.swatch.setStyleSheet(
            f"QPushButton {{ background: {color}; border: 1px solid {COLORS['control']}; }}"
            f"QPushButton:focus, QPushButton:hover {{ border: 2px solid {COLORS['text']}; }}"
        )

    def _pick_color(self):
        current = self.color.text()
        initial = current if _COLOR.fullmatch(current) else self.default_color
        choice = QColorDialog.getColor(QColor(initial), self.swatch, f"Цвет корпуса · {self.title}")
        if choice.isValid():
            self.color.setText(choice.name().upper())


class FleetEditor(QDialog):
    def __init__(self, parent, initial, output_dir):
        super().__init__(parent)
        self.setWindowTitle("Модели учебной сцены")
        self.setStyleSheet(STYLE + """
            QDoubleSpinBox { background: %(surface)s; border: 1px solid %(control)s; border-radius: 6px; padding: 7px; }
            QDoubleSpinBox:focus, QCheckBox:focus { border: 1px solid %(accent_strong)s; }
            QLineEdit:disabled, QDoubleSpinBox:disabled { color: %(muted)s; border-color: %(line)s; }
            QCheckBox { font-weight: 600; font-size: 13px; }
        """ % COLORS)
        self.resize(850, 390)
        self.output_dir = output_dir
        self.saved_path = None
        self._loading = True
        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 20, 24, 20)
        outer.setSpacing(12)
        top = QHBoxLayout()
        top.addWidget(QLabel("Модели учебной сцены", objectName="heading"), 1)
        self.open_button = QPushButton("Открыть копию…", objectName="openSavedCatalog")
        self.open_button.setAutoDefault(False)
        self.open_button.setToolTip("Выбрать ранее сохранённый каталог в папке моделей")
        self.open_button.clicked.connect(self._open_copy)
        top.addWidget(self.open_button)
        self.import_button = QPushButton("Импорт JSON…")
        self.import_button.setAutoDefault(False)
        self.import_button.clicked.connect(self._import)
        top.addWidget(self.import_button)
        outer.addLayout(top)
        outer.addWidget(QLabel("Выберите платформы для занятия. Исходный каталог останется без изменений.",
                               objectName="muted"))
        panel = QFrame(objectName="surface")
        grid = QGridLayout(panel)
        grid.setContentsMargins(16, 16, 16, 16)
        grid.setSpacing(12)
        for column, title in enumerate(("ПЛАТФОРМА", "НАЗВАНИЕ", "ЦВЕТ КОРПУСА", "МАСШТАБ", "ДЕТАЛИ")):
            grid.addWidget(QLabel(title, objectName="section"), 0, column)
        grid.setColumnStretch(1, 1)
        self.rows = {key: _Row(key, grid, i, self._changed) for i, key in enumerate(_TYPES, 1)}
        outer.addWidget(panel)
        self.message = QLabel(objectName="warning")
        self.message.setWordWrap(True)
        self.message.setTextFormat(Qt.TextFormat.PlainText)
        outer.addWidget(self.message)
        bottom = QHBoxLayout()
        self.source = QLabel(objectName="muted")
        self.source.setTextFormat(Qt.TextFormat.PlainText)
        self.source.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        bottom.addWidget(self.source, 1)
        self.passport = QPushButton("Паспорта…", objectName="modelPassports")
        self.passport.setAutoDefault(False)
        self.passport.clicked.connect(self._passports)
        bottom.addWidget(self.passport)
        cancel = QPushButton("Отмена")
        cancel.setAutoDefault(False)
        cancel.clicked.connect(self.reject)
        bottom.addWidget(cancel)
        self.save = QPushButton("Сохранить копию", objectName="primary")
        self.save.setDefault(True)
        self.save.clicked.connect(self._save)
        bottom.addWidget(self.save)
        outer.addLayout(bottom)
        self._load(initial, first=True)

    def _load(self, path, *, first=False):
        try:
            models = _read(path)
        except (ValueError, OSError) as exc:
            if first:
                models = [dict(id=k, name=v[1], color=v[2]) for k, v in _TYPES.items()]
                self._populate(models, "Типовой набор")
            reason = str(exc) if isinstance(exc, ValueError) else "Проверьте доступ к файлу."
            prefix = "Открыт типовой набор." if first else "Данные в форме сохранены."
            self.message.setText(f"Импорт не удался. {reason} {prefix}")
            return
        self._populate(models, path.name)
        self.source.setToolTip(str(path))

    def _populate(self, models, source):
        self._loading = True
        by_id = {model["id"]: model for model in models}
        self.order = list(by_id) + [key for key in _TYPES if key not in by_id]
        for key, row in self.rows.items():
            row.set_model(by_id.get(key))
        self.source.setText(source)
        self._loading = False
        self._changed()

    def _open_copy(self):
        try:
            if not self.output_dir.is_dir() or self.output_dir.is_symlink():
                self.message.setText("Папка копий недоступна. Сохраните каталог или импортируйте JSON.")
                return
            directory = self.output_dir.resolve(strict=True)
        except (OSError, RuntimeError):
            self.message.setText("Не удалось открыть папку сохранённых моделей.")
            return
        self._choose(directory)

    def _import(self):
        self._choose(None)

    def _choose(self, directory):
        title = "Открыть сохранённый каталог" if directory is not None else "Импорт моделей"
        selected, _ = QFileDialog.getOpenFileName(
            self, title, str(directory) if directory is not None else "", "Каталог JSON (*.json)",
            options=QFileDialog.Option.DontResolveSymlinks,
        )
        if not selected:
            return
        path = Path(selected)
        if not path.is_absolute() or path.suffix.lower() != ".json" or selected.startswith(("//", "\\\\")):
            self.message.setText("Выберите локальный файл с расширением .json.")
            return
        try:
            if directory is not None and path.parent.resolve(strict=True) != directory:
                self.message.setText("Выберите файл в папке сохранённых моделей. Для других папок используйте импорт.")
                return
        except (OSError, RuntimeError):
            self.message.setText("Не удалось проверить папку файла. Выберите другой каталог.")
            return
        self._load(path)

    def _models(self):
        return [self.rows[key].model() for key in self.order if self.rows[key].enabled.isChecked()]

    def _changed(self):
        if self._loading:
            return
        for row in self.rows.values():
            row.refresh()
        try:
            _validate({"schema_version": 1, "models": self._models()})
        except ValueError as exc:
            self.message.setText(str(exc))
            self.save.setEnabled(False)
            self.passport.setEnabled(False)
        else:
            self.message.clear()
            self.save.setEnabled(True)
            self.passport.setEnabled(True)

    def _passports(self):
        dialog = ModelPassportDialog(self, self._models())
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()

    def _save(self):
        try:
            self.saved_path = _write_copy(self.output_dir, self._models())
        except (ValueError, OSError) as exc:
            self.message.setText(str(exc) if isinstance(exc, ValueError)
                                 else "Не удалось записать копию. Проверьте доступ к папке и свободное место.")
            return
        self.accept()


def edit_catalog(parent: QWidget | None, initial: Path, output_dir: Path) -> Path | None:
    dialog = FleetEditor(parent, initial, output_dir)
    try:
        return dialog.saved_path if dialog.exec() == QDialog.DialogCode.Accepted else None
    finally:
        dialog.deleteLater()


class ModelPassportDialog(QDialog):
    """Compare local evidence without importing untrusted executable model content."""

    def __init__(self, parent, models):
        super().__init__(parent)
        self.setWindowTitle("Паспорта моделей")
        self.setMinimumWidth(680)
        self.resize(790, 530)
        body = QVBoxLayout(self)
        body.setContentsMargins(25, 22, 25, 22)
        body.setSpacing(12)
        body.addWidget(QLabel("Паспорта моделей", objectName="heading"))
        hint = QLabel("Гавань · версия 1. Датчики опрашиваются с частотой 20 Гц, одометрия — 10 Гц.")
        hint.setWordWrap(True)
        body.addWidget(hint)
        panel = QFrame(objectName="surface")
        grid = QGridLayout(panel)
        grid.setContentsMargins(16, 16, 16, 16)
        grid.setSpacing(10)
        for column, title in enumerate(("МОДЕЛЬ", "ДАТЧИК", "МАСШТАБ", "ДОП. ДЕТАЛИ")):
            grid.addWidget(QLabel(title, objectName="section"), 0, column)
        names = {"uav": "Высотомер", "ugv": "Инерциальный", "usv": "Магнитометр"}
        for row, model in enumerate(models, 1):
            values = (model["name"], names[model["id"]], f'{model.get("scale", 1):g} ×',
                      str(len(model.get("parts", []))))
            for column, value in enumerate(values):
                label = QLabel(value)
                label.setTextFormat(Qt.TextFormat.PlainText)
                if column == 0:
                    label.setMinimumWidth(135)
                    label.setWordWrap(True)
                    label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
                grid.addWidget(label, row, column)
        grid.setColumnStretch(0, 1)
        body.addWidget(panel)
        note = QLabel("Учебная кинематика. Масса каждого корпуса 1 кг, гравитация отключена. "
                      "Дополнительные детали меняют только внешний вид. Контакты и динамика не калиброваны.",
                      objectName="muted")
        note.setWordWrap(True)
        body.addWidget(note)
        body.addWidget(QLabel("Проверка внешней сборки", objectName="section"))
        hint = QLabel("Выберите отдельный паспорт JSON и преобразованный файл SDF. "
                      "Будут сверены масса, центр, количество форм, имена систем координат и соединений. "
                      "Проверка не запускает модель и не меняет каталог.")
        hint.setWordWrap(True)
        body.addWidget(hint)
        self.result_label = QLabel("Выберите два файла для сверки.")
        self.result_label.setWordWrap(True)
        self.result_label.setTextFormat(Qt.TextFormat.PlainText)
        self.result_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        body.addWidget(self.result_label, 1)
        actions = QHBoxLayout()
        self.verify_button = QPushButton("Сверить SDF с паспортом…", objectName="primary")
        self.verify_button.clicked.connect(self._verify)
        actions.addWidget(self.verify_button)
        actions.addStretch()
        close = QPushButton("Закрыть")
        close.clicked.connect(self.accept)
        actions.addWidget(close)
        body.addLayout(actions)

    def _verify(self):
        from operator_stub.model_passports import audit

        self.result_label.setToolTip("")
        self.result_label.setText("Проверка отменена. Новый результат не получен.")
        inputs = []
        for title, mask in (("Независимый паспорт", "Паспорт (*.json)"),
                            ("Результат преобразования", "Модель (*.sdf)")):
            path, _ = QFileDialog.getOpenFileName(self, title, "", mask,
                                                  options=QFileDialog.Option.DontResolveSymlinks)
            if not path:
                return
            inputs.append(Path(path))
        try:
            result = audit(inputs[1], inputs[0])
        except (ValueError, OSError, OverflowError) as exc:
            self.result_label.setText(f"Сверка не выполнена. {str(exc)[:180]}")
            return
        names = {"mass_kg": "масса", "center_m": "центр масс", "visuals": "видимые формы",
                 "collisions": "контактные формы", "frames": "системы координат",
                 "fixed_joints": "соединения", "model": "имя модели"}
        verdict = ("Параметры паспорта совпали." if result["matches"] else
                   "Расхождения — " + ", ".join(names[k] for k in result["mismatches"]) + ".")
        def summary(key):
            row = result[key]
            xyz = " / ".join(f"{n:.7g}" for n in row["center_m"])
            return f'{row["mass_kg"]:.7g} кг, центр ({xyz}) м, форм {row["visuals"]} и {row["collisions"]}'
        self.result_label.setText(f'{verdict}\nПаспорт · {summary("expected")}\nSDF · {summary("actual")}')
        self.result_label.setToolTip(f'SHA-256 (SDF) {result["sdf_sha256"]}\nSHA-256 (JSON) {result["passport_sha256"]}')
