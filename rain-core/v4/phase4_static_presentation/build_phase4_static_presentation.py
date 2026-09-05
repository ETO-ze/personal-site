"""Create assembled, working and exploded static presentation assets for V4."""

import importlib.util
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
PHASE3_SOURCE = HERE.parent / "phase3_practice_sectors" / "build_phase3_practice_sectors.py"
RENDERS = HERE / "renders"
BLEND = HERE / "RainCore_V4_Phase4_ExplodedPresentation.blend"
GLB = HERE / "rain_core_v4_phase4_exploded_presentation.glb"

spec = importlib.util.spec_from_file_location("rain_core_phase3", PHASE3_SOURCE)
phase3 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(phase3)
phase1 = phase3.phase1


def add_text_label(name, text, location, size, mat, group):
    curve = bpy.data.curves.new(f"{name}_FONT", type="FONT")
    curve.body = text
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.size = size
    curve.extrude = 0.012
    curve.bevel_depth = 0.004
    obj = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    obj.data.materials.append(mat)
    phase1.parent(obj, group)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.convert(target="MESH")
    obj.select_set(False)
    return obj


def add_callout(name, label, label_xy, target_xy, material, group):
    # Leaders and labels deliberately terminate at named subassemblies; these
    # are documentation marks, not ambient HUD decoration.
    phase1.bar_between(f"{name}_LEADER", Vector((label_xy[0], label_xy[1], 0)), Vector((target_xy[0], target_xy[1], 0)), 0.045, 0.045, material, group, z=4.95)
    add_text_label(f"{name}_LABEL", label, (label_xy[0], label_xy[1], 5.03), 0.34, material, group)


def build_exploded(drive=0.50):
    scene, root, camera = phase3.build_practice_sectors(drive)
    root.name = "RCV4_PHASE4_EXPLODED_PRESENTATION"
    root["presentation_state"] = "subassembly exploded review"

    # Each displacement happens to a complete subassembly.  The exploded view
    # therefore describes assembly order instead of pushing arbitrary meshes.
    bpy.data.objects["FIXED_SYSTEM"].location.z = 0.00
    bpy.data.objects["IDENTITY_DRIVE"].location.z = 0.85
    bpy.data.objects["SHARED_SYSTEM_BUS"].location.z = 1.50
    bpy.data.objects["RAIN_FIN_MODULES_24"].location.z = 2.42
    bpy.data.objects["PRACTICE_SERVICE_SECTORS"].location.z = 3.35

    annotation = phase1.empty("ASSEMBLY_DOCUMENTATION", root)
    annotation["purpose"] = "meaningful leaders for static exploded review"
    ink = phase1.material("MAT_ANNOTATION", (0.81, 0.88, 0.91), 0.15, 0.32)
    gold = bpy.data.materials["MAT_DATUM"]
    add_callout("CALLOUT_01", "01  IDENTITY DRIVE", (-10.6, -4.9), (-7.5, -0.9), ink, annotation)
    add_callout("CALLOUT_02", "02  SHARED BUS", (0.0, 10.1), (0.0, 5.95), ink, annotation)
    add_callout("CALLOUT_03", "03  RAIN FIN ARRAY ×24", (10.5, 2.5), (4.3, 2.4), ink, annotation)
    add_callout("CALLOUT_04", "P01  TOOLS / OPEN", (8.8, 7.9), (6.0, 6.0), gold, annotation)
    add_callout("CALLOUT_05", "P02  RESEARCH / QUIET", (-8.9, 7.5), (-5.5, 6.1), gold, annotation)
    add_callout("CALLOUT_06", "P03  UI / OPEN", (-9.8, -6.7), (-5.6, -4.9), gold, annotation)
    add_callout("CALLOUT_07", "P04  DEPLOY / PRIVATE", (9.9, -6.6), (5.5, -5.1), gold, annotation)
    return scene, root, camera


def render(scene, camera, filename, location, target=(0, 0, 0), orthographic=False, scale=23.5, percentage=75):
    camera.data.type = "ORTHO" if orthographic else "PERSP"
    camera.data.ortho_scale = scale
    camera.data.lens = 55
    camera.location = location
    phase1.point_at(camera, target)
    scene.render.resolution_percentage = percentage
    scene.render.filepath = str(RENDERS / filename)
    bpy.ops.render.render(write_still=True)
    scene.render.resolution_percentage = 100


def export_assets(scene):
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.object.select_all(action="DESELECT")
    for obj in scene.objects:
        if obj.type in {"MESH", "EMPTY"}:
            obj.select_set(True)
    bpy.context.view_layer.objects.active = bpy.data.objects["RCV4_PHASE4_EXPLODED_PRESENTATION"]
    bpy.ops.export_scene.gltf(filepath=str(GLB), export_format="GLB", use_selection=True, export_materials="EXPORT")


def main():
    RENDERS.mkdir(parents=True, exist_ok=True)
    # Working endpoints are generated from the same Phase 3 source, without
    # annotations or changed topology.
    scene, root, camera = phase3.build_practice_sectors(0.00)
    render(scene, camera, "phase4_working_drive_000.png", (16, -18, 16), target=(0, 0, 0.25))
    scene, root, camera = phase3.build_practice_sectors(1.00)
    render(scene, camera, "phase4_working_drive_100.png", (16, -18, 16), target=(0, 0, 0.25))

    scene, root, camera = phase3.build_practice_sectors(0.50)
    render(scene, camera, "phase4_assembled_hero.png", (16, -18, 16), target=(0, 0, 0.25))

    scene, root, camera = build_exploded(0.50)
    render(scene, camera, "phase4_exploded_hero.png", (17, -19, 21), target=(0, 0, 1.7), scale=24.8)
    render(scene, camera, "phase4_exploded_front.png", (0, 0, 30), target=(0, 0, 1.7), orthographic=True, scale=24.8)
    export_assets(scene)


if __name__ == "__main__":
    main()
