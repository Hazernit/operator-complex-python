"""Offline cross-check of one rigid SDF assembly against an independent passport.

No resolver, simulator, network, xacro processing or plugin loading is involved.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
import stat
import xml.etree.ElementTree as ET

ORIGIN = (0., 0., 0.)
MAX_SDF = 2 * 1024 * 1024


def _read(path: Path, limit: int) -> bytes:
    if path.is_symlink() or str(path).startswith(("//", "\\\\")):
        raise ValueError("Выберите локальный файл без ссылки.")
    flags = getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
    with open(
            path, "rb", opener=lambda name, mode: os.open(name, mode | flags)) as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError("Выберите обычный файл.")
        raw = stream.read(limit + 1)
    if not raw or len(raw) > limit:
        raise ValueError(f"Допустимый размер файла от 1 до {limit} байт.")
    return raw


def _unique(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("В паспорте есть дублирующиеся поля.")
        result[key] = value
    return result


def _number(value):
    return type(value) in (float, int) and abs(value) <= 1e9


def _passport(raw):
    try:
        data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique)
    except (UnicodeError, RecursionError, json.JSONDecodeError) as exc:
        raise ValueError("Паспорт должен быть в формате JSON UTF-8.") from exc
    fields = {"version", "model", "mass_kg", "center_m", "visuals", "collisions", "frames", "fixed_joints"}
    if (not isinstance(data, dict) or set(data) != fields
            or type(data["version"]) is not int or data["version"] != 1
            or not isinstance(data["model"], str) or not data["model"].strip()
            or not _number(data["mass_kg"]) or data["mass_kg"] <= 0
            or not isinstance(data["center_m"], list) or len(data["center_m"]) != 3
            or not all(_number(v) for v in data["center_m"])
            or any(type(data[k]) is not int or data[k] < 0 for k in ("visuals", "collisions"))
            or any(not isinstance(data[k], list) or not all(isinstance(v, str) and v for v in data[k])
                   or len(data[k]) != len(set(data[k])) for k in ("frames", "fixed_joints"))):
        raise ValueError("Проверьте версию, массу, центр и перечни объектов в паспорте.")
    return data


def _pose(element, fallback):
    poses = element.findall("pose")
    if not poses:
        return fallback, ORIGIN
    p = poses[0]
    if len(poses) != 1 or set(p.attrib) - {"relative_to"}:
        raise ValueError("Ожидается одна поза в радианах без дополнительных параметров.")
    try:
        values = tuple(map(float, (p.text or "").split()))
    except ValueError as exc:
        raise ValueError("В позе должны быть числа.") from exc
    if len(values) != 6 or not all(map(_number, values)) or any(values[3:]):
        raise ValueError("Для этой проверки нужны шесть координат и нулевые углы.")
    return p.get("relative_to") or fallback, values[:3]


def _plus(a, b):
    return tuple(x + y for x, y in zip(a, b))


def measure(raw: bytes) -> dict:
    """Fail closed for transforms or geometry outside the supported SDF subset."""
    try:
        text = raw.decode("utf-8-sig")
        if "<!" in text or "\x00" in text:
            raise ValueError("Декларации, комментарии и внешние сущности XML не поддерживаются.")
        root = ET.fromstring(text)
    except (UnicodeError, ET.ParseError) as exc:
        raise ValueError("Невозможно прочитать SDF в UTF-8.") from exc
    if (root.tag != "sdf" or len(root) != 1 or root[0].tag != "model"
            or any(node.tag in {"include", "plugin", "uri", "mesh", "world"} for node in root.iter())
            or len(list(root.iter("model"))) != 1):
        raise ValueError("Выберите одну развёрнутую SDF-модель без внешних ресурсов и плагинов.")
    model = root[0]
    links = model.findall("link")
    nodes = links + model.findall("joint") + model.findall("frame")
    if not links or len(nodes) > 256 or any(n.get("type") != "fixed" for n in model.findall("joint")):
        raise ValueError("Нужна жёсткая сборка с 1–256 элементами.")
    refs = {}
    for node in nodes:
        name = node.get("name")
        if not name or name in refs or name == "__model__":
            raise ValueError("Системы координат должны иметь уникальные имена.")
        fallback = "__model__"
        if node.tag == "frame":
            fallback = node.get("attached_to") or fallback
        elif node.tag == "joint":
            fallback = node.findtext("child")
            if not fallback or not node.findtext("parent"):
                raise ValueError("Укажите обе стороны соединения.")
        refs[name] = _pose(node, fallback)
    resolved = {"__model__": ORIGIN}
    pending = dict(refs)
    while pending:
        for name, (parent, delta) in tuple(pending.items()):
            if parent in resolved:
                resolved[name] = _plus(resolved[parent], delta)
                del pending[name]
                break
        else:
            raise ValueError("Невозможно однозначно определить системы координат.")
    link_names = {link.get("name") for link in links}
    for joint in model.findall("joint"):
        pair = {joint.findtext("parent"), joint.findtext("child")}
        if len(pair) != 2 or not pair <= link_names:
            raise ValueError("В соединении отсутствует звено.")
    weights, centers = [], []
    for link in links:
        inertial = link.find("inertial")
        if (len(link.findall("inertial")) != 1 or inertial.get("auto") not in (None, "false", "0")
                or len(inertial.findall("mass")) != 1):
            raise ValueError("Для каждого звена нужна явно заданная масса.")
        weight = float(inertial.findtext("mass"))
        if not _number(weight) or weight <= 0:
            raise ValueError("Масса звена должна быть положительным конечным числом.")
        frame, delta = _pose(inertial, link.get("name"))
        if frame not in resolved:
            raise ValueError("Неизвестная система координат центра масс.")
        weights.append(weight)
        centers.append(_plus(resolved[frame], delta))
    total = math.fsum(weights)
    return dict(model=model.get("name"), mass_kg=total,
                center_m=[math.fsum(w * c[i] for w, c in zip(weights, centers)) / total for i in range(3)],
                **{tag + "s": sum(len(link.findall(tag)) for link in links) for tag in ("visual", "collision")},
                frames=sorted(link_names | {n.get("name") for n in model.findall("frame")}),
                fixed_joints=sorted(n.get("name") for n in model.findall("joint")))


def audit(sdf: Path, passport: Path) -> dict:
    source, expected = _read(sdf, MAX_SDF), _read(passport, 32768)
    target = _passport(expected)
    actual = measure(source)
    mismatches = [k for k in ("model", "visuals", "collisions") if target[k] != actual[k]]
    mismatches += [k for k in ("frames", "fixed_joints") if set(target[k]) - set(actual[k])]
    if abs(target["mass_kg"] - actual["mass_kg"]) > 1e-6:
        mismatches.append("mass_kg")
    if math.dist(target["center_m"], actual["center_m"]) > 1e-6:
        mismatches.append("center_m")
    return dict(sdf_sha256=hashlib.sha256(source).hexdigest(),
                passport_sha256=hashlib.sha256(expected).hexdigest(),
                expected=target, actual=actual, mismatches=mismatches, matches=not mismatches)
