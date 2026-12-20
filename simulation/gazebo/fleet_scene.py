"""Generate a local SDF world from a bounded, data-only model catalogue."""

import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import xml.etree.ElementTree as ET


CATALOG = Path(__file__).with_name("fleet_models.json")
WORLD = "operator_harbor"
SENSORS = {"uav": "altimeter", "ugv": "imu", "usv": "magnetometer"}
MAX_BYTES = 32768
WHITE = "#F2F1E7"
DARK = "#203346"


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Повтор поля в описании моделей")
        result[key] = value
    return result


def _number(value, low, high):
    if type(value) not in (int, float) or not low <= value <= high:
        raise ValueError(f"Допустимы только числа от {low} до {high}")


def _vector(value, count, low, high):
    if not isinstance(value, list) or len(value) != count:
        raise ValueError(f"Ожидается массив из {count} чисел")
    for item in value:
        _number(item, low, high)


def _color(value):
    if not isinstance(value, str) or not re.fullmatch(r"#[a-fA-F0-9]{6}", value):
        raise ValueError("Задайте цвет в формате #RRGGBB")


def validate_catalog(doc):
    if (not isinstance(doc, dict) or set(doc) != {"schema_version", "models"}
            or type(doc["schema_version"]) is not int or doc["schema_version"] != 1):
        raise ValueError("Нужны schema_version 1 и список models")
    models = doc["models"]
    if not isinstance(models, list) or not 1 <= len(models) <= 3:
        raise ValueError("Нужно от одной до трёх моделей")
    ids = set()
    for model in models:
        if (not isinstance(model, dict) or not {"id", "name", "color"} <= set(model)
                or set(model) - {"id", "name", "color", "scale", "parts"}):
            raise ValueError("Для модели допустимы id, name, color, scale и parts")
        key = model["id"]
        if not isinstance(key, str) or key not in SENSORS or key in ids:
            raise ValueError("Уникальные типы моделей — uav, ugv и usv")
        ids.add(key)
        name = model["name"]
        if (not isinstance(name, str) or not 1 <= len(name) <= 48 or name.strip() != name
                or not all(c.isalnum() or c in " ._-()«»" for c in name)):
            raise ValueError("Название до 48 знаков. Используйте буквы, цифры и пробелы")
        _color(model["color"])
        _number(model.get("scale", 1), 0.75, 1.25)
        parts = model.get("parts", [])
        if not isinstance(parts, list) or len(parts) > 12:
            raise ValueError("Допустимо до 12 дополнительных деталей")
        for part in parts:
            if not isinstance(part, dict) or set(part) != {"shape", "size", "xyz", "color"}:
                raise ValueError("Для детали задайте shape, size, xyz и color")
            shape = part["shape"]
            if shape not in ("box", "cylinder", "sphere"):
                raise ValueError("Допустимы box, cylinder и sphere")
            _vector(part["size"], {"box": 3, "cylinder": 2, "sphere": 1}[shape], 0.01, 0.6)
            _vector(part["xyz"], 3, -0.8, 0.8)
            _color(part["color"])
    return models


def read_catalog(path=CATALOG, selected=None):
    # Read a regular file exactly once. Named pipes must never block the UI.
    if Path(path).is_symlink():
        raise ValueError("Выберите исходный файл вместо символической ссылки")
    flags = getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
    with open(path, "rb", opener=lambda p, f: os.open(p, f | flags)) as src:
        if not stat.S_ISREG(os.fstat(src.fileno()).st_mode):
            raise ValueError("Выберите обычный файл JSON")
        raw = src.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Размер описания моделей должен быть не больше 32 КиБ")
    try:
        doc = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique_pairs)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("Нужен корректный JSON в UTF-8") from exc
    models = validate_catalog(doc)
    if selected is None:
        return models
    keys = selected.split(",")
    if len(set(keys)) != len(keys) or not set(keys) <= {m["id"] for m in models}:
        raise ValueError("Укажите типы из выбранного файла без повторов")
    return [m for m in models if m["id"] in keys]


def _child(node, tag, content=None, **attrs):
    child = ET.SubElement(node, tag, attrs)
    if content is not None:
        child.text = str(content)
    return child


def _values(numbers):
    return " ".join(f"{n:.8g}" for n in numbers)


def _rgba(color):
    return _values([int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)] + [1])


def _plugin(node, library, system):
    return _child(node, "plugin", filename=f"gz-sim-{library}-system", name=f"gz::sim::systems::{system}")


class Geometry:
    def __init__(self, link, scale=1):
        self.link = link
        self.scale = scale
        self.index = 0

    def add(self, shape, xyz, size, color, rotation=(0, 0, 0)):
        v = _child(self.link, "visual", name=f"part_{self.index}")
        self.index += 1
        _child(v, "pose", _values([c * self.scale for c in xyz] + list(rotation)))
        geom = _child(_child(v, "geometry"), shape)
        dims = [c * self.scale for c in size]
        if shape == "box":
            _child(geom, "size", _values(dims))
        else:
            _child(geom, "radius", dims[0])
            if shape == "cylinder":
                _child(geom, "length", dims[1])
        material = _child(v, "material")
        _child(material, "ambient", _rgba(color))
        _child(material, "diffuse", _rgba(color))
        _child(material, "specular", "0.12 0.12 0.12 1")

    def box(self, xyz, size, color, yaw=0):
        self.add("box", xyz, size, color, (0, 0, yaw))

    def drum(self, xyz, radius, length, color, roll=0):
        self.add("cylinder", xyz, (radius, length), color, (roll, 0, 0))


def _airframe(g, accent):
    g.box((0, 0, 0), (0.63, 0.43, 0.24), accent)
    g.box((0.05, 0, 0.14), (0.43, 0.36, 0.065), WHITE)
    g.box((0.26, 0, -0.15), (0.19, 0.23, 0.12), DARK)
    for sign in (-1, 1):
        g.box((0, 0, 0), (1.45, 0.09, 0.075), DARK, sign * math.pi / 4)
        g.box((0, sign * 0.205, -0.155), (0.05, 0.05, 0.22), DARK)
        g.box((0, sign * 0.205, -0.27), (0.62, 0.045, 0.04), WHITE)
        for x in (-0.5, 0.5):
            y = sign * 0.5
            g.drum((x, y, 0.055), 0.085, 0.16, accent)
            g.drum((x, y, 0.14), 0.34, 0.018, DARK)
            g.drum((x, y, 0.158), 0.073, 0.022, WHITE)


def _rover(g, accent):
    g.box((0, 0, 0), (1.17, 0.68, 0.32), accent)
    g.box((0, 0, -0.14), (1.25, 0.7, 0.1), DARK)
    g.box((0.29, 0, 0.26), (0.46, 0.63, 0.23), DARK)
    g.box((0.29, 0, 0.4), (0.5, 0.69, 0.06), WHITE)
    g.box((-0.25, 0, 0.21), (0.55, 0.58, 0.15), WHITE)
    g.drum((0.29, 0, 0.485), 0.11, 0.105, accent)
    for side in (-1, 1):
        g.box((0.594, side * 0.21, 0.056), (0.03, 0.115, 0.084), WHITE)
        for x in (-0.41, 0, 0.41):
            g.drum((x, side * 0.39, -0.12), 0.186, 0.145, DARK, math.pi / 2)
            g.drum((x, side * 0.47, -0.12), 0.097, 0.021, WHITE, math.pi / 2)


def _vessel(g, accent):
    for side in (-1, 1):
        g.box((0, side * 0.316, 0), (1.51, 0.23, 0.27), accent)
        g.add("sphere", (0.74, side * 0.316, 0), (0.119,), accent)
        g.box((0, side * 0.322, 0.135), (1.46, 0.2, 0.06), WHITE)
        g.box((0.19, side * 0.44, 0.165), (0.44, 0.045, 0.07), "#F08135")
    g.box((0, 0, 0.17), (1.18, 0.8, 0.135), WHITE)
    g.box((0.04, 0, 0.308), (0.59, 0.5, 0.205), accent)
    g.box((0.04, 0, 0.439), (0.53, 0.46, 0.10), DARK)
    g.box((0.04, 0, 0.513), (0.69, 0.57, 0.062), WHITE)
    g.drum((-0.08, 0, 0.702), 0.024, 0.34, DARK)
    g.drum((-0.08, 0, 0.889), 0.057, 0.056, "#F08135")


def _platform(world, model):
    key, scale = model["id"], model.get("scale", 1)
    # Native constant body velocities make bounded circles without a control topic publisher.
    x, y, z, pitch, speed, yaw_rate = {
        "uav": (-0.68, -0.19, 2.45, 0.16, 0.77, 0.47),
        "ugv": (-2.85, -1.65, 0.306 * scale, 0, 0.55, 1 / 3),
        "usv": (2.76, -1.35, 0.06, 0, 0.42, 0.28),
    }[key]
    entity = _child(world, "model", name=key)
    _child(entity, "pose", _values([x, y, z, 0, pitch, 0]))
    link = _child(entity, "link", name="body")
    _child(link, "gravity", "false")
    _child(_child(link, "inertial"), "mass", 1.0)
    graphics = Geometry(link, scale)
    {"uav": _airframe, "ugv": _rover, "usv": _vessel}[key](graphics, model["color"])
    for part in model.get("parts", []):
        graphics.add(**part)
    sensor = SENSORS[key]
    source = _child(link, "sensor", name=sensor, type=sensor)
    _child(source, "topic", f"/operator/{key}/{sensor}")
    _child(source, "always_on", "true")
    _child(source, "update_rate", 20)
    drive = _plugin(entity, "velocity-control", "VelocityControl")
    _child(drive, "initial_linear", _values([speed, 0, 0]))
    _child(drive, "initial_angular", _values([0, 0, yaw_rate]))
    odom = _plugin(entity, "odometry-publisher", "OdometryPublisher")
    _child(odom, "dimensions", 3)
    _child(odom, "odom_publish_frequency", 10)


def _shore(world):
    terrain = _child(world, "model", name="harbor")
    _child(terrain, "static", "true")
    g = Geometry(_child(terrain, "link", name="landscape"))
    g.box((-3.75, 0, -0.24), (7.5, 11, 0.48), "#7DAB78")
    g.box((3.75, 0, -0.27), (7.5, 11, 0.46), "#439FB3")
    g.box((-0.12, 0, 0.015), (0.24, 11, 0.09), "#E5D2A9")
    g.drum((-2.85, 0, 0.003), 2.34, 0.012, "#687784")
    g.drum((-2.85, 0, 0.011), 1.02, 0.012, "#91B981")
    for i in range(24):
        angle = math.tau * i / 24
        g.box((-2.85 + 1.65 * math.cos(angle), 1.65 * math.sin(angle), 0.016),
              (0.04, 0.23, 0.008), WHITE, angle)
    # Survey marker in the centre of the road and a small field station beside it.
    g.drum((-2.85, 0, 0.026), 0.78, 0.017, WHITE)
    g.drum((-2.85, 0, 0.041), 0.72, 0.017, "#487983")
    for x in (-3.055, -2.645):
        g.box((x, 0, 0.061), (0.105, 0.74, 0.015), WHITE)
    g.box((-2.85, 0, 0.061), (0.39, 0.105, 0.015), WHITE)
    g.box((-3.75, -3.48, 0.43), (1.85, 1.04, 0.86), "#E5D2A9")
    g.box((-3.75, -3.48, 0.89), (2.01, 1.13, 0.095), "#35566D")
    for x in (-4.2, -3.75, -3.3):
        g.box((x, -4.01, 0.47), (0.35, 0.04, 0.38), "#507983")
        g.box((x, -3.48, 0.951), (0.4, 0.68, 0.027), DARK)
    for i in range(10):
        g.box((0.13 + i * 0.235, -3.55, 0.077), (0.223, 1.0, 0.12), "#BD8956")
    for x in (0.24, 2.24):
        for y in (-3.99, -3.11):
            g.drum((x, y, 0.111), 0.082, 0.48, DARK)
    for x, y in ((1.2, -2.0), (4.63, -1.93), (4.72, 2.34), (1.25, 2.39)):
        g.drum((x, y, 0.08), 0.109, 0.23, "#F36934")
        g.drum((x, y, 0.181), 0.105, 0.079, WHITE)
    for x, y in ((-5.8, 2.62), (-6.35, 1.72), (-5.85, -2.1), (-4.2, 3.47), (-1.52, 4.08)):
        g.drum((x, y, 0.48), 0.105, 0.96, "#76573A")
        g.add("sphere", (x, y, 1.11), (0.49,), "#347654")
    for i in range(14):
        g.box((0.82 + i % 4 * 1.56, -4.64 + i * 0.71, -0.036),
              (0.48 + 0.09 * (i % 3), 0.029, 0.009), "#8DCED3", -0.13)


def build_world(models):
    root = ET.Element("sdf", version="1.9")
    world = _child(root, "world", name=WORLD)
    physics = _child(world, "physics", name="lesson", type="ignored")
    _child(physics, "max_step_size", 0.005)
    _child(physics, "real_time_factor", 1)
    for library, system in (("physics", "Physics"), ("scene-broadcaster", "SceneBroadcaster"),
                            ("altimeter", "Altimeter"), ("imu", "Imu"), ("magnetometer", "Magnetometer")):
        plugin = _plugin(world, library, system)
        if library == "magnetometer":
            _child(plugin, "use_units_gauss", "false")
    # A synthetic origin gives the magnetometer a valid reference surface.
    origin = _child(world, "spherical_coordinates")
    _child(origin, "surface_model", "EARTH_WGS84")
    for tag in ("latitude_deg", "longitude_deg", "elevation", "heading_deg"):
        _child(origin, tag, 0)
    _child(world, "magnetic_field", "0.000022 0.000004 -0.000043")
    scene = _child(world, "scene")
    _child(scene, "ambient", "0.68 0.71 0.76 1")
    _child(scene, "background", "0.76 0.86 0.89 1")
    _child(scene, "grid", "false")
    sun = _child(world, "light", type="directional", name="sun")
    _child(sun, "pose", "0 0 12 0 0 0")
    _child(sun, "direction", "-0.45 0.3 -0.85")
    _child(sun, "diffuse", "0.82 0.81 0.76 1")
    _child(sun, "cast_shadows", "true")
    _shore(world)
    for model in models:
        _platform(world, model)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def scene_identity(models, sdf):
    """Describe the exact generated input, without claiming physical calibration."""
    payload = json.dumps(models, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    world = ET.fromstring(sdf).find("world")
    passports = []
    for model in models:
        key = model["id"]
        body = world.find(f"model[@name='{key}']/link[@name='body']")
        sensor = body.find("sensor")
        passports.append({"id": key, "sensor": sensor.get("type"),
                          "sensor_hz": float(sensor.findtext("update_rate")),
                          "mass_kg": float(body.findtext("inertial/mass")),
                          "visuals": len(body.findall("visual")), "collisions": len(body.findall("collision")),
                          "gravity": body.findtext("gravity") == "true", "calibrated": False})
    return {"scene_version": 1, "world_sha256": hashlib.sha256(sdf).hexdigest(),
            "catalog_sha256": hashlib.sha256(payload.encode()).hexdigest(), "passports": passports}


def gui_config():
    """Only add viewing, camera and world-clock tools to the native Gazebo window."""
    window = ET.Element("window")
    _child(window, "width", 1180)
    _child(window, "height", 760)
    _child(window, "dialog_on_exit", "false")
    _child(window, "style", material_theme="Light", toolbar_color_light="#203346",
           toolbar_text_color_light="#ffffff", material_primary="BlueGrey", material_accent="Orange")
    _child(_child(window, "menus"), "drawer", default="false")
    plugins = [window]
    for name in ("MinimalScene", "GzSceneManager", "InteractiveViewControl", "CameraTracking",
                 "SelectEntities", "WorldControl", "WorldStats"):
        root = ET.Element("plugin", filename=name, name="3D View" if name == "MinimalScene" else name)
        plugins.append(root)
        ui = _child(root, "gz-gui")
        _child(ui, "property", "false", key="showTitleBar", type="bool")
        if name == "MinimalScene":
            _child(ui, "title", "3D View")
            _child(ui, "property", "docked", key="state", type="string")
            _child(root, "engine", "ogre2")
            _child(root, "scene", "scene")
            _child(root, "camera_pose", "0 -7.5 6.7 0 0.713 1.57079633")
            continue
        _child(ui, "property", "floating", key="state", type="string")
        _child(ui, "property", "false", key="resizable", type="bool")
        width, height = {"WorldControl": (185, 72), "WorldStats": (290, 110)}.get(name, (5, 5))
        _child(ui, "property", width, key="width", type="double")
        _child(ui, "property", height, key="height", type="double")
        if name in ("WorldControl", "WorldStats"):
            anchor = _child(ui, "anchors", target="3D View")
            side = "left" if name == "WorldControl" else "right"
            for edge in (side, "bottom"):
                _child(anchor, "line", own=edge, target=edge)
            if name == "WorldControl":
                _child(root, "play_pause", "true")
                _child(root, "step", "false")
                _child(root, "start_paused", "false")
                _child(root, "use_event", "true")
            else:
                for key in ("sim_time", "real_time_factor"):
                    _child(root, key, "true")
                for key in ("real_time", "iterations"):
                    _child(root, key, "false")
    return b"\n".join(ET.tostring(item, encoding="utf-8") for item in plugins)
