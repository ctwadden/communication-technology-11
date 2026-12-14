"""FramePlot for Blender: a sidebar panel (N › FramePlot) that links a FramePlot film folder to Blender."""
bl_info = {
    "name": "FramePlot",
    "author": "Frameplot Studio",
    "version": (0, 3, 2),
    "blender": (4, 2, 0),
    "location": "3D Viewport › Sidebar (N) › FramePlot",
    "description": "Build a FramePlot scene in Blender, send the set back, render an animatic, bring phone takes in",
    "category": "Import-Export",
}

import textwrap

import bpy
from bpy.app.handlers import persistent
from bpy.props import BoolProperty, EnumProperty, PointerProperty, StringProperty
from bpy_extras.io_utils import ImportHelper

from . import core

_scene_items = []


def scene_items(self, context):
    _scene_items.clear()
    try:
        project = core.load_project(self.project_file)
        _scene_items.extend((str(i), core.scene_name(project, i), "") for i in range(len(project["scenes"])))
    except Exception:
        pass
    if not _scene_items:
        _scene_items.append(("0", "Choose a project file first", ""))
    return _scene_items


class FramePlotSettings(bpy.types.PropertyGroup):
    folder: StringProperty(name="Film folder", subtype="DIR_PATH",
                           description="The film's folder, e.g. Google Drive › FramePlot › My film")
    project_file: StringProperty(name="Project", subtype="FILE_PATH",
                                 description="The FramePlot project you downloaded (.frameplot.json)")
    scene: EnumProperty(name="Scene", items=scene_items, description="Which scene to build")
    engine: EnumProperty(name="Look", default="BLENDER_WORKBENCH", items=[
        ("BLENDER_WORKBENCH", "Quick (shapes)", "Fast grey-shaded animatic"),
        ("BLENDER_EEVEE", "Lit (EEVEE)", "Slower, uses the scene's lights"),
    ])
    show_script: BoolProperty(name="Script under the picture", default=True,
                              description="Add a bar under the animatic with the shot, the beat happening now and a "
                                          "clock. Turn off for a clean picture")


def settings(context):
    return context.scene.frameplot


class FRAMEPLOT_OT_setup(bpy.types.Operator):
    bl_idname = "frameplot.setup_folder"
    bl_label = "Set up film folder"
    bl_description = "Make the models, previs, footage, sound, plugins and exports folders"

    def execute(self, context):
        st = settings(context)
        try:
            made = core.setup_folder(st.folder)
        except ValueError as err:
            self.report({"ERROR"}, str(err))
            return {"CANCELLED"}
        found = core.find_project(st.folder)
        if found and not st.project_file:
            st.project_file = str(found)
        self.report({"INFO"}, "Made: " + ", ".join(made) if made else "Film folder is ready.")
        return {"FINISHED"}


class FRAMEPLOT_OT_find(bpy.types.Operator):
    bl_idname = "frameplot.find_project"
    bl_label = "Use newest project in folder"
    bl_description = "Pick the newest .frameplot.json in the film folder"

    def execute(self, context):
        st = settings(context)
        found = core.find_project(st.folder)
        if not found:
            self.report({"ERROR"}, "No .frameplot.json in the film folder. Download your project from FramePlot into it.")
            return {"CANCELLED"}
        st.project_file = str(found)
        self.report({"INFO"}, "Using " + found.name)
        return {"FINISHED"}


class FRAMEPLOT_OT_build(bpy.types.Operator):
    bl_idname = "frameplot.build_scene"
    bl_label = "Build scene"
    bl_description = "Make stand-ins, a camera for each shot, lights and the shot timeline. Rebuilding replaces the last build of this scene"

    def execute(self, context):
        st = settings(context)
        try:
            project = core.load_project(st.project_file)
            info = core.build_scene(project, int(st.scene))
        except (ValueError, IndexError, OSError) as err:
            self.report({"ERROR"}, str(err))
            return {"CANCELLED"}
        extra = " Hid Blender's starter " + ", ".join(n.lower() for n in info["hidden"]) + " (Alt+H shows them)." if info.get("hidden") else ""
        self.report({"INFO"}, f"Built {info['shots']} shots, {info['objects']} set items, {info['lights']} lights · {info['seconds']} s." + extra)
        return {"FINISHED"}


class FRAMEPLOT_OT_location(bpy.types.Operator, ImportHelper):
    bl_idname = "frameplot.add_location"
    bl_label = "Add location model"
    bl_description = "Bring a set or location model in from the models folder (.glb, .fbx, .obj, .usdz, .blend)"
    filter_glob: StringProperty(default="*.glb;*.gltf;*.fbx;*.obj;*.usd;*.usda;*.usdc;*.usdz;*.blend", options={"HIDDEN"})

    def invoke(self, context, event):
        folder = bpy.path.abspath(settings(context).folder)
        if folder:
            self.filepath = folder.rstrip("/\\") + "/models/"
        return super().invoke(context, event)

    def execute(self, context):
        try:
            n = core.add_location(self.filepath)
        except (ValueError, RuntimeError) as err:
            self.report({"ERROR"}, str(err))
            return {"CANCELLED"}
        self.report({"INFO"}, f"Added {n} objects. Move the model so the floor lines up with the stand-ins.")
        return {"FINISHED"}


class FRAMEPLOT_OT_send(bpy.types.Operator):
    bl_idname = "frameplot.send_set"
    bl_label = "Send set to FramePlot"
    bl_description = "Save the set as .glb and a layout .json in the models folder. In FramePlot use Import Blender layout"

    def execute(self, context):
        st = settings(context)
        name = context.scene.get("frameplot_scene") or bpy.path.display_name_from_filepath(bpy.data.filepath) or "set"
        try:
            layout, glb, result = core.send_set(st.folder, name)
        except (ValueError, RuntimeError) as err:
            self.report({"ERROR"}, str(err))
            return {"CANCELLED"}
        self.report({"INFO"}, f"Saved {layout.name} and {glb.name}: {len(result['cameras'])} cameras, {len(result['lights'])} lights, {len(result['objects'])} objects")
        return {"FINISHED"}


class FRAMEPLOT_OT_animatic(bpy.types.Operator):
    bl_idname = "frameplot.render_animatic"
    bl_label = "Render animatic"
    bl_description = "Play every shot in order through its camera, with the script line on screen, saved to previs"

    def execute(self, context):
        st = settings(context)
        try:
            out, sheet = core.prepare_animatic(st.folder, st.engine, script=st.show_script)
        except ValueError as err:
            self.report({"ERROR"}, str(err))
            return {"CANCELLED"}
        bpy.ops.render.render("INVOKE_DEFAULT", animation=True, scene=sheet.name)
        self.report({"INFO"}, "Rendering to " + out.name)
        return {"FINISHED"}


class FRAMEPLOT_OT_jetset(bpy.types.Operator):
    bl_idname = "frameplot.send_to_jetset"
    bl_label = "Send set to Jetset"
    bl_description = ("Save the set as a phone-ready USDZ in models, with a floor marker (scene locator) at every "
                      "FramePlot camera spot, for Lightcraft Jetset's AR view")
    include_cast: bpy.props.BoolProperty(name="Include stand-in actors", default=True,
                                         description="Show the actor figures in AR, so the crew sees the blocking")

    def execute(self, context):
        st = settings(context)
        name = context.scene.get("frameplot_scene") or context.scene.name
        try:
            r = core.send_to_jetset(st.folder, str(name), self.include_cast)
        except (ValueError, RuntimeError, OSError) as err:
            self.report({"ERROR"}, str(err))
            return {"CANCELLED"}
        msg = f"Saved {r['path'].name} ({r['mb']:.1f} MB, {len(r['locators'])} floor markers)."
        if r["warnings"]:
            self.report({"WARNING"}, msg + " " + "; ".join(r["warnings"]) + ".")
        else:
            self.report({"INFO"}, msg + " Push it to the phone with Autoshot.")
        return {"FINISHED"}


class FRAMEPLOT_OT_phone(bpy.types.Operator, ImportHelper):
    bl_idname = "frameplot.import_phone_take"
    bl_label = "Import phone take"
    bl_description = ("Bring in a tracked phone take (Autoshot's export.json from Jetset): a moving camera "
                      "with the footage behind it")
    filter_glob: StringProperty(default="*.json", options={"HIDDEN"})

    def invoke(self, context, event):
        folder = bpy.path.abspath(settings(context).folder)
        if folder:
            self.filepath = folder.rstrip("/\\") + "/footage/"
        return super().invoke(context, event)

    def execute(self, context):
        try:
            r = core.import_phone_track(self.filepath)
        except (ValueError, OSError) as err:
            self.report({"ERROR"}, str(err))
            return {"CANCELLED"}
        except Exception as err:  # bad JSON and the like
            self.report({"ERROR"}, f"Couldn't read that track: {err}")
            return {"CANCELLED"}
        msg = f"Imported {r['frames']} frames at {r['fps']:g} fps."
        if not r["footage"]:
            msg += " Footage not found, so the camera has no picture behind it."
        self.report({"INFO"}, msg + " Next: select a FramePlot camera and press Line up with shot.")
        return {"FINISHED"}


def _track_origin(obj):
    while obj is not None:
        if obj.get("frameplot_track") and obj.type == "EMPTY":
            return obj
        obj = obj.parent
    return None


class FRAMEPLOT_OT_line_up(bpy.types.Operator):
    bl_idname = "frameplot.line_up_take"
    bl_label = "Line up with shot"
    bl_description = ("Move the phone take so its first frame starts where the active FramePlot camera stands, "
                      "facing the same way. Select the take, then shift-click the FramePlot camera")
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        shot = context.active_object
        origins = {_track_origin(o) for o in context.selected_objects} - {None}
        if shot is None or shot.type != "CAMERA" or _track_origin(shot):
            self.report({"ERROR"}, "Make a FramePlot camera the active object (shift-click it last).")
            return {"CANCELLED"}
        if len(origins) != 1:
            self.report({"ERROR"}, "Select one phone take (its camera or Track origin) as well.")
            return {"CANCELLED"}
        try:
            turn = core.line_up_track(origins.pop(), shot)
        except ValueError as err:
            self.report({"ERROR"}, str(err))
            return {"CANCELLED"}
        self.report({"INFO"}, f"Lined up with {shot.name} (turned {turn:.0f}°). Height and tilt are the phone's own.")
        return {"FINISHED"}


class FRAMEPLOT_PT_panel(bpy.types.Panel):
    bl_label = "FramePlot"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "FramePlot"

    def draw(self, context):
        st = settings(context)
        col = self.layout.column()
        col.label(text="1. Film folder")
        col.prop(st, "folder", text="")
        col.operator("frameplot.setup_folder", icon="FILE_FOLDER")
        col.separator()
        col.label(text="2. FramePlot project")
        col.prop(st, "project_file", text="")
        col.operator("frameplot.find_project", icon="FILE_REFRESH")
        col.prop(st, "scene", text="")
        col.operator("frameplot.build_scene", icon="SCENE_DATA")
        col.separator()
        col.label(text="3. Design the set")
        col.operator("frameplot.add_location", icon="IMPORT")
        col.operator("frameplot.send_set", icon="EXPORT")
        col.operator("frameplot.send_to_jetset", icon="EXPORT")
        col.separator()
        col.label(text="4. See it")
        now = core.now_playing(context.scene)
        box = col.box()
        if now:
            box.label(text=f"{now['shot']} {now['label']} · {now['lens']} mm", icon="VIEW_CAMERA")
            box.label(text=(f"Beat {now['beat']} of {now['beats']}" if now.get("beat") else "No beat linked")
                      + f"  ·  {now['in_shot']:.1f} of {now['shot_secs']:g} s")
            for row in textwrap.wrap(now.get("text") or "", 34)[:4]:
                box.label(text=row)
        elif "frameplot_captions" in context.scene:
            box.label(text="Click Build scene again to see beats here", icon="INFO")
        else:
            box.label(text="Build a scene, then play or scrub", icon="INFO")
        col.prop(st, "engine", text="")
        col.prop(st, "show_script")
        col.operator("frameplot.render_animatic", icon="RENDER_ANIMATION")
        col.separator()
        col.label(text="5. After the shoot")
        col.operator("frameplot.import_phone_take", icon="CAMERA_DATA")
        col.operator("frameplot.line_up_take", icon="SNAP_ON")


@persistent
def _caption(scene, depsgraph=None):
    core.update_caption(scene)
    # keep the "now playing" box in step while the timeline plays or is scrubbed
    for window in getattr(bpy.context.window_manager, "windows", []):
        for area in window.screen.areas:
            if area.type == "VIEW_3D":
                for region in area.regions:
                    if region.type == "UI":
                        region.tag_redraw()


CLASSES = (FramePlotSettings, FRAMEPLOT_OT_setup, FRAMEPLOT_OT_find, FRAMEPLOT_OT_build,
           FRAMEPLOT_OT_location, FRAMEPLOT_OT_send, FRAMEPLOT_OT_animatic, FRAMEPLOT_OT_jetset, FRAMEPLOT_OT_phone,
           FRAMEPLOT_OT_line_up, FRAMEPLOT_PT_panel)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.frameplot = PointerProperty(type=FramePlotSettings)
    bpy.app.handlers.frame_change_pre.append(_caption)


def unregister():
    if _caption in bpy.app.handlers.frame_change_pre:
        bpy.app.handlers.frame_change_pre.remove(_caption)
    del bpy.types.Scene.frameplot
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
