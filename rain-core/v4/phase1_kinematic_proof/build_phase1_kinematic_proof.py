"""Build an original Rain Core V4 Phase 1 kinematic proof.

This script does not import, instance, or derive geometry from the packaged
reference assembly.  It creates a fresh six-fin mechanism where one normalized
drive value controls actuator travel, bus-ring rotation, linkage geometry and
fin positions.
"""

from math import cos, pi, radians, sin, atan2, hypot
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
RENDERS = HERE / "renders"
BLEND = HERE / "RainCore_V4_Phase1_KinematicProof.blend"
GLB = HERE / "rain_core_v4_phase1_kinematic_proof.glb"


def polar(radius, angle):
    return Vector((radius * cos(angle), radius * sin(angle), 0))


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for data in (bpy.data.meshes, bpy.data.curves, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
        # Keep materials only when they are genuinely unreferenced; repeated
        # executions must remain deterministic.
        for item in list(data):
            if item.users == 0:
                data.remove(item)


def material(name, color, metallic=0.0, roughness=0.5):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    return mat


def parent(obj, group):
    obj.parent = group
    return obj


def empty(name, group=None):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    if group:
        parent(obj, group)
    return obj


def bevel(obj, amount=0.08, segments=3):
    mod = obj.modifiers.new("EDGE_SOFTEN", "BEVEL")
    mod.width = amount
    mod.segments = segments
    return obj


def box(name, center, dimensions, mat, group, rotation=0, bevel_amount=0.05):
    bpy.ops.mesh.primitive_cube_add(location=center)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dimensions
    obj.rotation_euler[2] = rotation
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel_amount:
        bevel(obj, bevel_amount)
    obj.data.materials.append(mat)
    parent(obj, group)
    return obj


def cylinder(name, center, radius, depth, mat, group, vertices=32):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=center)
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(mat)
    bevel(obj, min(radius * 0.28, 0.06), 2)
    parent(obj, group)
    return obj


def arc_prism(name, r_inner, r_outer, angle_start, angle_end, depth, mat, group, z=0, steps=32):
    """Original extruded annular segment used for a grounded chassis or bus."""
    angles = [angle_start + (angle_end - angle_start) * index / steps for index in range(steps + 1)]
    front = [(r_outer * cos(angle), r_outer * sin(angle), z + depth / 2) for angle in angles]
    front += [(r_inner * cos(angle), r_inner * sin(angle), z + depth / 2) for angle in reversed(angles)]
    back = [(x, y, z - depth / 2) for x, y, _ in front]
    vertices = front + back
    size = len(front)
    faces = [tuple(range(size)), tuple(range(size, size * 2))]
    for index in range(size):
        next_index = (index + 1) % size
        faces.append((index, next_index, next_index + size, index + size))
    mesh = bpy.data.meshes.new(f"{name}_MESH")
    mesh.from_pydata(vertices, [], faces)
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bevel(obj, 0.055, 2)
    parent(obj, group)
    return obj


def tapered_fin(name, pivot, angle, length, root_width, tip_width, depth, mat, group):
    direction = Vector((cos(angle), sin(angle), 0))
    normal = Vector((-sin(angle), cos(angle), 0))
    root = pivot + direction * 0.04
    tip = root + direction * length
    front = [
        tuple(root + normal * root_width / 2 + Vector((0, 0, depth / 2))),
        tuple(root - normal * root_width / 2 + Vector((0, 0, depth / 2))),
        tuple(tip - normal * tip_width / 2 + Vector((0, 0, depth / 2))),
        tuple(tip + normal * tip_width / 2 + Vector((0, 0, depth / 2))),
    ]
    back = [(x, y, z - depth) for x, y, z in front]
    mesh = bpy.data.meshes.new(f"{name}_MESH")
    mesh.from_pydata(front + back, [], [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)])
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bevel(obj, 0.035, 2)
    parent(obj, group)
    return obj


def bar_between(name, start, end, width, depth, mat, group, z=0.22):
    delta = end - start
    length = hypot(delta.x, delta.y)
    midpoint = (start + end) / 2
    obj = box(name, (midpoint.x, midpoint.y, z), (length, width, depth), mat, group, atan2(delta.y, delta.x), 0.045)
    return obj


def set_origin(obj, value):
    obj["kinematic_role"] = value
    return obj


def build_scene(drive):
    """Build a static, exactly evaluable state for drive in the closed [0, 1] interval."""
    if not 0 <= drive <= 1:
        raise ValueError("drive must be normalized to [0, 1]")
    clear_scene()
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 1200
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.world.color = (0.004, 0.009, 0.016)

    chassis = material("MAT_GROUNDED_CASE", (0.075, 0.12, 0.16), 0.82, 0.28)
    bus_mat = material("MAT_MOVING_BUS", (0.11, 0.38, 0.47), 0.76, 0.24)
    linkage = material("MAT_LINKAGE", (0.46, 0.55, 0.58), 0.7, 0.3)
    fin_mat = material("MAT_RAIN_FIN", (0.31, 0.69, 0.73), 0.48, 0.27)
    datum = material("MAT_DATUM", (0.74, 0.54, 0.23), 0.64, 0.29)
    dark = material("MAT_ACTUATOR", (0.055, 0.075, 0.095), 0.82, 0.25)

    root = empty("RCV4_PHASE1_KINEMATIC_PROOF")
    root["drive_normalized"] = round(drive, 4)
    root["motion_law"] = "drive -> rod travel -> crank -> bus angle -> links -> fin pivots"
    fixed = empty("FIXED_SYSTEM", root)
    drive_group = empty("IDENTITY_DRIVE", root)
    bus_group = empty("SHARED_SYSTEM_BUS", root)
    fins_group = empty("RAIN_FIN_MODULES", root)

    # The grounded case is deliberately broken into three original shell pieces:
    # it reads as an assembly that accommodates the drive rather than a generic
    # decorative full circle.
    arc_prism("CASE_ARC_NORTH", 7.10, 8.00, radians(18), radians(162), 0.50, chassis, fixed)
    arc_prism("CASE_ARC_WEST", 7.10, 8.00, radians(178), radians(286), 0.50, chassis, fixed)
    arc_prism("CASE_ARC_DRIVE_SIDE", 7.10, 8.00, radians(302), radians(372), 0.50, chassis, fixed)
    arc_prism("INNER_GUIDE", 3.00, 3.40, 0, pi * 2, 0.36, chassis, fixed, z=-0.08, steps=72)
    cylinder("CENTER_DATUM", (0, 0, 0.02), 0.92, 0.34, datum, fixed)
    cylinder("CENTER_DATUM_BORE", (0, 0, 0.23), 0.39, 0.38, dark, fixed)

    # Fixed centralizers make the concentric moving path explicit.
    for index, angle in enumerate((radians(46), radians(136), radians(226), radians(316)), 1):
        pos = polar(6.58, angle)
        pad = box(f"CENTRALIZER_{index}", (pos.x, pos.y, 0.33), (0.7, 0.34, 0.36), datum, fixed, angle, 0.06)
        set_origin(pad, "fixed radial bus constraint")

    # Single shared bus.  Its angle is the authoritative distribution variable.
    bus_angle = radians(-20 + 40 * drive)
    bus = arc_prism("UNISON_BUS_RING", 5.83, 6.22, 0, pi * 2, 0.26, bus_mat, bus_group, z=0.20, steps=96)
    bus["bus_angle_radians"] = round(bus_angle, 5)
    bus["kinematic_role"] = "one rotating command bus"

    # One intentionally asymmetric linear identity actuator, then an explicit
    # crank and coupler leading into the bus at the west-side interface.
    body_center = Vector((-9.05, -0.7, 0))
    box("ACTUATOR_BODY", (body_center.x, body_center.y, 0.30), (2.35, 1.25, 0.78), dark, drive_group, 0.0, 0.12)
    box("ACTUATOR_MOUNT", (-7.92, -0.7, 0.26), (0.42, 2.20, 0.62), chassis, drive_group, 0.0, 0.07)
    rod_end = Vector((-7.35 + 0.92 * drive, -0.55, 0))
    bar_between("ACTUATOR_ROD", Vector((-8.62, -0.55, 0)), rod_end, 0.32, 0.26, linkage, drive_group, z=0.33)
    cylinder("ACTUATOR_ROD_PIN", (rod_end.x, rod_end.y, 0.36), 0.23, 0.42, datum, drive_group)
    crank_pivot = Vector((-6.88, -1.62, 0))
    cylinder("DRIVE_CRANK_PIVOT", (crank_pivot.x, crank_pivot.y, 0.34), 0.30, 0.54, datum, drive_group)
    bar_between("DRIVE_CRANK", crank_pivot, rod_end, 0.36, 0.28, linkage, drive_group, z=0.38)
    bus_drive_pin = polar(6.02, pi + bus_angle)
    bar_between("CRANK_TO_BUS_COUPLER", crank_pivot, bus_drive_pin, 0.30, 0.24, linkage, drive_group, z=0.42)
    cylinder("BUS_DRIVE_PIN", (bus_drive_pin.x, bus_drive_pin.y, 0.44), 0.22, 0.46, datum, drive_group)

    # Six original local mechanisms.  They all receive the same bus angle but
    # retain local geometry so the causal route is inspectable at each module.
    base_angles = [radians(18 + index * 60) for index in range(6)]
    for index, base_angle in enumerate(base_angles, 1):
        module = empty(f"RAIN_FIN_MODULE_{index:02d}", fins_group)
        module["shared_drive"] = round(drive, 4)
        module["kinematic_chain"] = "bus lug -> link -> lever -> pivot -> rain fin"
        pivot = polar(4.72, base_angle)
        bus_pin = polar(6.02, base_angle + bus_angle)
        fin_deflection = radians(-19 + 38 * drive)
        blade_angle = base_angle + pi + fin_deflection
        lever_angle = base_angle + radians(28 - 33 * drive)
        lever_tip = pivot + polar(1.23, lever_angle)
        lug = box(f"BUS_LUG_{index:02d}", (bus_pin.x, bus_pin.y, 0.42), (0.52, 0.25, 0.32), bus_mat, module, base_angle + bus_angle, 0.045)
        set_origin(lug, "moving bus attachment")
        bar_between(f"LINK_{index:02d}", bus_pin, lever_tip, 0.23, 0.20, linkage, module, z=0.50)
        cylinder(f"PIN_BUS_{index:02d}", (bus_pin.x, bus_pin.y, 0.52), 0.16, 0.37, datum, module)
        cylinder(f"PIVOT_{index:02d}", (pivot.x, pivot.y, 0.37), 0.29, 0.58, datum, module)
        bar_between(f"LEVER_{index:02d}", pivot, lever_tip, 0.31, 0.27, linkage, module, z=0.47)
        cylinder(f"PIN_LEVER_{index:02d}", (lever_tip.x, lever_tip.y, 0.51), 0.15, 0.35, datum, module)
        fin = tapered_fin(f"RAIN_FIN_{index:02d}", pivot, blade_angle, 1.92, 0.46, 0.24, 0.25, fin_mat, module)
        fin["fin_angle_radians"] = round(blade_angle, 5)

    # A clean front/hero lighting rig for static state inspection.
    for name, loc, energy, size, color in (
        ("KEY", (0, -2, 18), 1550, 7.0, (0.54, 0.83, 1.0)),
        ("FILL", (-11, -4, 7), 980, 5.0, (0.26, 0.54, 0.72)),
        ("RIM", (8, 8, 10), 1200, 4.0, (0.72, 0.92, 1.0)),
    ):
        light_data = bpy.data.lights.new(name, "AREA")
        light_data.energy = energy
        light_data.shape = "DISK"
        light_data.size = size
        light_data.color = color
        light = bpy.data.objects.new(name, light_data)
        bpy.context.collection.objects.link(light)
        light.location = loc
        light.rotation_euler = (0, 0, 0)

    camera_data = bpy.data.cameras.new("REVIEW_CAMERA")
    camera_data.clip_end = 1000
    camera = bpy.data.objects.new("REVIEW_CAMERA", camera_data)
    bpy.context.collection.objects.link(camera)
    scene.camera = camera
    return scene, root, camera


def point_at(camera, target=(0, 0, 0)):
    camera.rotation_euler = (Vector(target) - camera.location).to_track_quat("-Z", "Y").to_euler()


def render(scene, camera, filename, location, target=(0, 0, 0), orthographic=False, scale=19.5):
    camera.data.type = "ORTHO" if orthographic else "PERSP"
    camera.data.ortho_scale = scale
    camera.data.lens = 52
    camera.location = location
    point_at(camera, target)
    scene.render.filepath = str(RENDERS / filename)
    bpy.ops.render.render(write_still=True)


def save_phase1_assets(scene):
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.object.select_all(action="DESELECT")
    for obj in scene.objects:
        if obj.type in {"MESH", "EMPTY"}:
            obj.select_set(True)
    bpy.context.view_layer.objects.active = bpy.data.objects.get("RCV4_PHASE1_KINEMATIC_PROOF")
    bpy.ops.export_scene.gltf(filepath=str(GLB), export_format="GLB", use_selection=True, export_materials="EXPORT")


def main():
    RENDERS.mkdir(parents=True, exist_ok=True)
    scene, root, camera = build_scene(0.50)
    render(scene, camera, "phase1_front_mid.png", (0, 0, 25), orthographic=True, scale=20.5)
    render(scene, camera, "phase1_hero_mid.png", (15, -17, 16), target=(0, 0, 0.2))
    save_phase1_assets(scene)

    scene, root, camera = build_scene(0.00)
    render(scene, camera, "phase1_drive_000.png", (0, 0, 25), orthographic=True, scale=20.5)
    scene, root, camera = build_scene(1.00)
    render(scene, camera, "phase1_drive_100.png", (0, 0, 25), orthographic=True, scale=20.5)


if __name__ == "__main__":
    main()
