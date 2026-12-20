"""Round-trip the static oc-drop-1 fixture through OpenUSD. No renderer or Kit."""

import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path

from pxr import Gf, Usd, UsdGeom


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_stage(spec, output):
    stage = Usd.Stage.CreateNew(str(output))
    UsdGeom.SetStageMetersPerUnit(stage, 1)
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    stage.SetDefaultPrim(UsdGeom.Xform.Define(stage, "/World").GetPrim())
    for name, pos, size, rgb in spec["boxes"] + [spec["ball"]]:
        path = "/World/" + name
        if name == "ball":
            geom = UsdGeom.Sphere.Define(stage, path)
            geom.CreateRadiusAttr(size[0])
            r = Gf.Vec3f(size[0])
            geom.CreateExtentAttr([-r, r])
        else:
            geom = UsdGeom.Cube.Define(stage, path)
            geom.CreateSizeAttr(1)
            geom.CreateExtentAttr([Gf.Vec3f(-0.5), Gf.Vec3f(0.5)])
        geom.AddTranslateOp().Set(Gf.Vec3d(*pos))
        if name != "ball":
            geom.AddScaleOp(UsdGeom.XformOp.PrecisionDouble).Set(Gf.Vec3d(*size))
        # Display metadata only. The source does not define a common colour space.
        geom.CreateDisplayColorAttr([Gf.Vec3f(*rgb)])

    camera = UsdGeom.Camera.Define(stage, "/World/Camera")
    # Row vectors: USD right, up, back in the ENU frame, then translation.
    cx, cy, cz = spec["camera"]
    pose = Gf.Matrix4d(0, -1, 0, 0, 0, 0, 1, 0, -1, 0, 0, 0, cx, cy, cz, 1)
    camera.AddTransformOp().Set(pose)
    camera.CreateProjectionAttr(UsdGeom.Tokens.perspective)
    camera.CreateClippingRangeAttr(Gf.Vec2f(0.05, 30))
    # A virtual 36 mm film width expressed in tenths of a metre.
    aperture = 0.36
    camera.CreateHorizontalApertureAttr(aperture)
    camera.CreateVerticalApertureAttr(aperture * spec["height"] / spec["width"])
    camera.CreateFocalLengthAttr(aperture / (2 * math.tan(spec["fov"] / 2)))
    stage.GetRootLayer().Save()


def inspect_geometry(stage, spec):
    cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(), [UsdGeom.Tokens.default_])
    scale = UsdGeom.GetStageMetersPerUnit(stage)
    points = []
    errors = []
    for name, pos, size, _ in spec["boxes"] + [spec["ball"]]:
        prim = stage.GetPrimAtPath("/World/" + name)
        expected = UsdGeom.Sphere if name == "ball" else UsdGeom.Cube
        if not prim or not prim.IsA(expected):
            raise ValueError(f"Missing or wrong geometry for {name}")
        shape = UsdGeom.Boundable(prim)
        actual_extent = UsdGeom.Boundable.ComputeExtentFromPlugins(
            shape, Usd.TimeCode.Default()
        )
        if actual_extent != shape.GetExtentAttr().Get():
            raise ValueError(f"Stale extent on {name}")
        bound = cache.ComputeWorldBound(prim).ComputeAlignedRange()
        actual_size = bound.GetSize()
        actual_center = bound.GetMidpoint()
        target_size = [2 * size[0]] * 3 if name == "ball" else size
        for measured, target in [(actual_size, target_size), (actual_center, pos)]:
            errors.extend(abs(m * scale - t) for m, t in zip(measured, target))
        # Ignore the surrounding room. Check centres and all corners of targets,
        # regardless of occlusion, and only the centre of the moving sphere.
        if name in {"floor", "back"}:
            continue
        points.append((actual_center, pos))
        if name != "ball":
            for signs in itertools.product([-1, 1], repeat=3):
                actual = [v + s * d / 2 for v, s, d in zip(actual_center, signs, actual_size)]
                target = [v + s * d / 2 for v, s, d in zip(pos, signs, size)]
                points.append((Gf.Vec3d(*actual), target))
    return max(errors), points


def projection_error(camera, spec, points):
    frustum = camera.GetCamera(Usd.TimeCode.Default()).frustum
    transform = frustum.ComputeViewMatrix() * frustum.ComputeProjectionMatrix()
    width, height = spec["width"], spec["height"]
    focal_pixels = width / (2 * math.tan(spec["fov"] / 2))
    errors = []
    for measured, target in points:
        # Continuous pixel-edge coordinates. The upper left edge is (0, 0).
        clip = Gf.Vec4d(*measured, 1) * transform
        if clip[3] <= 0 or abs(clip[2]) > clip[3]:
            raise ValueError("Target behind the camera or outside clipping planes")
        u = width * (1 + clip[0] / clip[3]) / 2
        v = height * (1 - clip[1] / clip[3]) / 2
        dx, dy, dz = [p - c for p, c in zip(target, spec["camera"])]
        expected_u = width / 2 - focal_pixels * dy / dx
        expected_v = height / 2 - focal_pixels * dz / dx
        errors.append(math.hypot(u - expected_u, v - expected_v))
    return max(errors)


def run(source, output):
    spec = json.loads(source.read_text())
    if spec["id"] != "oc-drop-1" or output.suffix != ".usda" or output.exists():
        raise ValueError("Use the oc-drop-1 fixture and a new .usda output path")
    make_stage(spec, output)
    stage = Usd.Stage.Open(str(output))
    if UsdGeom.GetStageUpAxis(stage) != UsdGeom.Tokens.z:
        raise ValueError("Wrong vertical axis")
    geometry, points = inspect_geometry(stage, spec)
    camera = UsdGeom.Camera.Get(stage, "/World/Camera")
    projection = projection_error(camera, spec, points)
    # Negative controls are confined to the session layer, never saved to disk.
    with Usd.EditContext(stage, stage.GetSessionLayer()):
        UsdGeom.SetStageMetersPerUnit(stage, 0.01)
        bad_scale, changed_points = inspect_geometry(stage, spec)
        scale_projection = projection_error(camera, spec, changed_points)
        UsdGeom.SetStageMetersPerUnit(stage, 1.0)
        focal = camera.GetFocalLengthAttr()
        focal.Set(focal.Get() * 1.01)
        bad_focal = projection_error(camera, spec, points)
    report = {
        "scene": spec["id"],
        "input_sha256": sha(source),
        "usd_sha256": sha(output),
        "openusd_version": list(Usd.GetVersion()),
        "shape_count": len(spec["boxes"]) + 1,
        "projection_point_count": len(points),
        "max_center_or_size_component_error_m": geometry,
        "max_pixel_error": projection,
        "control_meters_per_unit_0.01": {
            "max_center_or_size_component_error_m": bad_scale,
            "max_pixel_error": scale_projection,
        },
        "control_focal_length_times_1.01_max_pixel_error": bad_focal,
        "rendered": False,
    }
    print(json.dumps(report, indent=2, allow_nan=False))
    if not (
        geometry < 1e-6
        and projection < 1e-3
        and bad_scale > 1
        and scale_projection < 1e-3
        and bad_focal > 1
    ):
        raise SystemExit("Unexpected result in the baseline or a control")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.scene, args.output)
