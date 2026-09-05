"""Generate Rain Core Assembly 1 from its functional assembly contract.

This is an assembly illustration, not an arbitrary radial composition.  Each
part root represents a released service item; its geometry is parented below
that root.  The exploded review moves only those roots along interface-derived
vectors, then restores the exact assembled pose before master/GLB export.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

V3 = Path(__file__).resolve().parents[1]
CONTRACT = V3 / "assembly" / "assembly_contract_a1.json"
RENDERS = V3 / "renders"
EXPORTS = V3 / "exports"
BLEND = V3 / "rain_core_v3_assembly1.blend"
GLB = EXPORTS / "rain_core_v3_assembly1.glb"
ROOT = "RC_V3_ASSEMBLY_1"
sys.path.insert(0, str(Path(__file__).resolve().parent))
import rain_core_v3_phase01 as p01
import rain_core_v3_complete as complete


def clean_scene():
    for item in list(bpy.data.objects):
        bpy.data.objects.remove(item, do_unlink=True)
    for item in list(bpy.data.collections):
        if item.users == 0:
            bpy.data.collections.remove(item)


def collection(name, parent):
    col = bpy.data.collections.new(name)
    parent.children.link(col)
    return col


def material(name, colour, metallic=0.0, roughness=0.45, emission=None):
    return complete.material(name, colour, metallic, roughness, emission=emission)


def style(obj, mat, bevel=0.0):
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    if bevel:
        mod = obj.modifiers.new("EDGE_BREAK", "BEVEL")
        mod.width = bevel
        mod.segments = 2
    return obj


def root_part(name, col, role, mate, joint, explode):
    root = p01.empty(name, col)
    root.empty_display_type = "CIRCLE"
    root["rc_type"] = "part"
    root["role"] = role
    root["mate_interface"] = mate
    root["joint"] = joint
    root["explode_vector"] = tuple(round(x, 5) for x in explode)
    root["assembled_pose"] = "home"
    return root


def cyl(name, col, parent, loc, radius, depth, mat, vertices=64, bevel=0.0):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=loc)
    obj = bpy.context.object
    obj.name = name
    p01.link_only(obj, col)
    obj.parent = parent
    return style(obj, mat, bevel)


def torus(name, col, parent, loc, major, minor, mat):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor, major_segments=72, minor_segments=12, location=loc)
    obj = bpy.context.object
    obj.name = name
    p01.link_only(obj, col)
    obj.parent = parent
    return style(obj, mat)


def cube(name, col, parent, loc, dims, mat, bevel=0.0, angle=0.0):
    bpy.ops.mesh.primitive_cube_add(location=loc)
    obj = bpy.context.object
    obj.name = name
    p01.link_only(obj, col)
    obj.dimensions = dims
    obj.rotation_euler[2] = angle
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.parent = parent
    return style(obj, mat, bevel)


def beam(name, col, parent, a, b, width, depth, mat, bevel=0.0015):
    obj = p01.box(name, col, a, b, width, depth, parent)
    return style(obj, mat, bevel)


def path(name, col, parent, points, radius, mat):
    obj = p01.curve(name, col, points, radius, parent)
    obj.data.materials.append(mat)
    return obj


def radial(angle, distance, z=0.0):
    a = math.radians(angle)
    return Vector((math.cos(a) * distance, math.sin(a) * distance, z))


def tangent(angle, distance):
    a = math.radians(angle)
    return Vector((-math.sin(a) * distance, math.cos(a) * distance, 0.0))


def bolt_circle(parent, col, radius, z, count, mat, prefix, offset=0.0):
    for n in range(count):
        point = radial(offset + n * 360 / count, radius, z)
        cyl(f"{prefix}_{n + 1:02d}", col, parent, point, 0.006, 0.010, mat, 24, 0.0007)


def station_geometry(index, angle, station_col, parts, mats, tool_kind):
    """One repeated mechanical station: saddle, pivot, link, twin rails, slider and service tool."""
    code = f"C{index:02d}"
    r = lambda d, z=0.0: radial(angle, d, z)
    t = lambda d: tangent(angle, d)
    z = 0.100
    yoke = parts[f"PRT_{code}_YOKE"]
    # Two flange ears bolt to the manifold; together they define the clevis.
    for side in (-1, 1):
        start, end = r(0.150, z) + t(side * 0.018), r(0.218, z) + t(side * 0.018)
        beam(f"{code}_YOKE_EAR_{side:+d}", station_col, yoke, start, end, 0.014, 0.022, mats["steel"])
    cube(f"{code}_SADDLE", station_col, yoke, r(0.143, z), (0.036, 0.062, 0.018), mats["graphite"], 0.002, math.radians(angle))
    for side in (-1, 1):
        cyl(f"{code}_SADDLE_BOLT_{side:+d}", station_col, yoke, r(0.142, z + 0.014) + t(side * 0.018), 0.005, 0.012, mats["fastener"], 24)

    pin = parts[f"PRT_{code}_PIVOT_PIN"]
    pivot = r(0.210, z)
    cyl(f"{code}_PIVOT_SHOULDER", station_col, pin, pivot, 0.012, 0.045, mats["fastener"], 48, 0.0008)
    torus(f"{code}_PIVOT_WASHER", station_col, pin, pivot + Vector((0, 0, 0.023)), 0.013, 0.002, mats["amber"])

    link = parts[f"PRT_{code}_LINK"]
    link_a, link_b = r(0.210, z + 0.015), r(0.318, z + 0.015)
    beam(f"{code}_LINK_BAR", station_col, link, link_a, link_b, 0.018, 0.012, mats["steel"], 0.002)
    for point in (link_a, link_b):
        cyl(f"{code}_LINK_BUSH_{'IN' if point == link_a else 'OUT'}", station_col, link, point, 0.014, 0.010, mats["cyan"], 36)

    rail = parts[f"PRT_{code}_RAIL"]
    for side in (-1, 1):
        start, end = r(0.245, z) + t(side * 0.022), r(0.415, z) + t(side * 0.022)
        beam(f"{code}_GUIDE_RAIL_{side:+d}", station_col, rail, start, end, 0.007, 0.011, mats["steel_dim"], 0.001)
    cube(f"{code}_RAIL_BRIDGE", station_col, rail, r(0.244, z), (0.020, 0.070, 0.016), mats["graphite"], 0.002, math.radians(angle))
    cube(f"{code}_RAIL_STOP", station_col, rail, r(0.420, z), (0.012, 0.072, 0.016), mats["amber"], 0.001, math.radians(angle))

    carriage = parts[f"PRT_{code}_CARRIAGE"]
    cube(f"{code}_CARRIAGE_BLOCK", station_col, carriage, r(0.325, z), (0.032, 0.080, 0.026), mats["cyan"], 0.003, math.radians(angle))
    cyl(f"{code}_CARRIAGE_PIN", station_col, carriage, r(0.318, z + 0.018), 0.010, 0.012, mats["fastener"], 32)
    for side in (-1, 1):
        cube(f"{code}_SHOE_{side:+d}", station_col, carriage, r(0.325, z) + t(side * 0.025), (0.034, 0.012, 0.020), mats["steel"], 0.001, math.radians(angle))

    tool = parts[f"PRT_{code}_TOOL"]
    face = r(0.462, z)
    cube(f"{code}_BAYONET_BASE", station_col, tool, r(0.438, z), (0.025, 0.078, 0.028), mats["graphite"], 0.003, math.radians(angle))
    if tool_kind == "capture":
        bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=0.037, radius2=0.016, depth=0.052, location=face)
        obj = bpy.context.object; obj.name = f"{code}_CAPTURE_FUNNEL"; p01.link_only(obj, station_col); obj.parent = tool; style(obj, mats["glass"], 0.001)
    elif tool_kind == "filter":
        for shift in (-0.012, 0.0, 0.012):
            torus(f"{code}_FILTER_RING_{shift:+.3f}", station_col, tool, face + Vector((0, 0, shift)), 0.026, 0.0025, mats["steel"])
    elif tool_kind == "meter":
        cyl(f"{code}_METER_BODY", station_col, tool, face, 0.027, 0.050, mats["glass"], 48, 0.001)
        torus(f"{code}_METER_SCALE", station_col, tool, face + Vector((0, 0, 0.026)), 0.027, 0.002, mats["amber"])
    else:
        path(f"{code}_OUTPUT_NOZZLE", station_col, tool, [face, r(0.500, z + 0.018), r(0.526, z - 0.004)], 0.010, mats["amber"])
    cyl(f"{code}_BAYONET_LOCK", station_col, tool, r(0.438, z + 0.020), 0.005, 0.012, mats["fastener"], 24)

    conduit = parts[f"PRT_{code}_CONDUIT"]
    points = [r(0.095, 0.086), r(0.170, 0.094) + t(0.015), r(0.305, 0.105) - t(0.012), r(0.435, 0.108)]
    path(f"{code}_ROUTE", station_col, conduit, points, 0.0042, mats["route"])
    for n, point in enumerate((points[1], points[2]), 1):
        torus(f"{code}_ROUTE_CLAMP_{n}", station_col, conduit, point, 0.009, 0.002, mats["fastener"])
    cyl(f"{code}_KEYED_CONNECTOR", station_col, conduit, points[-1], 0.007, 0.016, mats["amber"], 24)


def build():
    clean_scene()
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    root_col = bpy.data.collections.new(ROOT)
    bpy.context.scene.collection.children.link(root_col)
    cols = {name: collection(name, root_col) for name in ("00_GROUND", "01_DRIVE", "02_MANIFOLD", "03_CHANNELS", "04_BOUNDARY", "09_PRESENTATION")}
    mats = {
        "graphite": material("A1_GRAPHITE", (0.008, 0.026, 0.034), 0.72, 0.28),
        "steel": material("A1_STEEL", (0.18, 0.34, 0.40), 0.84, 0.20),
        "steel_dim": material("A1_STEEL_DIM", (0.040, 0.115, 0.145), 0.70, 0.32),
        "fastener": material("A1_FASTENER", (0.10, 0.18, 0.21), 0.92, 0.15),
        "cyan": material("A1_CYAN", (0.07, 0.64, 0.76), 0.18, 0.24, emission=(0.005, 0.12, 0.16)),
        "amber": material("A1_AMBER", (0.92, 0.32, 0.06), 0.14, 0.27, emission=(0.16, 0.025, 0.002)),
        "route": material("A1_ROUTE", (0.13, 0.88, 0.92), 0.05, 0.22, emission=(0.015, 0.22, 0.28)),
        "glass": material("A1_GLASS", (0.12, 0.48, 0.52), 0.08, 0.15, emission=(0.008, 0.055, 0.065))
    }
    entries = {part: assembly["role"] for assembly in contract["subassemblies"] for part in assembly["parts"]}
    vectors = {
        "PRT_G02_FRONT_HOUSING": (0, 0, .115), "PRT_G03_SERVICE_COVER": (0, 0, .160), "PRT_G04_FASTENER_RING": (0, 0, .135),
        "PRT_D01_REAR_BEARING": (0, 0, -.055), "PRT_D02_FRONT_BEARING": (0, 0, .080), "PRT_D03_MAIN_SHAFT": (0, 0, .205), "PRT_D04_ROTOR": (0, 0, .155), "PRT_D05_LOCKNUT": (0, 0, .110),
        "PRT_M01_MANIFOLD": (0, 0, .235), "PRT_M02_DOWEL_PAIR": (0, 0, .120), "PRT_M03_BOLT_CIRCLE": (0, 0, .145), "PRT_M04_ROUTE_GROMMET": (0, 0, .095),
        "PRT_B01_GUARD_RING": (0, 0, .170), "PRT_B02_STANDOFF_SET": (0, 0, .120), "PRT_B03_DRAIN_SPOUT": (0, 0, .125)
    }
    parts = {}
    for name, role in entries.items():
        if name == "PRT_G01_BASE_PLATE":
            vector, joint, mate = (0, 0, 0), "GROUNDED", "WORLD"
        elif "PIVOT_PIN" in name:
            vector, joint, mate = (0, 0, .105), "revolute retention", "IF07_PIVOT"
        elif "LINK" in name:
            vector, joint, mate = (0, 0, .072), "revolute link", "IF07_PIVOT"
        elif "RAIL" in name:
            vector, joint, mate = (0, 0, .112), "fixed rail saddle", "IF06_STATION"
        elif "CARRIAGE" in name:
            vector, joint, mate = (0, 0, .095), "slider", "IF08_SLIDER"
        elif "TOOL" in name:
            channel = int(name[5:7]); vector, joint, mate = tuple(radial(45 + (channel - 1) * 90, .150, 0)), "bayonet fixed", "IF09_END_TOOL"
        elif "CONDUIT" in name:
            vector, joint, mate = (0, 0, .070), "clamped route", "IF10_ROUTE"
        elif "YOKE" in name:
            vector, joint, mate = (0, 0, .135), "bolted saddle", "IF06_STATION"
        else:
            vector, joint, mate = vectors.get(name, (0, 0, .090)), "fixed", "IF01_BEARING_REAR"
        parts[name] = root_part(name, root_col, role, mate, joint, vector)

    # Grounded chassis: all other reaction loads resolve into this base.
    base = parts["PRT_G01_BASE_PLATE"]
    cyl("G01_BASE_DISC", cols["00_GROUND"], base, (0, 0, 0), .190, .022, mats["graphite"], 96, .002)
    torus("G01_BASE_RIM", cols["00_GROUND"], base, (0, 0, .013), .166, .006, mats["steel"])
    bolt_circle(base, cols["00_GROUND"], .151, .016, 8, mats["fastener"], "G01_ANCHOR", 22.5)
    housing = parts["PRT_G02_FRONT_HOUSING"]
    cyl("G02_HOUSING", cols["00_GROUND"], housing, (0, 0, .038), .128, .056, mats["steel_dim"], 96, .002)
    torus("G02_SEAL", cols["00_GROUND"], housing, (0, 0, .067), .106, .004, mats["cyan"])
    cover = parts["PRT_G03_SERVICE_COVER"]
    cyl("G03_COVER", cols["00_GROUND"], cover, (0, 0, .074), .118, .014, mats["graphite"], 96, .002)
    fasteners = parts["PRT_G04_FASTENER_RING"]
    bolt_circle(fasteners, cols["00_GROUND"], .096, .083, 6, mats["fastener"], "G04_SERVICE", 30)

    # Two bearing seats, shaft, keyed rotor and locknut give the core a real load path.
    rear = parts["PRT_D01_REAR_BEARING"]; torus("D01_REAR_BEARING", cols["01_DRIVE"], rear, (0, 0, .020), .052, .010, mats["steel"])
    front = parts["PRT_D02_FRONT_BEARING"]; torus("D02_FRONT_BEARING", cols["01_DRIVE"], front, (0, 0, .061), .050, .010, mats["steel"])
    shaft = parts["PRT_D03_MAIN_SHAFT"]; cyl("D03_SHAFT", cols["01_DRIVE"], shaft, (0, 0, .062), .022, .120, mats["fastener"], 72, .001)
    rotor = parts["PRT_D04_ROTOR"]
    cyl("D04_KEYED_HUB", cols["01_DRIVE"], rotor, (0, 0, .087), .046, .026, mats["amber"], 72, .001)
    torus("D04_DRIVE_RING", cols["01_DRIVE"], rotor, (0, 0, .088), .091, .012, mats["steel"])
    for n in range(16):
        point = radial(n * 22.5, .091, .088)
        cube(f"D04_TOOTH_{n:02d}", cols["01_DRIVE"], rotor, point, (.012, .008, .018), mats["steel_dim"], .0008, math.radians(n * 22.5))
    lock = parts["PRT_D05_LOCKNUT"]; cyl("D05_LOCKNUT", cols["01_DRIVE"], lock, (0, 0, .106), .032, .012, mats["fastener"], 48, .001)

    manifold = parts["PRT_M01_MANIFOLD"]
    cyl("M01_FLANGE", cols["02_MANIFOLD"], manifold, (0, 0, .105), .148, .018, mats["graphite"], 96, .002)
    torus("M01_MANIFOLD_RIM", cols["02_MANIFOLD"], manifold, (0, 0, .115), .132, .004, mats["cyan"])
    dowels = parts["PRT_M02_DOWEL_PAIR"]
    for side in (-1, 1): cyl(f"M02_DOWEL_{side:+d}", cols["02_MANIFOLD"], dowels, (side * .065, 0, .117), .005, .024, mats["fastener"], 24)
    mbolts = parts["PRT_M03_BOLT_CIRCLE"]; bolt_circle(mbolts, cols["02_MANIFOLD"], .113, .119, 4, mats["fastener"], "M03_BOLT", 45)
    grommet = parts["PRT_M04_ROUTE_GROMMET"]; torus("M04_GROMMET", cols["02_MANIFOLD"], grommet, (0, 0, .120), .036, .006, mats["route"])

    for number, angle, kind in ((1, 45, "capture"), (2, 135, "filter"), (3, 225, "meter"), (4, 315, "output")):
        station_geometry(number, angle, cols["03_CHANNELS"], parts, mats, kind)

    guard = parts["PRT_B01_GUARD_RING"]
    torus("B01_GUARD", cols["04_BOUNDARY"], guard, (0, 0, .098), .515, .010, mats["steel"])
    standoffs = parts["PRT_B02_STANDOFF_SET"]
    for number, angle in enumerate((45, 135, 225, 315), 1):
        point = radial(angle, .485, .100)
        cyl(f"B02_STANDOFF_{number}", cols["04_BOUNDARY"], standoffs, point, .008, .050, mats["steel_dim"], 32)
        cyl(f"B02_STANDOFF_BOLT_{number}", cols["04_BOUNDARY"], standoffs, point + Vector((0, 0, .028)), .005, .012, mats["fastener"], 24)
    drain = parts["PRT_B03_DRAIN_SPOUT"]
    path("B03_DRAIN", cols["04_BOUNDARY"], drain, [radial(300, .515, .098), radial(300, .560, .080), radial(300, .588, .045)], .012, mats["amber"])

    return root_col, parts


def look_at(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def render(root_col, parts):
    RENDERS.mkdir(parents=True, exist_ok=True)
    EXPORTS.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = scene.render.resolution_y = 1800
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.look = "AgX - Medium High Contrast"
    complete.set_world((0.002, 0.008, 0.012))
    cam_data = bpy.data.cameras.new("CAM_A1_HERO")
    cam = bpy.data.objects.new("CAM_A1_HERO", cam_data)
    root_col.children["09_PRESENTATION"].objects.link(cam)
    cam.location = (0.54, -0.67, 0.70); cam_data.lens = 56; look_at(cam, (0, 0, .075)); scene.camera = cam
    for name, loc, energy, size in (("A1_KEY", (-.45, -.36, .85), 16, .55), ("A1_FILL", (.45, .25, .52), 8, .42), ("A1_RIM", (.10, .45, .72), 12, .35)):
        data = bpy.data.lights.new(name, "AREA"); data.energy = energy; data.shape = "DISK"; data.size = size
        light = bpy.data.objects.new(name, data); root_col.children["09_PRESENTATION"].objects.link(light); light.location = loc; look_at(light, (0, 0, .08))
    scene.render.filepath = str(RENDERS / "assembly1_assembled.png"); bpy.ops.render.render(write_still=True)
    for item in parts.values(): item.location += Vector(item["explode_vector"])
    scene.render.filepath = str(RENDERS / "assembly1_exploded.png"); bpy.ops.render.render(write_still=True)
    for item in parts.values(): item.location -= Vector(item["explode_vector"])
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(GLB), export_format="GLB", export_yup=True, export_extras=True, export_materials="EXPORT")


if __name__ == "__main__":
    assembly, part_index = build()
    render(assembly, part_index)
    print(f"Assembly 1 generated: {BLEND}")
