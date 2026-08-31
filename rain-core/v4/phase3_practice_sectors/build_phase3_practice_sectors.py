"""Build Rain Core V4 Phase 3: four mechanically distinct Practice sectors.

The source constructs a fresh V4 Phase 2 skeleton, then adds original service
structures.  Sectors are not colored pie slices: their access boundary and
mechanical vocabulary differ by purpose.
"""

import importlib.util
from math import pi, radians
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
PHASE2_SOURCE = HERE.parent / "phase2_full_skeleton" / "build_phase2_full_skeleton.py"
RENDERS = HERE / "renders"
BLEND = HERE / "RainCore_V4_Phase3_PracticeSectors.blend"
GLB = HERE / "rain_core_v4_phase3_practice_sectors.glb"

spec = importlib.util.spec_from_file_location("rain_core_phase2", PHASE2_SOURCE)
phase2 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(phase2)
phase1 = phase2.phase1


def sector_arc(name, r_inner, r_outer, start_deg, end_deg, depth, mat, group, z=0.5):
    return phase1.arc_prism(name, r_inner, r_outer, radians(start_deg), radians(end_deg), depth, mat, group, z=z, steps=max(8, int(abs(end_deg - start_deg) / 2)))


def sector_box(name, radius, angle_deg, dimensions, mat, group, rotation_offset=0, z=0.55):
    pos = phase1.polar(radius, radians(angle_deg))
    return phase1.box(name, (pos.x, pos.y, z), dimensions, mat, group, radians(angle_deg + rotation_offset), 0.055)


def pin(name, radius, angle_deg, mat, group, z=0.72, size=0.16):
    pos = phase1.polar(radius, radians(angle_deg))
    return phase1.cylinder(name, (pos.x, pos.y, z), size, 0.36, mat, group, vertices=20)


def build_practice_sectors(drive):
    scene, root, camera = phase2.build_full_skeleton(drive)
    root.name = "RCV4_PHASE3_PRACTICE_SECTORS"
    fixed = bpy.data.objects["FIXED_SYSTEM"]
    practices = phase1.empty("PRACTICE_SERVICE_SECTORS", root)
    practices["sector_rule"] = "all sectors mount to the fixed casing; none is a spoke"

    chassis = bpy.data.materials["MAT_GROUNDED_CASE"]
    bus_mat = bpy.data.materials["MAT_MOVING_BUS"]
    linkage = bpy.data.materials["MAT_LINKAGE"]
    fin_mat = bpy.data.materials["MAT_RAIN_FIN"]
    datum = bpy.data.materials["MAT_DATUM"]
    dark = bpy.data.materials["MAT_ACTUATOR"]
    tools_mat = phase1.material("MAT_TOOLS_CARTRIDGE", (0.20, 0.48, 0.55), 0.72, 0.25)
    research_mat = phase1.material("MAT_RESEARCH_CALIBRATION", (0.56, 0.40, 0.18), 0.66, 0.31)
    ui_mat = phase1.material("MAT_UI_BRIDGE", (0.39, 0.62, 0.67), 0.54, 0.30)
    deploy_mat = phase1.material("MAT_DEPLOY_INTERLOCK", (0.26, 0.30, 0.38), 0.86, 0.20)

    # P01 / Tools — open rail, removable cartridges, exposed clamps.
    p01 = phase1.empty("P01_TOOLS_OPEN_SERVICE", practices)
    p01["boundary"] = "B01_OPEN"
    p01["mechanical_role"] = "open rail + removable cartridge + clamp"
    sector_arc("P01_MODULAR_SERVICE_RAIL", 8.10, 8.38, 24, 72, 0.26, tools_mat, p01)
    for index, angle in enumerate((32, 45, 58), 1):
        cartridge = sector_box(f"P01_TOOL_CARTRIDGE_{index}", 8.47, angle, (0.62, 1.06, 0.50), tools_mat, p01, rotation_offset=0, z=0.60)
        cartridge["service_action"] = "slide out along exposed rail"
        clamp = sector_box(f"P01_EXPOSED_CLAMP_{index}", 8.08, angle, (0.22, 0.78, 0.44), datum, p01, rotation_offset=0, z=0.63)
        clamp["boundary"] = "open, manually accessible"
        pin(f"P01_CLAMP_PIN_{index}", 8.06, angle, datum, p01, z=0.85, size=0.13)
    # The rails visibly return into the existing fixed case at both ends.
    for suffix, a in (("LEAD", 24), ("TRAIL", 72)):
        sector_box(f"P01_RAIL_RETURN_{suffix}", 8.15, a, (0.34, 0.82, 0.46), chassis, p01, rotation_offset=0, z=0.49)

    # P02 / Research — calibrated ring segment, local datum, measurement stops
    # and a recessed shield.  It is quiet by depth and calibration, not color.
    p02 = phase1.empty("P02_RESEARCH_QUIET_CALIBRATION", practices)
    p02["boundary"] = "B02_QUIET"
    p02["mechanical_role"] = "recessed calibration resolver + local datum + measurement stops"
    sector_arc("P02_RECESSED_CALIBRATION_TRACK", 7.78, 8.00, 108, 154, 0.16, research_mat, p02, z=0.27)
    sector_arc("P02_QUIET_SHIELD", 8.12, 8.52, 112, 150, 0.42, chassis, p02, z=0.52)
    resolver_pos = phase1.polar(8.27, radians(131))
    phase1.cylinder("P02_RESOLVER_DIAL", (resolver_pos.x, resolver_pos.y, 0.78), 0.38, 0.22, research_mat, p02, vertices=36)
    phase1.cylinder("P02_LOCAL_DATUM", (resolver_pos.x, resolver_pos.y, 0.93), 0.13, 0.18, datum, p02, vertices=24)
    for index, angle in enumerate((116, 124, 138, 146), 1):
        stop = sector_box(f"P02_MEASUREMENT_STOP_{index}", 7.92, angle, (0.18, 0.42, 0.38), datum, p02, rotation_offset=0, z=0.60)
        stop["service_action"] = "defines a repeatable calibration index"
    sector_box("P02_DATUM_POINTER", 8.18, 131, (0.18, 0.88, 0.22), linkage, p02, rotation_offset=0, z=0.89)

    # P03 / UI — a thin smooth bridge stays deliberately light and leaves its
    # surrounding frame open; it is a routing/reading zone rather than a shell.
    p03 = phase1.empty("P03_UI_OPEN_BRIDGE", practices)
    p03["boundary"] = "B01_OPEN"
    p03["mechanical_role"] = "lightweight bridge + negative-space access bay"
    sector_arc("P03_SMOOTH_UI_BRIDGE", 7.34, 7.55, 197, 243, 0.18, ui_mat, p03, z=0.56)
    for suffix, angle in (("A", 198), ("B", 242)):
        sector_box(f"P03_BRIDGE_ABUTMENT_{suffix}", 7.48, angle, (0.36, 0.74, 0.40), chassis, p03, rotation_offset=0, z=0.49)
    # Two thin ribs mark the bridge's support while leaving the bay open.
    for index, angle in enumerate((210, 230), 1):
        pos = phase1.polar(7.75, radians(angle))
        anchor = phase1.polar(6.88, radians(angle))
        phase1.bar_between(f"P03_LIGHT_SUPPORT_{index}", pos, anchor, 0.14, 0.18, ui_mat, p03, z=0.51)
    sector_arc("P03_NEGATIVE_SPACE_FRAME", 7.72, 7.86, 204, 236, 0.12, dark, p03, z=0.25)

    # P04 / Deploy — closed double shell, two locking latches and an obvious
    # hard stop.  This is structurally private rather than merely recolored.
    p04 = phase1.empty("P04_DEPLOY_PRIVATE_INTERLOCK", practices)
    p04["boundary"] = "B03_PRIVATE"
    p04["mechanical_role"] = "double shell + interlock latch + hard stop"
    sector_arc("P04_INNER_DEPLOY_SHELL", 7.92, 8.26, 286, 340, 0.38, deploy_mat, p04, z=0.55)
    sector_arc("P04_OUTER_DEPLOY_SHELL", 8.38, 8.82, 291, 335, 0.52, chassis, p04, z=0.64)
    for index, angle in enumerate((296, 330), 1):
        latch = sector_box(f"P04_INTERLOCK_LATCH_{index}", 8.35, angle, (0.38, 0.96, 0.55), deploy_mat, p04, rotation_offset=0, z=0.83)
        latch["boundary"] = "private: positively latched"
        pin(f"P04_LATCH_PIN_{index}", 8.28, angle, datum, p04, z=1.09, size=0.17)
    hard_stop = sector_box("P04_HARD_STOP", 7.74, 312, (0.42, 0.74, 0.64), datum, p04, rotation_offset=0, z=0.71)
    hard_stop["mechanical_role"] = "prevents service shell over-travel"
    sector_box("P04_INTERLOCK_BRIDGE", 8.53, 312, (1.42, 0.25, 0.32), deploy_mat, p04, rotation_offset=90, z=0.94)

    # Preserve semantic map on root for later page/interaction work.
    root["practice_sector_map"] = "P01 tools/open; P02 research/quiet; P03 UI/open; P04 deploy/private"
    return scene, root, camera


def render(scene, camera, filename, location, target=(0, 0, 0), orthographic=False, scale=22.5):
    camera.data.type = "ORTHO" if orthographic else "PERSP"
    camera.data.ortho_scale = scale
    camera.data.lens = 56
    camera.location = location
    phase1.point_at(camera, target)
    scene.render.resolution_percentage = 75
    scene.render.filepath = str(RENDERS / filename)
    bpy.ops.render.render(write_still=True)
    scene.render.resolution_percentage = 100


def export_assets(scene):
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.object.select_all(action="DESELECT")
    for obj in scene.objects:
        if obj.type in {"MESH", "EMPTY"}:
            obj.select_set(True)
    bpy.context.view_layer.objects.active = bpy.data.objects["RCV4_PHASE3_PRACTICE_SECTORS"]
    bpy.ops.export_scene.gltf(filepath=str(GLB), export_format="GLB", use_selection=True, export_materials="EXPORT")


def main():
    RENDERS.mkdir(parents=True, exist_ok=True)
    scene, root, camera = build_practice_sectors(0.50)
    render(scene, camera, "phase3_front_overview.png", (0, 0, 27), orthographic=True)
    render(scene, camera, "phase3_hero_overview.png", (16.5, -18.5, 17.0), target=(0, 0, 0.35))
    render(scene, camera, "phase3_tools_research_detail.png", (-18, 11, 12), target=(-4.4, 5.0, 0.5))
    render(scene, camera, "phase3_ui_deploy_detail.png", (17, -16, 11), target=(4.6, -4.6, 0.5))
    export_assets(scene)


if __name__ == "__main__":
    main()
