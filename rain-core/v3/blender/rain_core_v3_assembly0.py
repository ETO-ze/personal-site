"""Build the Rain Core V3 Assembly 0 master and its derived exploded review.

The assembled model is the only saved truth. The exploded review is calculated
from component-local mating frames in assembly_contract.json, never from a
generic render-layer Z offset.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

V3_ROOT = Path(__file__).resolve().parents[1]
CONTRACT_PATH = V3_ROOT / "assembly" / "assembly_contract.json"
RENDER_DIR = V3_ROOT / "renders"
EXPORT_DIR = V3_ROOT / "exports"
BLEND_PATH = V3_ROOT / "rain_core_v3_assembly0.blend"
GLB_PATH = EXPORT_DIR / "rain_core_v3_assembly0.glb"
ROOT_COLLECTION = "RC_V3_ASSEMBLY_0"
sys.path.insert(0, str(Path(__file__).resolve().parent))
import rain_core_v3_phase01 as p01
import rain_core_v3_complete as complete


def remove_previous():
    # This script is a deterministic master-file builder.  Do not retain
    # Blender's startup Cube/Camera/Light: a startup cube can enclose the
    # assembly camera and turn the review render into a flat grey frame.
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    old = bpy.data.collections.get(ROOT_COLLECTION)
    if old:
        bpy.data.collections.remove(old)


def make_collection(name, parent):
    col = bpy.data.collections.new(name)
    parent.children.link(col)
    return col


def part(name, collection, parent, mate_parent, joint, explode_vector):
    obj = p01.empty(name, collection, parent)
    obj.empty_display_type = "CUBE"
    obj["rc_type"] = "part"
    obj["mate_parent"] = mate_parent or "WORLD"
    obj["joint"] = joint or "GROUNDED"
    obj["explode_vector"] = tuple(round(value, 6) for value in explode_vector)
    obj["assembled_pose"] = "home"
    return obj


def set_mat(obj, mat):
    if obj.type in {"MESH", "CURVE"}:
        obj.data.materials.clear()
        obj.data.materials.append(mat)


def disc(name, collection, parent, location, radius, depth, mat, vertices=64):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=location)
    obj = bpy.context.object
    obj.name = name
    p01.link_only(obj, collection)
    obj.parent = parent
    set_mat(obj, mat)
    bevel = obj.modifiers.new("EDGE_BREAK", "BEVEL")
    bevel.width = 0.0015
    bevel.segments = 2
    return obj


def beam(name, collection, parent, start, end, width, depth, mat):
    obj = p01.box(name, collection, start, end, width, depth, parent)
    set_mat(obj, mat)
    bevel = obj.modifiers.new("EDGE_BREAK", "BEVEL")
    bevel.width = min(width, depth) * 0.16
    bevel.segments = 2
    return obj


def path(name, collection, parent, points, radius, mat):
    obj = p01.curve(name, collection, points, radius, parent)
    set_mat(obj, mat)
    return obj


def vector(angle_deg, distance, z=0):
    angle = math.radians(angle_deg)
    return Vector((math.cos(angle) * distance, math.sin(angle) * distance, z))


def tangent(angle_deg, distance):
    angle = math.radians(angle_deg)
    return Vector((-math.sin(angle) * distance, math.cos(angle) * distance, 0))


def explode_for(angle_deg, local_axis, distance):
    radial = vector(angle_deg, 1)
    cross = tangent(angle_deg, 1)
    return radial * local_axis[0] * distance + cross * local_axis[1] * distance + Vector((0, 0, local_axis[2] * distance))


def add_clevis(root, collection, angle, materials):
    radial = vector(angle, 1)
    lateral = tangent(angle, 1)
    center = radial * 0.127
    for side in (-1, 1):
        beam(f"{root.name}_FORK_{'L' if side < 0 else 'R'}", collection, root, center + lateral * side * 0.011, radial * 0.163 + lateral * side * 0.011, 0.009, 0.020, materials["steel"])
    beam(f"{root.name}_BRIDGE", collection, root, radial * 0.151 - lateral * 0.018, radial * 0.151 + lateral * 0.018, 0.008, 0.020, materials["graphite"])


def add_pin(root, collection, angle, materials):
    point = vector(angle, 0.145, 0.024)
    disc(f"{root.name}_MESH", collection, root, point, 0.016, 0.034, materials["cyan"], 32)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.019, minor_radius=0.003, major_segments=32, minor_segments=6, location=point)
    ring = bpy.context.object
    ring.name = f"{root.name}_RETAINER"
    p01.link_only(ring, collection)
    ring.parent = root
    set_mat(ring, materials["steel"])


def add_carrier(root, collection, angle, materials, kind):
    center = vector(angle, 0.238, 0.029)
    disc(f"{root.name}_DISC", collection, root, center, 0.027, 0.018, materials["steel"], 40)
    disc(f"{root.name}_ADDRESS", collection, root, center + Vector((0, 0, 0.012)), 0.010, 0.010, materials["cyan" if kind in {"I01", "I03"} else "steel_dim"], 24)
    ring = p01.curve(f"{root.name}_RING", "" if False else collection, [center + Vector((math.cos(i * math.tau / 24) * 0.034, math.sin(i * math.tau / 24) * 0.034, 0.037)) for i in range(25)], 0.0016, root, True)
    set_mat(ring, materials["steel_dim"])


def add_dock(root, collection, angle, materials):
    radial = vector(angle, 1)
    center = radial * 0.342
    plate_end = radial * 0.398
    beam(f"{root.name}_STEM", collection, root, center, plate_end, 0.043, 0.024, materials["graphite"])
    plate = beam(f"{root.name}_FACE", collection, root, plate_end - tangent(angle, 0.028), plate_end + tangent(angle, 0.028), 0.025, 0.030, materials["steel"])
    plate.rotation_euler[2] = math.radians(angle)
    disc(f"{root.name}_PORT", collection, root, plate_end + Vector((0, 0, 0.020)), 0.011, 0.010, materials["amber"], 24)


def add_arc(root, collection, start, end, materials, color_key):
    points = [vector(start + (end - start) * index / 36, 0.420, 0.008) for index in range(37)]
    outer = path(f"{root.name}_OUTER", collection, root, points, 0.0085, materials[color_key])
    inner_points = [vector(start + 3 + (end - start - 6) * index / 32, 0.387, 0.002) for index in range(33)]
    inner = path(f"{root.name}_INNER", collection, root, inner_points, 0.0024, materials["glass"])
    for endpoint in (points[0], points[-1]):
        radial = Vector((endpoint.x, endpoint.y, 0)).normalized()
        beam(f"{root.name}_STANDOFF_{'A' if endpoint == points[0] else 'B'}", collection, root, endpoint - radial * 0.040, endpoint - radial * 0.006, 0.008, 0.018, materials["steel"])
    return outer, inner


def add_practice(assembly_root, collection, joints_collection, angle, pid, rail_style, materials, created):
    sub = p01.empty(f"ASY_{pid}", collection, assembly_root)
    sub["rc_type"] = "subassembly"
    sub["datum_angle_deg"] = angle
    local = lambda axis, dist: explode_for(angle, axis, dist)
    clevis = part(f"PRT_{pid}_CLEVIS", collection, sub, "PRT_A0_BEARING_CARRIER", f"J{pid[-1]}", local((1, 0, 0), 0.034))
    add_clevis(clevis, collection, angle, materials)
    created.add(clevis.name)
    pin = part(f"PRT_{pid}_PIN", collection, sub, clevis.name, f"J{pid[-1]}", local((0, 0, 1), 0.048))
    add_pin(pin, joints_collection, angle, materials)
    created.add(pin.name)
    radial = vector(angle, 1)
    lateral = tangent(angle, 1)
    rail_id = f"PRT_{pid}_{'RAILS' if pid == 'P02' else 'FRAME' if pid == 'P03' else 'RIBS' if pid == 'P04' else 'RAIL'}"
    rail = part(rail_id, collection, sub, clevis.name, f"J{pid[-1]}", local((1, 0, 0), 0.078 if pid != 'P04' else 0.084))
    if rail_style == "straight":
        beam(f"{rail.name}_MESH", collection, rail, radial * 0.158, radial * 0.345, 0.030, 0.022, materials["steel"])
    elif rail_style == "twin":
        for side in (-1, 1): beam(f"{rail.name}_{'A' if side < 0 else 'B'}", collection, rail, radial * 0.158 + lateral * side * 0.016, radial * 0.338 + lateral * side * 0.016, 0.010, 0.020, materials["steel_dim"])
        beam(f"{rail.name}_TIP", collection, rail, radial * 0.330 - lateral * 0.021, radial * 0.330 + lateral * 0.021, 0.010, 0.020, materials["steel"])
    elif rail_style == "curve":
        points = [radial * 0.158 + Vector((0, 0, 0.006)), vector(angle + 10, 0.240, 0.008), vector(angle - 8, 0.345, 0.006)]
        path(f"{rail.name}_MESH", collection, rail, points, 0.011, materials["steel"])
    else:
        for delta in (-10, 10): beam(f"{rail.name}_{'A' if delta < 0 else 'B'}", collection, rail, radial * 0.158, vector(angle + delta, 0.352), 0.018, 0.024, materials["graphite"])
        beam(f"{rail.name}_LOCK", collection, rail, vector(angle - 10, 0.342), vector(angle + 10, 0.342), 0.026, 0.026, materials["steel"])
    created.add(rail.name)
    carrier_id = f"PRT_I0{pid[-1]}_CARRIER"
    carrier = part(carrier_id, collection, sub, rail.name, "fixed", local((0, 0, 1), 0.040))
    add_carrier(carrier, collection, angle, materials, f"I0{pid[-1]}")
    created.add(carrier.name)
    dock_id = f"PRT_W0{pid[-1]}_DOCK"
    dock = part(dock_id, collection, sub, rail.name, "fixed", local((1, 0, 0), 0.064))
    add_dock(dock, collection, angle, materials)
    created.add(dock.name)
    conduit = part(f"PRT_R0{pid[-1]}_CONDUIT", collection, sub, "PRT_A0_SPINDLE", "fixed", local((0, 0, 1), 0.030))
    nodes = [vector(angle, 0.050, 0.052), vector(angle + (7 if pid in {'P02', 'P03'} else -5), 0.190, 0.056), vector(angle, 0.325, 0.058)]
    path(f"{conduit.name}_PATH", collection, conduit, nodes, 0.0035, materials["cyan" if pid != 'P02' else 'amber'])
    for number, node in enumerate(nodes[1:], 1): disc(f"{conduit.name}_NODE_{number}", collection, conduit, node, 0.008, 0.008, materials["cyan"], 20)
    created.add(conduit.name)
    return sub


def build():
    contract = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
    remove_previous()
    root_col = bpy.data.collections.new(ROOT_COLLECTION)
    bpy.context.scene.collection.children.link(root_col)
    cols = {name: make_collection(name, root_col) for name in ("00_DATUM", "01_CORE", "02_PRACTICE", "03_JOINTS", "04_ROUTE_OUTPUT", "05_BOUNDARY", "09_PRESENTATION", "10_EXPORT")}
    materials = {
        "graphite": complete.material("ASM_GRAPHITE", (0.025, 0.050, 0.060), 0.74, 0.32),
        "steel": complete.material("ASM_STEEL", (0.22, 0.37, 0.42), 0.86, 0.22),
        "steel_dim": complete.material("ASM_STEEL_DIM", (0.075, 0.15, 0.18), 0.64, 0.42),
        "glass": complete.material("ASM_GLASS", (0.11, 0.40, 0.46), 0.12, 0.12, 0.20),
        "cyan": complete.material("ASM_CYAN", (0.08, 0.78, 0.88), 0.12, 0.25, emission=(0.01, 0.33, 0.42)),
        "amber": complete.material("ASM_AMBER", (0.88, 0.40, 0.08), 0.18, 0.28, emission=(0.32, 0.07, 0.01))
    }
    root = p01.empty("RC_ASSEMBLY_ROOT", cols["00_DATUM"])
    root["contract"] = contract["id"]
    for name, value in contract["datums"].items():
        datum = p01.empty(name, cols["00_DATUM"], root, display="SINGLE_ARROW")
        if "angle_deg" in value: datum.rotation_euler[2] = math.radians(value["angle_deg"])
    created = set()
    core = p01.empty("ASY_A0_CORE", cols["01_CORE"], root)
    backplate = part("PRT_A0_BACKPLATE", cols["01_CORE"], core, None, None, (0, 0, 0))
    disc("PRT_A0_BACKPLATE_MESH", cols["01_CORE"], backplate, (0, 0, -0.014), 0.116, 0.018, materials["graphite"])
    created.add(backplate.name)
    carrier = part("PRT_A0_BEARING_CARRIER", cols["01_CORE"], core, backplate.name, "J00", (0, 0, 0.045))
    disc("PRT_A0_BEARING_CARRIER_MESH", cols["01_CORE"], carrier, (0, 0, 0.000), 0.102, 0.018, materials["steel"])
    created.add(carrier.name)
    spindle = part("PRT_A0_SPINDLE", cols["01_CORE"], core, carrier.name, "J00", (0, 0, 0.072))
    disc("PRT_A0_SPINDLE_MESH", cols["01_CORE"], spindle, (0, 0, 0.016), 0.067, 0.034, materials["graphite"])
    created.add(spindle.name)
    aperture = part("PRT_A0_APERTURE", cols["01_CORE"], core, spindle.name, "J00", (0, 0, 0.102))
    disc("PRT_A0_APERTURE_MESH", cols["01_CORE"], aperture, (0, 0, 0.037), 0.049, 0.008, materials["glass"])
    created.add(aperture.name)
    kernel = part("PRT_A0_KERNEL", cols["01_CORE"], core, aperture.name, "J00", (0, 0, 0.126))
    disc("PRT_A0_KERNEL_MESH", cols["01_CORE"], kernel, (0, 0, 0.049), 0.022, 0.014, materials["cyan"])
    created.add(kernel.name)
    for radius in (0.073, 0.088):
        bpy.ops.mesh.primitive_torus_add(major_radius=radius, minor_radius=0.003, major_segments=48, minor_segments=8, location=(0, 0, 0.028))
        ring = bpy.context.object
        ring.name = f"J00_BEARING_RING_{int(radius * 1000)}"
        p01.link_only(ring, cols["03_JOINTS"])
        ring.parent = carrier
        set_mat(ring, materials["steel_dim"])
    practice_specs = (("P01", 198, "straight"), ("P02", 112, "twin"), ("P03", 28, "curve"), ("P04", 292, "ribs"))
    for pid, angle, style in practice_specs:
        add_practice(root, cols["02_PRACTICE"], cols["03_JOINTS"], angle, pid, style, materials, created)
    output = p01.empty("ASY_A4_A5_OUTPUT", cols["04_ROUTE_OUTPUT"], root)
    fin_bank = part("PRT_A5_FIN_BANKS", cols["04_ROUTE_OUTPUT"], output, "PRT_R01_CONDUIT", "fixed", (0, 0, 0.052))
    for group, angle in enumerate((198, 112, 28, 292), 1):
        for number in range(4):
            radius = 0.268 + number * 0.020
            center = vector(angle + (number - 1.5) * 3.5, radius, 0.036 + number * 0.003)
            beam(f"PRT_A5_FIN_G{group}_{number + 1}", cols["04_ROUTE_OUTPUT"], fin_bank, center - tangent(angle, 0.016), center + tangent(angle, 0.016), 0.0046, 0.014, materials["cyan" if number in {1, 3} else "steel"])
    created.add(fin_bank.name)
    boundary = p01.empty("ASY_A6_BOUNDARY", cols["05_BOUNDARY"], root)
    for part_id, start, end, color in (("PRT_B01_OPEN_ARC", 145, 225, "cyan"), ("PRT_B02_QUIET_ARC", 25, 120, "steel"), ("PRT_B03_PRIVATE_ARC", 255, 350, "graphite")):
        arc = part(part_id, cols["05_BOUNDARY"], boundary, "ASY_P01" if part_id == "PRT_B01_OPEN_ARC" else "ASY_P04", "J05" if part_id == "PRT_B01_OPEN_ARC" else "J06" if part_id == "PRT_B03_PRIVATE_ARC" else "fixed", (0, 0, 0.050))
        add_arc(arc, cols["05_BOUNDARY"], start, end, materials, color)
        created.add(arc.name)
    expected = {part_item["id"] for sub in contract["subassemblies"] for part_item in sub["parts"]}
    missing = sorted(expected - created)
    if missing:
        raise RuntimeError("Assembly contract components missing from master: " + ", ".join(missing))
    return root_col, root, created


def set_camera(obj, target=(0, 0, 0.02)):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def render(root_col):
    RENDER_DIR.mkdir(parents=True, exist_ok=True)
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1800
    scene.render.resolution_y = 1800
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.look = "AgX - Medium High Contrast"
    complete.set_world((0.003, 0.011, 0.016))
    cam_data = bpy.data.cameras.new("CAM_ASSEMBLY_HERO")
    cam = bpy.data.objects.new("CAM_ASSEMBLY_HERO", cam_data)
    root_col.children["09_PRESENTATION"].objects.link(cam)
    cam.location = (0.18, -0.13, 1.24)
    cam_data.lens = 56
    set_camera(cam)
    scene.camera = cam
    for name, position, energy, size in (("ASM_KEY", (-0.34, -0.30, 0.78), 16, 0.54), ("ASM_FILL", (0.34, 0.22, 0.46), 6, 0.42), ("ASM_RIM", (0.12, -0.42, 0.32), 9, 0.28)):
        data = bpy.data.lights.new(name, "AREA")
        data.energy, data.shape, data.size = energy, "DISK", size
        light = bpy.data.objects.new(name, data)
        root_col.children["09_PRESENTATION"].objects.link(light)
        light.location = position
        set_camera(light)
    scene.render.filepath = str(RENDER_DIR / "assembly0_assembled.png")
    bpy.ops.render.render(write_still=True)
    parts = [obj for obj in root_col.all_objects if obj.get("rc_type") == "part" and obj.get("assembled_pose") == "home"]
    for item in parts:
        item.location += Vector(item["explode_vector"])
    scene.render.filepath = str(RENDER_DIR / "assembly0_exploded.png")
    bpy.ops.render.render(write_still=True)
    for item in parts:
        item.location -= Vector(item["explode_vector"])
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))
    bpy.ops.export_scene.gltf(filepath=str(GLB_PATH), export_format="GLB", export_yup=True, export_extras=True, export_materials="EXPORT")


if __name__ == "__main__":
    collection, _, _ = build()
    render(collection)
    print(f"Assembly 0 generated: {BLEND_PATH}")
