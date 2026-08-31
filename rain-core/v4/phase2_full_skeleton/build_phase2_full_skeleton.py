"""Build Rain Core V4 Phase 2: an original 24-module mechanical skeleton.

The Phase 1 generator supplies only generic primitive-building utilities and a
fresh V4 base scene.  This file deletes its six proof modules and builds a new,
denser 24-module assembly.  No packaged reference geometry is imported.
"""

import importlib.util
from math import pi, radians
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
PHASE1_SOURCE = HERE.parent / "phase1_kinematic_proof" / "build_phase1_kinematic_proof.py"
RENDERS = HERE / "renders"
BLEND = HERE / "RainCore_V4_Phase2_FullSkeleton.blend"
GLB = HERE / "rain_core_v4_phase2_full_skeleton.glb"

spec = importlib.util.spec_from_file_location("rain_core_phase1", PHASE1_SOURCE)
phase1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(phase1)


def delete_tree(obj):
    for child in list(obj.children):
        delete_tree(child)
    bpy.data.objects.remove(obj, do_unlink=True)


def apply_grayscale_materials():
    """Temporarily desaturate source materials for a structural-only review."""
    original = []
    for mat in bpy.data.materials:
        if not mat.use_nodes:
            continue
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if not bsdf:
            continue
        color = tuple(bsdf.inputs["Base Color"].default_value)
        value = color[0] * 0.2126 + color[1] * 0.7152 + color[2] * 0.0722
        original.append((mat, color, tuple(mat.diffuse_color)))
        bsdf.inputs["Base Color"].default_value = (value, value, value, color[3])
        mat.diffuse_color = (value, value, value, color[3])
    return original


def restore_materials(original):
    for mat, color, diffuse in original:
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = color
        mat.diffuse_color = diffuse


def build_full_skeleton(drive):
    scene, root, camera = phase1.build_scene(drive)
    root.name = "RCV4_PHASE2_FULL_SKELETON"
    old_modules = bpy.data.objects.get("RAIN_FIN_MODULES")
    if old_modules:
        delete_tree(old_modules)

    fixed = bpy.data.objects["FIXED_SYSTEM"]
    bus_group = bpy.data.objects["SHARED_SYSTEM_BUS"]
    modules_group = phase1.empty("RAIN_FIN_MODULES_24", root)
    controller = phase1.empty("KINEMATIC_CONTROLLER", root)
    controller["drive_normalized"] = round(drive, 4)
    controller["module_count"] = 24
    controller["motion_law"] = "one drive: actuator -> crank -> bus -> 24 links -> 24 pivots -> 24 rain fins"

    chassis = bpy.data.materials["MAT_GROUNDED_CASE"]
    bus_mat = bpy.data.materials["MAT_MOVING_BUS"]
    linkage = bpy.data.materials["MAT_LINKAGE"]
    fin_mat = bpy.data.materials["MAT_RAIN_FIN"]
    datum = bpy.data.materials["MAT_DATUM"]
    dark = bpy.data.materials["MAT_ACTUATOR"]

    # Fixed interfaces: guide rail and a thin fixed mounting rail give each
    # repeat module somewhere credible to bolt into, without becoming noise.
    phase1.arc_prism("FIXED_OUTER_GUIDE_RAIL", 6.53, 6.73, 0, pi * 2, 0.18, chassis, fixed, z=0.07, steps=112)
    phase1.arc_prism("FIXED_PIVOT_MOUNTING_RAIL", 4.84, 5.04, 0, pi * 2, 0.16, dark, fixed, z=0.04, steps=112)
    for angle in (radians(33), radians(123), radians(213), radians(303)):
        stop = phase1.polar(6.72, angle)
        phase1.box("RING_TRAVEL_STOP", (stop.x, stop.y, 0.38), (0.38, 0.68, 0.42), datum, fixed, angle, 0.055)

    # Strengthen the only input with two named ground braces.  These are fixed,
    # not arbitrary tubes: they close the actuator load path into the chassis.
    phase1.bar_between("ACTUATOR_GROUND_BRACE_UPPER", Vector((-8.05, 0.32, 0)), Vector((-7.10, 2.65, 0)), 0.32, 0.32, chassis, fixed, z=0.34)
    phase1.bar_between("ACTUATOR_GROUND_BRACE_LOWER", Vector((-8.05, -1.65, 0)), Vector((-7.15, -3.05, 0)), 0.32, 0.32, chassis, fixed, z=0.34)

    bus_angle = radians(-20 + 40 * drive)
    # Rebuild the moving bus as a two-level original component: the lower ring
    # is the guided track, the upper ring carries distributed lugs.
    old_bus = bpy.data.objects.get("UNISON_BUS_RING")
    if old_bus:
        bpy.data.objects.remove(old_bus, do_unlink=True)
    phase1.arc_prism("UNISON_BUS_RING_LOWER", 5.74, 6.13, 0, pi * 2, 0.20, bus_mat, bus_group, z=0.18, steps=128)
    upper_bus = phase1.arc_prism("UNISON_BUS_RING_UPPER", 5.86, 6.03, 0, pi * 2, 0.17, bus_mat, bus_group, z=0.43, steps=128)
    upper_bus["bus_angle_radians"] = round(bus_angle, 5)
    upper_bus["kinematic_role"] = "single shared moving command bus"

    # The existing drive coupler remains connected to the bus interface.  Add
    # a fixed guide shoe at that interface to articulate why the bus stays on
    # path where the single actuator applies force.
    drive_shoe = phase1.polar(6.47, pi)
    phase1.box("ACTUATOR_INTERFACE_GUIDE_SHOE", (drive_shoe.x, drive_shoe.y, 0.41), (0.42, 0.88, 0.48), dark, fixed, pi / 2, 0.06)

    # Twenty-four real repeated mechanisms: every fin gets a fixed clevis and
    # bushing, a moving bus lug, two pin endpoints, a link, a lever and a fin.
    # Their positions are derived from the same normalized drive value.
    for index in range(24):
        number = index + 1
        base = radians(7.5 + index * 15)
        module = phase1.empty(f"RAIN_FIN_MODULE_{number:02d}", modules_group)
        module["module_index"] = number
        module["shared_drive"] = round(drive, 4)
        module["kinematic_chain"] = "bus lug -> pin -> link -> lever -> pivot -> fin"

        pivot = phase1.polar(4.73, base)
        bus_pin = phase1.polar(5.95, base + bus_angle)
        fin_angle = base + pi + radians(-14 + 28 * drive)
        lever_angle = base + radians(27 - 26 * drive)
        lever_tip = pivot + phase1.polar(1.05, lever_angle)

        # Fixed support stack at the pivot: a tangential clevis plate, then a
        # bushing.  The moving spindle/pin sits visibly on that ground part.
        bracket = phase1.box(f"PIVOT_CLEVIS_{number:02d}", (pivot.x, pivot.y, 0.16), (0.58, 0.30, 0.28), chassis, fixed, base + pi / 2, 0.035)
        bracket["kinematic_role"] = "fixed local spindle support"
        phase1.cylinder(f"PIVOT_BUSHING_{number:02d}", (pivot.x, pivot.y, 0.26), 0.22, 0.22, dark, fixed)

        lug = phase1.box(f"BUS_LUG_{number:02d}", (bus_pin.x, bus_pin.y, 0.55), (0.34, 0.22, 0.30), bus_mat, module, base + bus_angle, 0.035)
        lug["kinematic_role"] = "moving bus-to-link attachment"
        phase1.cylinder(f"PIN_BUS_{number:02d}", (bus_pin.x, bus_pin.y, 0.68), 0.125, 0.34, datum, module, vertices=20)
        phase1.bar_between(f"LINK_{number:02d}", bus_pin, lever_tip, 0.135, 0.16, linkage, module, z=0.66)
        phase1.cylinder(f"PIVOT_{number:02d}", (pivot.x, pivot.y, 0.47), 0.20, 0.50, datum, module, vertices=24)
        phase1.bar_between(f"LEVER_{number:02d}", pivot, lever_tip, 0.20, 0.20, linkage, module, z=0.60)
        phase1.cylinder(f"PIN_LEVER_{number:02d}", (lever_tip.x, lever_tip.y, 0.68), 0.125, 0.32, datum, module, vertices=20)
        fin = phase1.tapered_fin(f"RAIN_FIN_{number:02d}", pivot, fin_angle, 1.58, 0.31, 0.16, 0.20, fin_mat, module)
        fin["fin_angle_radians"] = round(fin_angle, 5)

    return scene, root, camera


def render(scene, camera, filename, location, target=(0, 0, 0), orthographic=False, scale=20.8, grayscale=False, percentage=100):
    original_materials = apply_grayscale_materials() if grayscale else []
    camera.data.type = "ORTHO" if orthographic else "PERSP"
    camera.data.ortho_scale = scale
    camera.data.lens = 52
    camera.location = location
    phase1.point_at(camera, target)
    scene.render.resolution_percentage = percentage
    scene.render.filepath = str(RENDERS / filename)
    bpy.ops.render.render(write_still=True)
    restore_materials(original_materials)
    scene.render.resolution_percentage = 100


def export_assets(scene):
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.object.select_all(action="DESELECT")
    for obj in scene.objects:
        if obj.type in {"MESH", "EMPTY"}:
            obj.select_set(True)
    bpy.context.view_layer.objects.active = bpy.data.objects["RCV4_PHASE2_FULL_SKELETON"]
    bpy.ops.export_scene.gltf(filepath=str(GLB), export_format="GLB", use_selection=True, export_materials="EXPORT")


def main():
    RENDERS.mkdir(parents=True, exist_ok=True)
    scene, root, camera = build_full_skeleton(0.50)
    render(scene, camera, "phase2_front_mid.png", (0, 0, 26), orthographic=True)
    render(scene, camera, "phase2_hero_mid.png", (15.5, -17.5, 16.5), target=(0, 0, 0.25))
    render(scene, camera, "phase2_grayscale_mid.png", (0, 0, 26), orthographic=True, grayscale=True)
    render(scene, camera, "phase2_quarter_scale_mid.png", (0, 0, 26), orthographic=True, percentage=25)
    export_assets(scene)

    scene, root, camera = build_full_skeleton(0.00)
    render(scene, camera, "phase2_drive_000.png", (0, 0, 26), orthographic=True)
    scene, root, camera = build_full_skeleton(1.00)
    render(scene, camera, "phase2_drive_100.png", (0, 0, 26), orthographic=True)


if __name__ == "__main__":
    main()
