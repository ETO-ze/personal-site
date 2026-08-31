"""Build and render only DuskRain Rain Core V3 Phase 01.

The scene deliberately stops at the review skeleton: A0, four A1 practice
frames, datum guides, and review cameras. It creates no later assemblies.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import bpy
from mathutils import Vector


V3_ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = V3_ROOT / "config" / "core_schema.json"
RENDER_DIR = V3_ROOT / "renders"
BLEND_PATH = V3_ROOT / "rain_core_v3_p01.blend"
ROOT_COLLECTION = "RC_V3"
COLLECTION_NAMES = (
    "00_DATUM", "01_A0_SPINDLE", "02_A1_PRACTICE", "03_JOINTS",
    "04_A2_INDEX", "05_A3_WORK_DOCKS", "06_A4_ROUTER", "07_A5_RAIN",
    "08_A6_BOUNDARY", "09_PRESENTATION", "10_EXPORT",
)


def read_schema():
    with SCHEMA_PATH.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def remove_previous_v3():
    collection = bpy.data.collections.get(ROOT_COLLECTION)
    if collection:
        for obj in list(collection.all_objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.collections.remove(collection)


def new_collection(name, parent):
    col = bpy.data.collections.new(name)
    parent.children.link(col)
    return col


def link_only(obj, collection):
    for existing in list(obj.users_collection):
        existing.objects.unlink(obj)
    collection.objects.link(obj)


def empty(name, collection, parent=None, location=(0, 0, 0), display="PLAIN_AXES"):
    obj = bpy.data.objects.new(name, None)
    collection.objects.link(obj)
    obj.empty_display_type = display
    obj.empty_display_size = 0.035
    obj.location = location
    obj.parent = parent
    return obj


def box(name, collection, start, end, width, depth, parent):
    start, end = Vector(start), Vector(end)
    delta = end - start
    angle = math.atan2(delta.y, delta.x)
    bpy.ops.mesh.primitive_cube_add(location=(start + end) * 0.5)
    obj = bpy.context.object
    obj.name = name
    link_only(obj, collection)
    obj.rotation_euler[2] = angle
    obj.dimensions = (delta.length, width, depth)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.parent = parent
    return obj


def cylinder(name, collection, radius, depth, z, parent):
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=radius, depth=depth, location=(0, 0, z))
    obj = bpy.context.object
    obj.name = name
    link_only(obj, collection)
    obj.parent = parent
    bevel = obj.modifiers.new("RC_P01_EDGE_SOFTEN", "BEVEL")
    bevel.width = 0.0015
    bevel.segments = 2
    return obj


def curve(name, collection, points, bevel, parent, cyclic=False):
    data = bpy.data.curves.new(name, "CURVE")
    data.dimensions = "3D"
    data.resolution_u = 16
    data.bevel_depth = bevel
    data.bevel_resolution = 2
    spline = data.splines.new("BEZIER")
    spline.bezier_points.add(len(points) - 1)
    for point, co in zip(spline.bezier_points, points):
        point.co = co
        point.handle_left_type = "AUTO"
        point.handle_right_type = "AUTO"
    spline.use_cyclic_u = cyclic
    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    obj.parent = parent
    return obj


def polar(radius, degrees, z=0):
    angle = math.radians(degrees)
    return (radius * math.cos(angle), radius * math.sin(angle), z)


def ring_arc(name, collection, radius, start_deg, end_deg, parent, style="dash"):
    points = [polar(radius, start_deg + (end_deg - start_deg) * i / 24, -0.018) for i in range(25)]
    obj = curve(name, collection, points, 0.0012 if style == "dash" else 0.0008, parent)
    obj["rc_type"] = "datum_boundary_guide"
    return obj


def make_material(name, color, roughness=0.56):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = 0.0
    return material


def assign_material(root, material):
    for obj in root.all_objects:
        if obj.type in {"MESH", "CURVE"}:
            obj.data.materials.clear()
            obj.data.materials.append(material)


def set_world_color(color):
    world = bpy.context.scene.world
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = color
    background.inputs["Strength"].default_value = 0.35


def point_camera(camera, target=(0, 0, 0)):
    camera.rotation_euler = (Vector(target) - camera.location).to_track_quat("-Z", "Y").to_euler()


def add_camera(name, collection, location, orthographic=False):
    data = bpy.data.cameras.new(name)
    data.type = "ORTHO" if orthographic else "PERSP"
    data.lens = 68
    data.ortho_scale = 0.98
    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    obj.location = location
    point_camera(obj)
    return obj


def add_area_light(name, collection, location, energy, size):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.shape = "DISK"
    data.size = size
    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    obj.location = location
    point_camera(obj)
    return obj


def build():
    schema = read_schema()
    remove_previous_v3()
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)

    scene_root = bpy.context.scene.collection
    rc = bpy.data.collections.new(ROOT_COLLECTION)
    scene_root.children.link(rc)
    cols = {name: new_collection(name, rc) for name in COLLECTION_NAMES}

    root = empty("RC_ROOT", cols["00_DATUM"])
    root["rc_id"] = "ROOT"
    root["rc_type"] = "assembly_root"
    root["phase"] = "01_skeleton"
    outer_radius = schema["nominal_outer_diameter_m"] / 2

    origin = empty("DATUM_ORIGIN", cols["00_DATUM"], root)
    origin["rc_type"] = "datum_origin"
    front = empty("DATUM_FRONT", cols["00_DATUM"], root, display="SINGLE_ARROW")
    front.rotation_euler = (0, 0, 0)
    front["axis"] = "+Z"
    for datum_name, degrees in (("DATUM_P01_AXIS", 198), ("DATUM_P02_AXIS", 112), ("DATUM_P03_AXIS", 28), ("DATUM_P04_AXIS", 292)):
        datum = empty(datum_name, cols["00_DATUM"], root, display="SINGLE_ARROW")
        datum.rotation_euler[2] = math.radians(degrees)
        datum["axis_angle_deg"] = degrees
    for datum_name, semantic in (("DATUM_BOUNDARY_OPEN", "open"), ("DATUM_BOUNDARY_QUIET", "quiet"), ("DATUM_BOUNDARY_PRIVATE", "private")):
        datum = empty(datum_name, cols["00_DATUM"], root, display="CIRCLE")
        datum["semantic"] = semantic

    a0 = empty("A0_SPINDLE_ROOT", cols["01_A0_SPINDLE"], root)
    a0["rc_id"] = "A0"
    a0["semantic"] = "identity"
    cylinder("A0_SPINDLE_ENVELOPE", cols["01_A0_SPINDLE"], 0.046, 0.054, 0, a0)
    cylinder("A0_COLLAR_ENVELOPE", cols["01_A0_SPINDLE"], 0.066, 0.018, 0.011, a0)
    cylinder("A0_CARRIER_ENVELOPE", cols["01_A0_SPINDLE"], 0.1025, 0.010, -0.014, a0)

    arm_data = schema["practice_arms"]
    practice_roots = {}
    for pid, info in arm_data.items():
        practice = empty(f"{pid}_ROOT", cols["02_A1_PRACTICE"], root)
        practice["rc_id"] = pid
        practice["semantic"] = info["semantic"]
        practice["axis_angle_deg"] = info["angle_deg"]
        practice_roots[pid] = practice

    # P01: straight, socketed tool-development rail.
    p01 = practice_roots["P01"]
    box("P01_MAIN_RAIL_BLOCKOUT", cols["02_A1_PRACTICE"], polar(0.101, 198), polar(0.345, 198), 0.030, 0.018, p01)
    box("P01_OUTER_SOCKET_BLOCKOUT", cols["02_A1_PRACTICE"], polar(0.324, 198), polar(0.370, 198), 0.044, 0.022, p01)
    curve("P01_CENTERLINE", cols["02_A1_PRACTICE"], [polar(0.090, 198, 0.014), polar(0.370, 198, 0.014)], 0.0014, p01)

    # P02: narrow, calibrated research frame with distinct twin rails.
    p02 = practice_roots["P02"]
    angle = math.radians(112)
    offset = Vector((-math.sin(angle), math.cos(angle), 0)) * 0.016
    for suffix, sign in (("A", 1), ("B", -1)):
        start, end = Vector(polar(0.108, 112)) + offset * sign, Vector(polar(0.323, 112)) + offset * sign
        box(f"P02_CALIBRATION_RAIL_{suffix}", cols["02_A1_PRACTICE"], start, end, 0.009, 0.013, p02)
    box("P02_TIP_BRIDGE_BLOCKOUT", cols["02_A1_PRACTICE"], Vector(polar(0.306, 112)) - offset, Vector(polar(0.306, 112)) + offset, 0.010, 0.013, p02)
    curve("P02_CENTERLINE", cols["02_A1_PRACTICE"], [polar(0.090, 112, 0.014), polar(0.335, 112, 0.014)], 0.0012, p02)

    # P03: lighter curved interface frame, intentionally not another radial bar.
    p03 = practice_roots["P03"]
    curve("P03_CURVED_FRAME_BLOCKOUT", cols["02_A1_PRACTICE"], [polar(0.102, 28), polar(0.205, 40), polar(0.330, 20)], 0.010, p03)
    curve("P03_CENTERLINE", cols["02_A1_PRACTICE"], [polar(0.090, 28, 0.014), polar(0.205, 40, 0.014), polar(0.345, 20, 0.014)], 0.0012, p03)

    # P04: largest locked deploy-boundary frame with two divergent ribs.
    p04 = practice_roots["P04"]
    box("P04_LOCKED_RIB_A", cols["02_A1_PRACTICE"], polar(0.104, 292), polar(0.365, 302), 0.018, 0.020, p04)
    box("P04_LOCKED_RIB_B", cols["02_A1_PRACTICE"], polar(0.104, 292), polar(0.340, 281), 0.018, 0.020, p04)
    box("P04_OUTER_LOCK_BLOCKOUT", cols["02_A1_PRACTICE"], polar(0.333, 281), polar(0.370, 292), 0.038, 0.023, p04)
    curve("P04_CENTERLINE", cols["02_A1_PRACTICE"], [polar(0.090, 292, 0.014), polar(0.228, 292, 0.014), polar(0.370, 292, 0.014)], 0.0014, p04)

    # Datum-only outer envelope and access-sector guides; these are not A6 shell geometry.
    guide = curve("GUIDE_OUTER_ENVELOPE", cols["00_DATUM"], [polar(outer_radius, i, -0.018) for i in range(0, 361, 10)], 0.0009, root, cyclic=True)
    guide["rc_type"] = "datum_outer_envelope"
    ring_arc("GUIDE_BOUNDARY_OPEN", cols["00_DATUM"], outer_radius, 145, 225, root)
    ring_arc("GUIDE_BOUNDARY_QUIET", cols["00_DATUM"], outer_radius, 25, 120, root)
    ring_arc("GUIDE_BOUNDARY_PRIVATE", cols["00_DATUM"], outer_radius, 255, 350, root)

    cam_front = add_camera("CAM_ORTHO_FRONT", cols["09_PRESENTATION"], (0, 0, 2.2), orthographic=True)
    cam_front["mode"] = "orthographic_front"
    cam_hero = add_camera("CAM_HERO", cols["09_PRESENTATION"], (0.145, -0.085, 1.38))
    cam_hero["mode"] = "hero_yaw_6_pitch_4"
    add_area_light("REVIEW_KEY", cols["09_PRESENTATION"], (-0.42, -0.28, 0.85), 500, 0.55)
    add_area_light("REVIEW_FILL", cols["09_PRESENTATION"], (0.35, 0.28, 0.55), 220, 0.42)
    add_area_light("REVIEW_RIM", cols["09_PRESENTATION"], (0.0, -0.55, 0.35), 180, 0.30)

    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1800
    scene.render.resolution_y = 1800
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene["phase"] = "01_skeleton"
    scene["phase_limit"] = "A0+A1+Datum+Camera only"
    return rc, cam_front, cam_hero


def render_views(root, front, hero):
    RENDER_DIR.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    materials = {
        "dark": make_material("RC_P01_DIAGNOSTIC_LIGHT", (0.59, 0.68, 0.74)),
        "gray": make_material("RC_P01_DIAGNOSTIC_GRAPHITE", (0.12, 0.15, 0.18)),
        "silhouette": make_material("RC_P01_DIAGNOSTIC_BLACK", (0.006, 0.008, 0.010)),
    }
    settings = (
        ("front_dark.png", front, "dark", (0.008, 0.018, 0.030, 1)),
        ("front_gray.png", front, "gray", (0.78, 0.81, 0.84, 1)),
        ("hero_dark.png", hero, "dark", (0.008, 0.018, 0.030, 1)),
        ("silhouette.png", front, "silhouette", (0.97, 0.98, 0.98, 1)),
    )
    for filename, camera, material_key, world_color in settings:
        assign_material(root, materials[material_key])
        set_world_color(world_color)
        for obj in root.all_objects:
            if obj.type == "LIGHT":
                obj.hide_render = filename == "silhouette.png"
        scene.camera = camera
        scene.render.filepath = str(RENDER_DIR / filename)
        bpy.ops.render.render(write_still=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))


if __name__ == "__main__":
    rc_root, camera_front, camera_hero = build()
    render_views(rc_root, camera_front, camera_hero)
    print(f"Phase 01 complete: {BLEND_PATH}")
