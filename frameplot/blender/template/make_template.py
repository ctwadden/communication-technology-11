"""Make the FramePlot Film startup.blend. Run:
Blender -b --factory-startup --python make_template.py -- <output startup.blend>"""
import sys
import bpy

out = sys.argv[sys.argv.index("--") + 1]
for ob in list(bpy.data.objects):
    bpy.data.objects.remove(ob, do_unlink=True)
for coll in (bpy.data.meshes, bpy.data.cameras, bpy.data.lights, bpy.data.materials):
    for block in list(coll):
        coll.remove(block)
scene = bpy.context.scene
scene.name = "Film"
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 1.0
scene.render.fps = 24
scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
scene.frame_start, scene.frame_end = 1, 240
keep = {"Layout": "Set design", "Animation": "Characters", "Shading": "Look and light", "Rendering": "Animatic",
        "Modeling": "Modeling"}
bpy.data.batch_remove([w for w in bpy.data.workspaces if w.name not in keep])
for w in list(bpy.data.workspaces):
    w.name = keep[w.name]
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == "VIEW_3D":
            space = area.spaces.active
            space.show_region_ui = True
            space.overlay.show_floor = True
print("WORKSPACES", [w.name for w in bpy.data.workspaces])
bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
