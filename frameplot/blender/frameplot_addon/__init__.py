"""FramePlot for Blender: a sidebar panel (N › FramePlot) that links a FramePlot film folder to Blender."""
bl_info = {
    "name": "FramePlot",
    "author": "Frameplot Studio",
    "version": (0, 4, 1),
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

import sys
import time

from . import core, credits, footage, launch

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


def prefs(context=None):
    addon = (context or bpy.context).preferences.addons.get(__package__)
    return addon.preferences if addon else None


class FramePlotPreferences(bpy.types.AddonPreferences):
    bl_idname = __package__
    films_root: StringProperty(name="Films folder", subtype="DIR_PATH",
                               update=lambda self, context: launch.save_config(films_root=self.films_root),
                               description="Where Open in Blender keeps each film's folder. Empty: Google Drive › "
                                           "My Drive › FramePlot if Drive for desktop is installed, else Documents › FramePlot")

    def draw(self, context):
        col = self.layout.column()
        col.prop(self, "films_root")
        col.label(text="Films go to: " + str(launch.films_root(self.films_root)))
        row = col.row()
        row.label(text="Open in Blender link: " + ("ready" if launch.link_ready() else "not set up"),
                  icon="CHECKMARK" if launch.link_ready() else "ERROR")
        row.operator("frameplot.register_link", icon="URL")


class FRAMEPLOT_OT_register_link(bpy.types.Operator):
    bl_idname = "frameplot.register_link"
    bl_label = "Set up Open in Blender"
    bl_description = ("Let FramePlot's Open in Blender button start this Blender. Windows: for this user only, "
                      "no admin rights. Mac: adds a small FramePlot Link app to your Applications folder")

    def execute(self, context):
        try:
            launch.install_template()
            launch.register_link()
        except Exception as err:
            self.report({"ERROR"}, f"Couldn't set up the link: {err}")
            return {"CANCELLED"}
        self.report({"INFO"}, "Open in Blender is ready. In FramePlot, click Virtual production › Open in Blender.")
        return {"FINISHED"}


class FRAMEPLOT_OT_add_model(bpy.types.Operator, ImportHelper):
    bl_idname = "frameplot.add_model"
    bl_label = "Add model (Sketchfab, Fab…)"
    bl_description = ("Bring in a model you downloaded (.zip, .glb, .gltf, .fbx, .obj, .usdz, .blend). Its credit "
                      "(title, author, licence, link) goes into exports/credits.md automatically")
    filter_glob: StringProperty(default="*.zip;*.glb;*.gltf;*.fbx;*.obj;*.usd;*.usda;*.usdc;*.usdz;*.blend",
                                options={"HIDDEN"})
    use: EnumProperty(name="Use it as", items=[
        ("LOCATION", "Set / location", "The place the scene happens"),
        ("CHARACTER", "Character", "Stands on the selected actor stand-in, at its height, and walks with it"),
        ("PROP", "Prop", "Placed at the 3D cursor"),
    ])
    link: StringProperty(name="Link to the model page",
                         description="Fab and other sites: paste the model's page link. Sketchfab downloads fill this in")
    author: StringProperty(name="Author", description="Who made it, as shown on the model's page")
    license: StringProperty(name="Licence", description="For example CC-BY-4.0 or Fab Standard License")

    def invoke(self, context, event):
        ob = context.active_object
        if ob and ob.name.startswith("Actor · "):
            self.use = "CHARACTER"
        downloads = launch.Path.home() / "Downloads"
        if downloads.is_dir():
            self.filepath = str(downloads) + "/"
        return super().invoke(context, event)

    def draw(self, context):
        col = self.layout.column()
        col.prop(self, "use")
        if self.use == "CHARACTER":
            ob = context.active_object
            col.label(text="On: " + (ob.name if ob and ob.name.startswith("Actor · ") else "select an actor first"),
                      icon="ARMATURE_DATA")
        col.separator()
        col.label(text="Credit (Sketchfab fills this in itself)")
        col.prop(self, "link", text="Link")
        col.prop(self, "author")
        col.prop(self, "license")

    def execute(self, context):
        st = settings(context)
        actor = context.active_object if self.use == "CHARACTER" else None
        if actor is not None and not actor.name.startswith("Actor · "):
            actor = None
        given = {"source": self.link.strip(), "author": self.author.strip(), "license": self.license.strip()}
        try:
            holder, credit = core.add_model(self.filepath, st.folder, self.use, actor, given)
        except (ValueError, RuntimeError, OSError) as err:
            self.report({"ERROR"}, str(err))
            return {"CANCELLED"}
        warn = credits.status(credit)
        if holder.get("frameplot_note"):
            warn = (warn + ". " if warn else "") + holder["frameplot_note"]
        where = "exports/credits.md" if st.folder else "the object only (set the film folder to keep a credits list)"
        if warn:
            self.report({"WARNING"}, f"Added {holder.name}. {warn}. Credit saved in {where}.")
        else:
            self.report({"INFO"}, f"Added {holder.name}. Credit: {credits.line(credit)} Saved in {where}.")
        return {"FINISHED"}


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


class FRAMEPLOT_OT_add_footage(bpy.types.Operator, ImportHelper):
    bl_idname = "frameplot.add_footage"
    bl_label = "Add footage (plate)"
    bl_description = ("Bring a filmed plate into the film folder, ready to track and key: a video, or the first "
                      "frame of a numbered image sequence. Squeezed frames are stretched back to square pixels")
    filter_glob: StringProperty(default="*.mov;*.mp4;*.m4v;*.mkv;*.avi;*.webm;*.mxf;*.png;*.jpg;*.jpeg;*.tif;*.tiff;*.exr",
                                options={"HIDDEN"})
    fps: bpy.props.FloatProperty(name="Frame rate (image sequences)", default=24.0, min=1, max=120,
                                 description="Videos keep their own frame rate")
    squeeze: bpy.props.FloatProperty(name="Pixel aspect (0 = guess)", default=0.0, min=0, max=3,
                                     description="How squeezed the frames are. 0 guesses from the size: "
                                                 "1280×1080 is 1.5, 1440×1080 is 1.33, anything else is square")

    def invoke(self, context, event):
        downloads = launch.Path.home() / "Downloads"
        if downloads.is_dir():
            self.filepath = str(downloads) + "/"
        return super().invoke(context, event)

    def execute(self, context):
        st = settings(context)
        folder = bpy.path.abspath(st.folder) if st.folder else ""
        if not folder:
            self.report({"ERROR"}, "Choose the film folder first (step 1).")
            return {"CANCELLED"}
        context.window_manager.progress_begin(0, 1)
        try:
            info = footage.prepare(self.filepath, folder, fps=self.fps, squeeze=self.squeeze)
        except (ValueError, OSError) as err:
            self.report({"ERROR"}, str(err))
            return {"CANCELLED"}
        finally:
            context.window_manager.progress_end()
        told = footage.apply_to_scene(context.scene, info)
        w, h = info["size"]
        msg = f"Footage ready: {info['count']} frames, {w}×{h}, {info['fps']:g} fps"
        if info["squeeze"] != 1.0:
            msg += f" (un-squeezed from {info['source_size'][0]}×{info['source_size'][1]})"
        msg += ". Set up in " + " and ".join(told) + "." if told else "."
        if info.get("cues_off"):
            msg += " The plan's camera switches are off now: the plate sets the camera."
        self.report({"INFO"}, msg)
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
        if info.get("plate"):
            extra += " The filmed plate keeps the camera, length and size."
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
        col.operator("frameplot.add_footage", icon="FILE_MOVIE")
        col.separator()
        col.label(text="2. FramePlot project")
        col.prop(st, "project_file", text="")
        col.operator("frameplot.find_project", icon="FILE_REFRESH")
        col.prop(st, "scene", text="")
        col.operator("frameplot.build_scene", icon="SCENE_DATA")
        col.separator()
        col.label(text="3. Set and characters")
        col.operator("frameplot.add_model", icon="IMPORT")
        items = credits.load(bpy.path.abspath(st.folder)) if st.folder else []
        if items:
            todo = sum(1 for c in items if credits.needs_fix(c))
            col.label(text=f"Credits: {len(items)} model{'s' if len(items) != 1 else ''}" + (f", {todo} need a fix" if todo else ""),
                      icon="ERROR" if todo else "CHECKMARK")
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


CLASSES = (FramePlotSettings, FramePlotPreferences, FRAMEPLOT_OT_register_link, FRAMEPLOT_OT_add_model, FRAMEPLOT_OT_setup,
           FRAMEPLOT_OT_add_footage, FRAMEPLOT_OT_find, FRAMEPLOT_OT_build,
           FRAMEPLOT_OT_location, FRAMEPLOT_OT_send, FRAMEPLOT_OT_animatic, FRAMEPLOT_OT_jetset, FRAMEPLOT_OT_phone,
           FRAMEPLOT_OT_line_up, FRAMEPLOT_PT_panel)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.frameplot = PointerProperty(type=FramePlotSettings)
    bpy.app.handlers.frame_change_pre.append(_caption)
    bpy.app.handlers.load_post.append(_after_load)
    try:
        launch.install_template()
        if sys.platform == "win32" and not launch.windows_registered():
            launch.windows_register()      # the lab: each student's own Windows account, no admin rights needed
    except Exception as err:
        print("FramePlot: template or link not set up:", err)
    url = launch.link_from_argv()
    if url and not bpy.app.background:
        started = time.time() - 300
        # persistent: Blender loads the template file after add-ons start, and drops ordinary timers then
        bpy.app.timers.register(lambda: _open(url, started), first_interval=1.0, persistent=True)


def _open(url, started):
    try:
        p = prefs()
        return launch.open_film(url, p.films_root if p else "", since=started)
    except Exception as err:
        launch._message(f"Couldn't open the film: {err}")
        return None


@persistent
def _after_load(*args):
    if launch._pending.get("project"):
        bpy.app.timers.register(lambda: launch.finish(), first_interval=.5, persistent=True)


def unregister():
    if _caption in bpy.app.handlers.frame_change_pre:
        bpy.app.handlers.frame_change_pre.remove(_caption)
    if _after_load in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_after_load)
    del bpy.types.Scene.frameplot
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
