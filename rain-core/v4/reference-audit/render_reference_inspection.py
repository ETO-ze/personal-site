"""Read-only rendering pass for the packaged annular-mechanism reference."""

from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
PACK = HERE.parents[3] / ".codex-finalreference-review" / "DuskRain_RainCore_FinalReference_Codex_Pack" / "reference_model"
GLB = PACK / "Annular_Unison_GuideVane_Reference.glb"
OUT = HERE / "renders"


def clear():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)


def point_at(obj, target=(0, 0, 0)):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def visible_only(names):
    for obj in bpy.context.scene.objects:
        obj.hide_render = obj.type == "MESH" and obj.name not in names


def render(scene, camera, filename, names, location, target=(0, 0, 0), orthographic=False, scale=950):
    visible_only(names)
    camera.data.type = "ORTHO" if orthographic else "PERSP"
    camera.data.ortho_scale = scale
    camera.data.lens = 52
    camera.location = location
    point_at(camera, target)
    scene.render.filepath = str(OUT / filename)
    bpy.ops.render.render(write_still=True)


def main():
    clear(); OUT.mkdir(parents=True, exist_ok=True)
    bpy.ops.import_scene.gltf(filepath=str(GLB))
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    # Reference files use near-black source materials.  A neutral single
    # inspection colour exposes the relationships without stylistically
    # re-skinning or altering the source geometry.
    scene.display.shading.color_type = "SINGLE"
    scene.display.shading.single_color = (0.32, 0.52, 0.66)
    scene.display.shading.background_type = "WORLD"
    scene.display.shading.background_color = (0.015, 0.024, 0.030)
    scene.render.resolution_x = scene.render.resolution_y = 1600
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.world.color = (0.004, 0.008, 0.012)
    camera = bpy.data.cameras.new("AUDIT_CAMERA")
    camera.clip_end = 5000
    cam_obj = bpy.data.objects.new("AUDIT_CAMERA", camera)
    scene.collection.objects.link(cam_obj); scene.camera = cam_obj
    for name, location, energy, size in (("AUDIT_KEY", (-520, -460, 760), 1700, 420), ("AUDIT_FILL", (460, 360, 480), 900, 340), ("AUDIT_RIM", (0, 580, 620), 1100, 280)):
        light = bpy.data.lights.new(name, "AREA"); light.energy = energy; light.shape = "DISK"; light.size = size
        obj = bpy.data.objects.new(name, light); scene.collection.objects.link(obj); obj.location = location; point_at(obj)
    all_parts = {obj.name for obj in scene.objects if obj.type == "MESH"}
    ring_set = {"FIXED_CASE", "INNER_GUIDE_RING", "UNISON_RING", "UNISON_RING_TABS", "CENTRALIZER_1", "CENTRALIZER_2", "CENTRALIZER_3", "CENTRALIZER_4", "ACTUATOR_BODY", "ACTUATOR_MOUNT", "ACTUATOR_ROD", "ACTUATOR_ROD_PIN_OUTER", "ACTUATOR_ROD_PIN_RING", "DRIVE_CRANK", "CENTER_DATUM_HUB"}
    vane_set = {"VANE_ASSEMBLY_00"}
    # The imported reference is annular in the global XY plane; review it
    # normal to that plane first, then from a shallow elevated perspective.
    render(scene, cam_obj, "01_front_orthographic.png", all_parts, (0, 0, 1250), orthographic=True, scale=980)
    render(scene, cam_obj, "02_hero_perspective.png", all_parts, (880, -880, 780), orthographic=False)
    render(scene, cam_obj, "03_unison_ring_isolated.png", ring_set, (0, 0, 1120), orthographic=True, scale=900)
    render(scene, cam_obj, "04_vane_linkage_isolated.png", vane_set, (302, 14, 700), target=(302, 14, 17), orthographic=True, scale=240)


if __name__ == "__main__":
    main()
