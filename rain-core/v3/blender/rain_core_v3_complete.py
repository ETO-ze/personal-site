"""Generate the complete, semantic DuskRain Rain Core V3 assembly.

This starts from the approved Phase 01 skeleton and adds only named assemblies
that map to the V3 narrative: index, work, route, output and boundary.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

V3_ROOT = Path(__file__).resolve().parents[1]
EXPORT_DIR = V3_ROOT / "exports"
RENDER_DIR = V3_ROOT / "renders"
BLEND_PATH = V3_ROOT / "rain_core_v3_complete.blend"
GLB_PATH = EXPORT_DIR / "rain_core_v3_complete.glb"
sys.path.insert(0, str(Path(__file__).resolve().parent))
import rain_core_v3_phase01 as p01


def material(name, color, metalness, roughness, alpha=1.0, emission=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.surface_render_method = "DITHERED" if alpha < 1 else "DITHERED"
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, alpha)
    bsdf.inputs["Metallic"].default_value = metalness
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Alpha"].default_value = alpha
    if emission:
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (*emission, 1)
            bsdf.inputs["Emission Strength"].default_value = 1.6
        elif "Emission" in bsdf.inputs:
            bsdf.inputs["Emission"].default_value = (*emission, 1)
            bsdf.inputs["Emission Strength"].default_value = 1.6
    return mat


def apply(obj, mat):
    if obj.type in {"MESH", "CURVE"}:
        obj.data.materials.clear()
        obj.data.materials.append(mat)


def add_joint(name, collection, position, radius, parent, mat):
    bpy.ops.mesh.primitive_torus_add(major_radius=radius, minor_radius=0.004, major_segments=32, minor_segments=6, location=position)
    obj = bpy.context.object
    obj.name = name
    p01.link_only(obj, collection)
    obj.parent = parent
    apply(obj, mat)
    return obj


def add_disc(name, collection, position, radius, depth, parent, mat):
    obj = p01.cylinder(name, collection, radius, depth, position[2], parent)
    obj.location.x, obj.location.y = position[0], position[1]
    apply(obj, mat)
    return obj


def add_route(name, collection, points, parent, mat):
    obj = p01.curve(name, collection, points, 0.0042, parent)
    apply(obj, mat)
    obj["rc_type"] = "semantic_route"
    return obj


def add_fin(name, collection, center, angle, length, width, parent, mat):
    start = Vector(center) - Vector((math.cos(angle), math.sin(angle), 0)) * length * 0.5
    end = Vector(center) + Vector((math.cos(angle), math.sin(angle), 0)) * length * 0.5
    obj = p01.box(name, collection, start, end, width, 0.014, parent)
    apply(obj, mat)
    return obj


def add_dock(name, collection, angle_deg, parent, mat, signal_mat):
    angle = math.radians(angle_deg)
    radial = Vector((math.cos(angle), math.sin(angle), 0))
    center = radial * 0.305
    outer = radial * 0.372
    dock = p01.box(f"{name}_PLATE", collection, center, outer, 0.046, 0.018, parent)
    apply(dock, mat)
    lock = p01.box(f"{name}_LOCK", collection, outer - radial * 0.014, outer + radial * 0.024, 0.058, 0.024, parent)
    apply(lock, signal_mat)
    return dock


def build_complete():
    rc_collection, _, _ = p01.build()
    cols = {col.name: col for col in rc_collection.children}
    root = bpy.data.objects["RC_ROOT"]
    graphite = material("RC_GRAPHITE", (0.055, 0.078, 0.090), 0.72, 0.31)
    steel = material("RC_STEEL", (0.30, 0.39, 0.43), 0.82, 0.24)
    steel_dim = material("RC_STEEL_DIM", (0.13, 0.19, 0.22), 0.66, 0.42)
    glass = material("RC_SMOKED_GLASS", (0.18, 0.40, 0.47), 0.08, 0.12, 0.22)
    cyan = material("RC_SIGNAL_CYAN", (0.12, 0.77, 0.88), 0.18, 0.26, emission=(0.02, 0.40, 0.54))
    amber = material("RC_SIGNAL_AMBER", (0.88, 0.46, 0.12), 0.18, 0.30, emission=(0.42, 0.11, 0.01))
    bpy.data.lights["REVIEW_KEY"].energy = 18
    bpy.data.lights["REVIEW_FILL"].energy = 5
    bpy.data.lights["REVIEW_RIM"].energy = 9

    for obj in rc_collection.all_objects:
        if obj.type in {"MESH", "CURVE"}:
            apply(obj, steel_dim if obj.name.startswith("GUIDE") else graphite)

    a0 = bpy.data.objects["A0_SPINDLE_ROOT"]
    for name in ("A0_SPINDLE_ENVELOPE", "A0_COLLAR_ENVELOPE", "A0_CARRIER_ENVELOPE"):
        apply(bpy.data.objects[name], graphite)
    add_disc("A0_GLASS_APERTURE", cols["01_A0_SPINDLE"], (0, 0, 0.034), 0.071, 0.007, a0, glass)
    add_disc("A0_KERNEL", cols["01_A0_SPINDLE"], (0, 0, 0.043), 0.027, 0.012, a0, cyan)
    for radius in (0.037, 0.050):
        add_joint(f"J00_SPINDLE_RING_{int(radius * 1000)}", cols["03_JOINTS"], (0, 0, 0.047), radius, a0, steel)

    practice_styles = {"P01": steel, "P02": steel_dim, "P03": steel, "P04": graphite}
    for pid, angle in (("P01", 198), ("P02", 112), ("P03", 28), ("P04", 292)):
        arm = bpy.data.objects[f"{pid}_ROOT"]
        for child in arm.children:
            apply(child, practice_styles[pid])
        joint_position = p01.polar(0.108, angle, 0.020)
        add_joint(f"J_{pid}_PIVOT", cols["03_JOINTS"], joint_position, 0.021 if pid != "P04" else 0.026, arm, cyan if pid == "P03" else steel)

    a2 = p01.empty("A2_INDEX_ROOT", cols["04_A2_INDEX"], root)
    a2["rc_id"], a2["semantic"] = "A2", "index"
    carrier_specs = (("I01", 214, "works_home"), ("I02", 126, "tools_automation"), ("I03", 42, "markets_research"), ("I04", 306, "notes_life"))
    for idx, (name, angle, target) in enumerate(carrier_specs):
        carrier = p01.empty(f"{name}_ROOT", cols["04_A2_INDEX"], a2)
        carrier["target"], carrier["semantic"] = target, "index_carrier"
        point = p01.polar(0.164, angle, -0.002)
        add_disc(f"{name}_CARRIER", cols["04_A2_INDEX"], point, 0.028, 0.010, carrier, steel)
        add_disc(f"{name}_ADDRESS", cols["04_A2_INDEX"], (point[0], point[1], 0.008), 0.012, 0.012, carrier, cyan if idx in (0, 2) else steel_dim)
        add_joint(f"J_{name}_CARRIER", cols["03_JOINTS"], (point[0], point[1], 0.014), 0.030, carrier, steel_dim)
    for tick in range(28):
        if tick in {3, 11, 19, 24}:
            continue
        angle = tick / 28 * math.tau
        point = Vector((math.cos(angle) * 0.245, math.sin(angle) * 0.245, -0.011))
        add_fin(f"A2_INDEX_TICK_{tick:02}", cols["04_A2_INDEX"], point, angle + math.pi / 2, 0.018 if tick % 4 else 0.028, 0.0026, a2, steel_dim)

    a3 = p01.empty("A3_WORK_DOCKS_ROOT", cols["05_A3_WORK_DOCKS"], root)
    a3["rc_id"], a3["semantic"] = "A3", "selected_work"
    for name, angle, target in (("W01", 202, "blog"), ("W02", 118, "market_workbench"), ("W03", 34, "digital_twin"), ("W04", 294, "game")):
        dock = p01.empty(f"{name}_DOCK_ROOT", cols["05_A3_WORK_DOCKS"], a3)
        dock["target"], dock["semantic"] = target, "work_dock"
        add_dock(name, cols["05_A3_WORK_DOCKS"], angle, dock, steel, amber if name == "W02" else cyan)

    a4 = p01.empty("A4_ROUTER_ROOT", cols["06_A4_ROUTER"], root)
    a4["rc_id"], a4["semantic"] = "A4", "relationships"
    routes = (
        ("R01_TOOL_ROUTE", [(-0.020, -0.010, 0.051), (-0.105, -0.045, 0.052), p01.polar(0.290, 202, 0.052)], "P01"),
        ("R02_RESEARCH_ROUTE", [(0.010, 0.020, 0.051), (-0.035, 0.120, 0.052), p01.polar(0.282, 118, 0.052)], "P02"),
        ("R03_INTERFACE_ROUTE", [(0.022, 0.012, 0.051), (0.115, 0.070, 0.052), p01.polar(0.282, 34, 0.052)], "P03"),
        ("R04_DEPLOY_ROUTE", [(0.012, -0.022, 0.051), (0.075, -0.115, 0.052), p01.polar(0.285, 294, 0.052)], "P04"),
    )
    for index, (name, points, pid) in enumerate(routes):
        add_route(name, cols["06_A4_ROUTER"], points, a4, cyan if index != 1 else amber)
        for node_index, point in enumerate(points[1:]):
            add_disc(f"{name}_NODE_{node_index + 1}", cols["06_A4_ROUTER"], point, 0.009 if node_index == 0 else 0.012, 0.008, a4, cyan)

    a5 = p01.empty("A5_RAIN_ROOT", cols["07_A5_RAIN"], root)
    a5["rc_id"], a5["semantic"] = "A5", "activity"
    for group, base_angle in enumerate((202, 118, 34, 294)):
        for fin in range(5):
            angle = math.radians(base_angle + (fin - 2) * 4.2)
            radius = 0.208 + fin * 0.017
            center = (math.cos(angle) * radius, math.sin(angle) * radius, 0.026 + fin * 0.003)
            add_fin(f"R_{group + 1}_RAIN_FIN_{fin + 1}", cols["07_A5_RAIN"], center, angle + 0.22, 0.036 + fin * 0.006, 0.005, a5, cyan if fin in (1, 4) else steel)

    a6 = p01.empty("A6_BOUNDARY_ROOT", cols["08_A6_BOUNDARY"], root)
    a6["rc_id"], a6["semantic"] = "A6", "access"
    boundary_specs = (("B01_OPEN_ROOT", 145, 225, cyan), ("B02_QUIET_ROOT", 25, 120, steel), ("B03_PRIVATE_ROOT", 255, 350, graphite))
    for name, start, end, mat in boundary_specs:
        boundary = p01.empty(name, cols["08_A6_BOUNDARY"], a6)
        boundary["semantic"] = name.split("_")[1].lower()
        segment = p01.ring_arc(f"{name}_SHELL", cols["08_A6_BOUNDARY"], 0.405, start, end, boundary, "solid")
        segment.data.bevel_depth = 0.0065 if name == "B01_OPEN_ROOT" else 0.009
        apply(segment, mat)
        inner = p01.ring_arc(f"{name}_INNER_RAIL", cols["08_A6_BOUNDARY"], 0.377, start + 4, end - 4, boundary, "solid")
        inner.data.bevel_depth = 0.0024
        apply(inner, glass if name != "B03_PRIVATE_ROOT" else steel_dim)

    for name in ("GUIDE_OUTER_ENVELOPE", "GUIDE_BOUNDARY_OPEN", "GUIDE_BOUNDARY_QUIET", "GUIDE_BOUNDARY_PRIVATE"):
        bpy.data.objects[name].hide_render = True
    return rc_collection, graphite, cyan


def set_world(color):
    world = bpy.context.scene.world
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = (*color, 1)
    background.inputs["Strength"].default_value = 0.14


def render_and_export(rc_collection):
    scene = bpy.context.scene
    RENDER_DIR.mkdir(parents=True, exist_ok=True)
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1800
    scene.render.resolution_y = 1800
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.look = "AgX - Medium High Contrast"
    set_world((0.004, 0.012, 0.019))
    scene.camera = bpy.data.objects["CAM_HERO"]
    scene.render.filepath = str(RENDER_DIR / "complete_hero.png")
    bpy.ops.render.render(write_still=True)
    scene.camera = bpy.data.objects["CAM_ORTHO_FRONT"]
    scene.render.filepath = str(RENDER_DIR / "complete_front.png")
    bpy.ops.render.render(write_still=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))
    bpy.ops.export_scene.gltf(filepath=str(GLB_PATH), export_format="GLB", export_yup=True, export_extras=True, export_materials="EXPORT")


if __name__ == "__main__":
    collection, _, _ = build_complete()
    render_and_export(collection)
    print(f"Complete V3 generated: {BLEND_PATH} / {GLB_PATH}")
