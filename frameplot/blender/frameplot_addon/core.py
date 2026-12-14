"""FramePlot ↔ Blender: build a scene, send a set back, render an animatic.

Plan coordinates follow FramePlot: x 0–800 across, y down the page, metres = units × scale / 800.
Blender uses metres with Z up, so plan y is reversed and the plan centre (400, 237.5) sits at the origin.
"""
import json
import math
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

SUBFOLDERS = ("models", "previs", "footage", "sound", "plugins", "exports")
SENSORS = {"Super 35": 24.9, "Full frame": 36.0, "Phone": 6.0}
LENSES = {"Wide": 24, "Full": 35, "Medium": 50, "Close-up": 85,
          "Extreme close-up": 135, "Over the shoulder": 50, "Insert": 100}
SIZES = {"Actor": (1.7, .5, .3), "Door": (2, .9, .1), "Furniture": (.8, 1.2, .6), "Prop": (.3, .3, .3),
         "Chair": (.9, .5, .5), "Tree": (4, 1.5, 1.5), "Car": (1.5, 4.5, 1.8), "House": (6, 8, 8)}
HEIGHTS = {"Floor level": .3, "Desk height": .75, "Eye level": 1.6, "Above eye level": 2.2, "Overhead": 3.2}
TONES = {"Warm": (1.0, .82, .62), "Cool": (.72, .83, 1.0), "Neutral": (1.0, 1.0, 1.0)}
COLOURS = {"Actor": (.09, .38, .35, 1), "Door": (.55, .42, .3, 1), "Furniture": (.62, .55, .45, 1),
           "Prop": (.92, .74, .35, 1), "Chair": (.6, .5, .4, 1), "Tree": (.25, .5, .25, 1),
           "Car": (.45, .5, .6, 1), "House": (.75, .72, .66, 1), "Floor": (.82, .82, .78, 1)}
DEFAULT_SCALE = 800 * 1.7 / 64
FPS = 24
ROOT = "FramePlot"


# ---------- project files ----------

def find_project(folder):
    """Newest *.frameplot.json in the film folder (FramePlot downloads add the date to the name)."""
    folder = Path(bpy.path.abspath(folder or ""))
    if not folder.is_dir():
        return None
    files = sorted(folder.glob("*.frameplot.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    return files[0] if files else None


def load_project(path):
    path = Path(bpy.path.abspath(str(path)))
    if not path.is_file():
        raise ValueError("Choose a FramePlot project file (.frameplot.json).")
    if path.stat().st_size > 50e6:
        raise ValueError("This project file is over 50 MB.")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("format") != "frameplot" or not isinstance(data.get("scenes"), list) or not data["scenes"]:
        raise ValueError("That file isn't a FramePlot project.")
    return data


def scene_name(project, index):
    s = project["scenes"][index]
    return f"S{index + 1} {(s.get('heading') or 'Untitled scene').strip()}"[:60]


def setup_folder(folder):
    folder = Path(bpy.path.abspath(folder or ""))
    if not str(folder) or not folder.is_dir():
        raise ValueError("Choose the film folder first (for example Google Drive › FramePlot › My film).")
    made = []
    for name in SUBFOLDERS:
        p = folder / name
        if not p.exists():
            p.mkdir()
            made.append(name)
    return made


# ---------- helpers ----------

def num(v, default, lo, hi):
    return min(hi, max(lo, v)) if isinstance(v, (int, float)) and math.isfinite(v) else default


def to_world(x, y, scale):
    return ((x - 400) * scale / 800, -(y - 237.5) * scale / 800)


def sensor_width(shot):
    return num(shot.get("sensorWidth"), SENSORS.get(shot.get("sensor"), 24.9), 1, 100)


def beat_text(scene, shot):
    beats = scene.get("beats") or []
    types = scene.get("beatTypes") or []
    parts = []
    for b in shot.get("beats") or []:
        if isinstance(b, int) and 1 <= b <= len(beats):
            text = str(beats[b - 1]).strip()
            kind = types[b - 1] if b - 1 < len(types) else "Action"
            if kind == "Character":
                parts.append(text.upper() + ":")
            elif text:
                parts.append(text)
    line = " ".join(parts)
    return line if len(line) <= 140 else line[:137] + "…"


def material(name, colour):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.diffuse_color = colour
    if hasattr(mat, "use_nodes") and not mat.use_nodes:
        mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF") if mat.node_tree else None
    if bsdf:
        bsdf.inputs["Base Color"].default_value = colour
    return mat


def mesh_object(name, bm, coll, colour):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material("FramePlot " + name.split(" · ")[0], colour))
    ob = bpy.data.objects.new(name, me)
    ob.color = colour
    coll.objects.link(ob)
    return ob


def box_bm(w, d, h):
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * w, v.co.y * d, (v.co.z + .5) * h))
    return bm


def actor_bm(h, w):
    """Capsule body, head and a nose block that shows which way the actor faces (+X)."""
    import bmesh
    bm = bmesh.new()
    r = max(.12, min(w, .5) / 2)
    body = h * .78
    bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=r, radius2=r * .85, depth=body,
                          matrix=__import__("mathutils").Matrix.Translation((0, 0, body / 2)))
    head = max(.1, h * .07)
    bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=head,
                              matrix=__import__("mathutils").Matrix.Translation((0, 0, h - head)))
    nose = bmesh.ops.create_cube(bm, size=1.0)
    for v in nose["verts"]:
        v.co = Vector((v.co.x * .08 + head * 1.05, v.co.y * .05, v.co.z * .05 + h - head))
    return bm


def fresh_collection(project_title, name):
    root = bpy.data.collections.get(ROOT)
    if root is None:
        root = bpy.data.collections.new(ROOT)
        bpy.context.scene.collection.children.link(root)
    old = root.children.get(name)
    if old:
        for child in list(old.children_recursive) + [old]:
            for ob in list(child.objects):
                bpy.data.objects.remove(ob, do_unlink=True)
        for child in list(old.children_recursive):
            bpy.data.collections.remove(child)
        bpy.data.collections.remove(old)
    coll = bpy.data.collections.new(name)
    root.children.link(coll)
    parts = {}
    for part in ("Set", "Cast", "Cameras", "Lights"):
        c = bpy.data.collections.new(f"{part} · {name}")
        coll.children.link(c)
        parts[part] = c
    return coll, parts


# ---------- build ----------

# Blender's File > New > General objects, where Blender puts them.
STARTER = {"Cube": ("MESH", (0, 0, 0)), "Camera": ("CAMERA", (7.3589, -6.9258, 4.9583)), "Light": ("LIGHT", (4.0762, 1.0055, 5.9039))}


def hide_starter_objects(scene):
    """Hide the starter cube, camera and light if they are still where Blender put them.
    They block shots and would be sent to FramePlot and Jetset. Hidden, not deleted: Alt+H brings them back."""
    hidden = []
    for name, (kind, where) in STARTER.items():
        ob = scene.objects.get(name)
        if not ob or ob.type != kind or ob.get("frameplot") or (ob.location - Vector(where)).length > .01:
            continue
        if kind == "MESH" and (len(ob.data.vertices) != 8 or abs(max(ob.dimensions) - 2) > .01):
            continue
        ob.hide_set(True)
        ob.hide_render = True
        hidden.append(name)
    return hidden


def build_scene(project, index):
    """Make stand-ins, a camera per shot, lights and an animatic timeline for one FramePlot scene."""
    s = project["scenes"][index]
    scale = num(project.get("scale"), DEFAULT_SCALE, .1, 10000)
    name = scene_name(project, index)
    # Character models ride on their stand-ins; remember them so a rebuild puts them back.
    riders = [ob for ob in bpy.data.objects if ob.get("frameplot_character_for")]
    coll, parts = fresh_collection(project.get("title", "Film"), name)
    bscene = bpy.context.scene
    starters = hide_starter_objects(bscene)

    # Floor the size of the plan.
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=.5)
    for v in bm.verts:
        v.co = Vector((v.co.x * scale, v.co.y * scale * 460 / 800, 0))
    mesh_object("Floor · " + name, bm, parts["Set"], COLOURS["Floor"])
    # A wide ground just below the plan floor, so level cameras see a horizon instead of black.
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=.5)
    for v in bm.verts:
        v.co = Vector((v.co.x * scale * 12, v.co.y * scale * 12, -.005))
    mesh_object("Ground · " + name, bm, parts["Set"], (.55, .56, .52, 1))
    world = bscene.world or bpy.data.worlds.new("FramePlot sky")
    bscene.world = world
    world.color = (.62, .7, .78)

    actors = {}
    for o in s.get("objects") or []:
        kind = o.get("type") if o.get("type") in SIZES else "Prop"
        d = SIZES[kind]
        h, w, dep = num(o.get("h"), d[0], .01, 100), num(o.get("w"), d[1], .01, 100), num(o.get("d"), d[2], .01, 100)
        label = str(o.get("label") or kind)[:50]
        bm = actor_bm(h, w) if kind == "Actor" else box_bm(w, dep, h)
        ob = mesh_object(f"{kind} · {label}", bm, parts["Cast" if kind == "Actor" else "Set"], COLOURS[kind])
        x, y = to_world(num(o.get("x"), 400, -1e5, 1e5), num(o.get("y"), 237.5, -1e5, 1e5), scale)
        ob.location = (x, y, num(o.get("z"), 0, -100, 100))
        ob.rotation_euler = (0, 0, math.radians(-num(o.get("angle"), 0, -720, 720)))
        ob["frameplot_id"] = str(o.get("id", ""))
        if kind == "Actor":
            actors[ob] = o
            for rider in riders:
                if rider.get("frameplot_character_for") == label:
                    k = rider.scale.copy()
                    rider.parent = ob
                    rider.matrix_parent_inverse.identity()
                    rider.location, rider.rotation_euler, rider.scale = (0, 0, 0), (0, 0, 0), k
                    ob.display_type = "WIRE"
                    ob.hide_render = True

    for i, l in enumerate(s.get("lights") or []):
        label = str(l.get("label") or l.get("role") or "Light")[:50]
        fixture = l.get("fixture", "")
        if fixture == "Window":
            data = bpy.data.lights.new(label, "SUN")
            data.energy = 3
        elif fixture in ("Spotlight", "Fresnel"):
            data = bpy.data.lights.new(label, "SPOT")
            data.spot_size = math.radians(num(l.get("spread"), 40, 10, 90))
            data.energy = 15 * num(l.get("level"), 65, 0, 100)
        else:
            data = bpy.data.lights.new(label, "AREA")
            data.size = 1.0 if fixture in ("Softbox", "Bounce board") else .5
            data.energy = 10 * num(l.get("level"), 65, 0, 100)
        data.color = TONES.get(l.get("tone"), TONES["Neutral"])
        ob = bpy.data.objects.new(f"{l.get('role', 'Light')} · {label}", data)
        parts["Lights"].objects.link(ob)
        x, y = to_world(num(l.get("x"), 400, -1e5, 1e5), num(l.get("y"), 237.5, -1e5, 1e5), scale)
        ob.location = (x, y, HEIGHTS.get(l.get("height"), 2.2))
        ax, ay = to_world(num(l.get("aimX"), 400, -1e5, 1e5), num(l.get("aimY"), 237.5, -1e5, 1e5), scale)
        aim = Vector((ax, ay, 1.2)) - ob.location
        if aim.length > 1e-4:
            ob.rotation_euler = aim.to_track_quat("-Z", "Y").to_euler()

    # Cameras and the animatic timeline: one shot after another, each camera bound to a marker.
    for m in [m for m in bscene.timeline_markers if m.name.startswith("FP ")]:
        bscene.timeline_markers.remove(m)
    bscene.render.fps = FPS
    bscene.render.resolution_x, bscene.render.resolution_y = 1920, 1080
    frame = 1
    captions = []
    timeline = []
    first_cam = None
    for n, sh in enumerate(s.get("shots") or [], start=1):
        label = str(sh.get("label") or f"Shot {n}")[:50]
        framing = sh.get("framing", "Medium")
        data = bpy.data.cameras.new(f"S{n:02d} {label}")
        data.lens = num(sh.get("lens"), LENSES.get(framing, 50), 1, 1000)
        data.sensor_fit = "HORIZONTAL"
        data.sensor_width = sensor_width(sh)
        data.clip_start, data.clip_end = .05, max(200, scale * 4)
        cam = bpy.data.objects.new(f"S{n:02d} · {label}", data)
        parts["Cameras"].objects.link(cam)
        cam["frameplot_id"] = str(sh.get("id", ""))
        a = num(sh.get("angle"), 0, -720, 720)
        tilt = num(sh.get("tilt"), 0, -89.9, 89.9)
        cam.rotation_euler = (math.radians(90 + tilt), 0, math.radians(-a - 90))
        x, y = to_world(num(sh.get("x"), 400, -1e5, 1e5), num(sh.get("y"), 237.5, -1e5, 1e5), scale)
        z = num(sh.get("camH"), 1.5, -100, 100)
        cam.location = (x, y, z)
        length = max(1, round(num(sh.get("seconds"), 4, .5, 600) * FPS))
        if sh.get("movement") == "Moving":
            stops = [sh] + list(sh.get("waypoints") or []) + [{"x": sh.get("endX"), "y": sh.get("endY")}]
            for k, p in enumerate(stops):
                px, py = to_world(num(p.get("x"), 400, -1e5, 1e5), num(p.get("y"), 237.5, -1e5, 1e5), scale)
                cam.location = (px, py, z)
                cam.keyframe_insert("location", frame=frame + round(k * (length - 1) / max(1, len(stops) - 1)))
        marker = bscene.timeline_markers.new(f"FP S{n:02d}", frame=frame)
        marker.camera = cam
        first_cam = first_cam or cam
        captions.append([frame, frame + length - 1,
                         f"S{n:02d} {label} · {framing} {data.lens:g} mm" + (f" — {beat_text(s, sh)}" if beat_text(s, sh) else "")])
        # One timeline piece per beat: a shot's beats share its time evenly, in script order.
        shot_beats = sorted(b for b in (sh.get("beats") or []) if isinstance(b, int) and 1 <= b <= len(s.get("beats") or []))
        pieces = shot_beats or [None]
        for k, b in enumerate(pieces):
            a = frame + round(k * length / len(pieces))
            z_end = frame + round((k + 1) * length / len(pieces)) - 1
            timeline.append({"start": a, "end": z_end, "shot_start": frame, "shot_end": frame + length - 1,
                             "shot": f"S{n:02d}", "label": label, "framing": framing, "lens": round(data.lens),
                             "beat": b, "beats": len(s.get("beats") or []),
                             "text": beat_text(s, {"beats": [b]}) if b else ""})
        # Actors that walk on a beat this shot covers move during this shot.
        for ob, o in actors.items():
            if o.get("route") and o.get("beat") in (sh.get("beats") or []) and "frameplot_walk" not in ob:
                ob["frameplot_walk"] = n
                start = ob.location.copy()
                ob.keyframe_insert("location", frame=frame)
                stops = list(o.get("waypoints") or []) + [{"x": o.get("endX"), "y": o.get("endY")}]
                for k, p in enumerate(stops, start=1):
                    px, py = to_world(num(p.get("x"), 400, -1e5, 1e5), num(p.get("y"), 237.5, -1e5, 1e5), scale)
                    ob.location = (px, py, start.z)
                    ob.keyframe_insert("location", frame=frame + round(k * (length - 1) / len(stops)))
        frame += length

    bscene.frame_start = 1
    bscene.frame_end = max(1, frame - 1)
    bscene.frame_current = 1
    if first_cam:
        bscene.camera = first_cam
    bscene["frameplot_captions"] = json.dumps(captions)
    bscene["frameplot_timeline"] = json.dumps(timeline)
    bscene["frameplot_film"] = str(project.get("title") or "Film")[:60]
    bscene["frameplot_scene"] = name
    return {"objects": len(s.get("objects") or []), "shots": len(captions), "lights": len(s.get("lights") or []),
            "seconds": round((frame - 1) / FPS, 1), "hidden": starters}


def timeline(scene):
    try:
        return json.loads(scene.get("frameplot_timeline", "[]"))
    except ValueError:
        return []


def clock(frames, fps=FPS):
    s = max(0, frames) / fps
    return f"{int(s // 60)}:{s % 60:04.1f}"


def now_playing(scene, frame=None):
    """What's on screen at this frame: the shot, the beat and how far into the shot we are."""
    f = scene.frame_current if frame is None else frame
    for p in timeline(scene):
        if p["start"] <= f <= p["end"]:
            shot_secs = (p["shot_end"] - p["shot_start"] + 1) / FPS
            return {**p, "in_shot": (f - p["shot_start"]) / FPS, "shot_secs": shot_secs,
                    "film": clock(f - scene.frame_start)}
    return None


def update_caption(scene):
    try:
        captions = json.loads(scene.get("frameplot_captions", "[]"))
    except ValueError:
        return
    f = scene.frame_current
    for start, end, text in captions:
        if start <= f <= end:
            scene.render.stamp_note_text = text
            return


# ---------- location models ----------

IMPORTERS = {".glb": "gltf", ".gltf": "gltf", ".fbx": "fbx", ".obj": "obj", ".usd": "usd", ".usda": "usd",
             ".usdc": "usd", ".usdz": "usd", ".blend": "blend"}


def _import_file(path):
    path = Path(bpy.path.abspath(path))
    kind = IMPORTERS.get(path.suffix.lower())
    if not kind or not path.is_file():
        raise ValueError("Choose a .glb, .gltf, .fbx, .obj, .usd/.usdz, .blend model, or a .zip download.")
    before = set(bpy.data.objects)
    if kind == "gltf":
        bpy.ops.import_scene.gltf(filepath=str(path))
    elif kind == "fbx":
        bpy.ops.import_scene.fbx(filepath=str(path))
    elif kind == "obj":
        bpy.ops.wm.obj_import(filepath=str(path))
    elif kind == "usd":
        bpy.ops.wm.usd_import(filepath=str(path))
    else:
        with bpy.data.libraries.load(str(path), link=False) as (src, dst):
            dst.objects = list(src.objects)
        for ob in dst.objects:
            if ob is not None:
                bpy.context.scene.collection.objects.link(ob)
    return [ob for ob in bpy.data.objects if ob not in before]


def _model_collection(name):
    root = bpy.data.collections.get(ROOT) or bpy.data.collections.new(ROOT)
    if ROOT not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(root)
    coll = bpy.data.collections.new(name[:60])
    root.children.link(coll)
    return coll


def _move_to(objects, coll):
    for ob in objects:
        for c in list(ob.users_collection):
            c.objects.unlink(ob)
        coll.objects.link(ob)


def add_location(path):
    new = _import_file(path)
    _move_to(new, _model_collection("Location · " + Path(path).stem[:40]))
    return len(new)


def _world_bounds(objects):
    pts = [ob.matrix_world @ Vector(c) for ob in objects if ob.type == "MESH" for c in ob.bound_box]
    if not pts:
        return None
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def fit_character(holder, actor):
    """Stand the model where the stand-in stands, at the stand-in's height, and let it follow the stand-in's walk."""
    bpy.context.view_layer.update()
    bounds = _world_bounds(holder.children_recursive)
    k = 1.0
    if bounds:
        lo, hi = bounds
        k = (actor.dimensions.z or 1.7) / max(hi.z - lo.z, 1e-4)
        base = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
        for ob in holder.children:          # holder is at the origin, so this moves the model's feet to it
            ob.location = ob.location - base
    holder.parent = actor
    holder.matrix_parent_inverse.identity()
    holder.location = (0, 0, 0)
    holder.rotation_euler = (0, 0, 0)
    holder.scale = (k, k, k)
    actor.display_type = "WIRE"
    actor.hide_render = True
    holder["frameplot_character_for"] = actor.name.split(" · ", 1)[-1]


def add_model(path, folder, use="LOCATION", actor=None, credit_in=None):
    """Bring in a model (file or .zip download), place it, and record its credit. Returns (holder, credit)."""
    from . import credits
    path = Path(bpy.path.abspath(path))
    folder = Path(bpy.path.abspath(folder or "")) if folder else None
    lic = None
    if path.suffix.lower() == ".zip":
        if not folder or not (folder / "models").is_dir():
            raise ValueError("Set up the film folder first, so the download can be unpacked into models.")
        path, lic = credits.unpack(path, folder / "models")
    elif (path.parent / "license.txt").is_file():
        lic = path.parent / "license.txt"
    credit = credits.credit_from_file(path, lic)
    for k, v in (credit_in or {}).items():
        if v:
            credit[k] = v
    if credit.get("source") and not credit.get("site"):
        credit["site"] = credits.site_of(credit["source"])
    new = _import_file(str(path))
    if not new:
        raise ValueError("The file had no objects in it.")
    title = (credit.get("title") or path.stem)[:40]
    word = {"LOCATION": "Location", "PROP": "Prop", "CHARACTER": "Character"}[use]
    coll = _model_collection(f"{word} · {title}")
    _move_to(new, coll)
    holder = bpy.data.objects.new(f"{word} · {title}", None)
    holder.empty_display_type = "PLAIN_AXES"
    coll.objects.link(holder)
    for ob in new:
        if ob.parent is None:
            ob.parent = holder
    if use == "CHARACTER":
        if actor is None:
            raise ValueError("Select an actor stand-in first (an Actor · … object), then add the character.")
        fit_character(holder, actor)
        credit["used_as"] = "character for " + actor.name.split(" · ", 1)[-1]
    elif use == "PROP":
        holder.location = bpy.context.scene.cursor.location
    credit["file"] = path.name
    credit.setdefault("title", path.stem)
    holder["frameplot_credit"] = json.dumps(credit)
    if folder and folder.is_dir():
        credits.add(folder, credit)
    return holder, credit


# ---------- send back to FramePlot ----------

def export_layout(filepath):
    """Same layout format as export_frameplot.py, read by FramePlot's Import Blender layout."""
    scene = bpy.context.scene
    unit = scene.unit_settings.scale_length or 1.0
    # Positions at the first frame: actors on their start marks, cameras where each shot begins.
    keep_frame = scene.frame_current
    scene.frame_set(scene.frame_start)
    try:
        return _export_layout(scene, unit, filepath)
    finally:
        scene.frame_set(keep_frame)


def is_character(ob):
    """True for parts of a character model riding on a stand-in (not set pieces)."""
    while ob is not None:
        if ob.get("frameplot_character_for"):
            return True
        ob = ob.parent
    return False


def _export_layout(scene, unit, filepath):
    graph = bpy.context.evaluated_depsgraph_get()
    result = {"format": "frameplot-blender", "version": 1, "units": "metres", "rotation_units": "radians",
              "cameras": [], "lights": [], "objects": []}
    skipped = []
    for original in scene.objects:
        if not original.visible_get() or original.type in {"EMPTY", "ARMATURE", "LIGHT_PROBE", "SPEAKER", "LATTICE"}:
            continue
        if original.name.startswith(("Floor · ", "Ground · ")) or is_character(original):
            continue
        obj = original.evaluated_get(graph)
        location, rotation, _ = obj.matrix_world.decompose()
        base = {"name": obj.name[:140], "location": [float(v * unit) for v in location],
                "rotation": [float(v) for v in rotation.to_euler("XYZ")]}
        if obj.type == "CAMERA":
            if obj.data.type != "PERSP":
                skipped.append(obj.name)
                continue
            aspect = (scene.render.resolution_x * scene.render.pixel_aspect_x) / max(1, scene.render.resolution_y * scene.render.pixel_aspect_y)
            width = obj.data.sensor_height * aspect if obj.data.sensor_fit == "VERTICAL" else obj.data.sensor_width
            base.update(lens=float(obj.data.lens), sensor_width=float(width), sensor_fit=obj.data.sensor_fit)
            result["cameras"].append(base)
        elif obj.type == "LIGHT":
            base.update(type=obj.data.type, power=float(obj.data.energy), color=[float(v) for v in obj.data.color])
            if obj.data.type == "SPOT":
                base["spot_size"] = math.degrees(obj.data.spot_size)
            result["lights"].append(base)
        else:
            corners = [Vector(v) for v in obj.bound_box]
            centre = sum(corners, Vector()) / len(corners)
            base["location"] = [float(v * unit) for v in obj.matrix_world @ centre]
            base["dimensions"] = [float(min(100, v * unit)) for v in obj.dimensions]
            result["objects"].append(base)
    result["skipped"] = skipped
    found = {}
    for ob in scene.objects:
        if ob.get("frameplot_credit"):
            c = json.loads(ob["frameplot_credit"])
            found[c.get("file") or c.get("source")] = c       # one credit per model, newest wins
    if found:
        result["credits"] = list(found.values())
    Path(filepath).write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf-8")
    return result


def send_set(folder, name):
    folder = Path(bpy.path.abspath(folder or ""))
    models = folder / "models"
    if not models.is_dir():
        raise ValueError("Set up the film folder first (it needs a models folder).")
    safe = "".join(c if c.isalnum() or c in " -_" else "-" for c in name).strip() or "set"
    layout = models / f"{safe}.layout.json"
    glb = models / f"{safe}.glb"
    result = export_layout(layout)
    # The .glb holds the set itself: meshes only, no FramePlot stand-in actors, cameras or lights.
    cast = {ob for c in bpy.data.collections if c.name.startswith("Cast · ") for ob in c.objects}
    for ob in bpy.context.view_layer.objects:
        ob.select_set(ob.type == "MESH" and ob.visible_get() and ob not in cast and not is_character(ob)
                      and not ob.name.startswith(("Floor · ", "Ground · ")))
    # The glTF exporter reads context.active_object, which a background or timer context may not have.
    with bpy.context.temp_override(active_object=bpy.context.view_layer.objects.active):
        bpy.ops.export_scene.gltf(filepath=str(glb), export_format="GLB", use_selection=True,
                                  export_cameras=False, export_lights=False, export_apply=True)
    return layout, glb, result


# ---------- animatic ----------

def set_video_output(render, path):
    settings = render.image_settings
    if hasattr(settings, "media_type"):  # Blender 5
        settings.media_type = "VIDEO"
    else:
        settings.file_format = "FFMPEG"
    render.ffmpeg.format = "MPEG4"
    render.ffmpeg.codec = "H264"
    render.ffmpeg.constant_rate_factor = "MEDIUM"
    render.ffmpeg.audio_codec = "NONE"
    render.filepath = str(path)


def prepare_animatic(folder, engine="BLENDER_WORKBENCH", quick=True, script=True):
    """Set up the animatic. Returns (output path, the layout scene to render)."""
    scene = bpy.context.scene
    if scene.get("frameplot_sheet_of"):
        scene = bpy.data.scenes.get(scene["frameplot_sheet_of"], scene)
    if "frameplot_captions" not in scene:
        raise ValueError("Build a FramePlot scene first.")
    folder = Path(bpy.path.abspath(folder or ""))
    previs = folder / "previs"
    if not previs.is_dir():
        raise ValueError("Set up the film folder first (it needs a previs folder).")
    safe = "".join(c if c.isalnum() or c in " -_" else "-" for c in scene.get("frameplot_scene", "scene")).strip()
    film = "".join(c if c.isalnum() or c in " -_" else "-" for c in scene.get("frameplot_film", "Film")).strip()
    out = previs / f"{film} - {safe} - animatic.mp4"
    r = scene.render
    r.engine = engine
    if engine == "BLENDER_WORKBENCH":
        shading = scene.display.shading
        shading.light = "STUDIO"
        shading.color_type = "TEXTURE"
        shading.show_shadows = True
    r.resolution_percentage = 50 if quick else 100
    r.use_stamp = False          # nothing is printed over the picture
    sheet = animatic_sheet(scene, script)
    sheet.render.resolution_percentage = r.resolution_percentage
    # the picture is rendered at the same size, so the layout must not shrink it a second time
    pic = sheet.sequence_editor.strips["Picture"]
    pic.transform.scale_x = pic.transform.scale_y = 100 / r.resolution_percentage
    set_video_output(sheet.render, out)
    return out, sheet


SHEET_PREFIX = "Animatic · "
BAR = .2   # the script bar under the picture, as a share of the picture's height


def _text(strips, name, text, start, end, channel, x, y, size, colour=(1, 1, 1, 1), anchor="LEFT", wrap=.96):
    t = strips.new_effect(name=name[:60], type="TEXT", channel=channel, frame_start=start, length=max(1, end - start + 1))
    t.text = text
    t.font_size = size
    t.color = colour
    t.location = (x, y)
    t.anchor_x, t.anchor_y = anchor, "TOP"
    if hasattr(t, "alignment_x"):
        t.alignment_x = anchor
    t.wrap_width = wrap
    t.use_shadow = False
    return t


def animatic_sheet(scene, script=True):
    """A second scene that lays out the animatic: the picture on top and, if script is on, a bar under it
    with the shot, the beat happening now and a clock. Nothing covers the picture."""
    name = SHEET_PREFIX + scene.name
    sheet = bpy.data.scenes.get(name) or bpy.data.scenes.new(name)
    sheet["frameplot_sheet_of"] = scene.name
    ed = sheet.sequence_editor_create()
    for s in list(ed.strips):
        ed.strips.remove(s)
    w, h = scene.render.resolution_x, scene.render.resolution_y
    bar = round(h * BAR) if script else 0
    sheet.render.resolution_x, sheet.render.resolution_y = w, h + bar
    sheet.render.fps, sheet.render.fps_base = scene.render.fps, scene.render.fps_base
    sheet.frame_start, sheet.frame_end = scene.frame_start, scene.frame_end
    sheet.render.use_sequencer = True
    sheet.render.use_stamp = False
    pic = ed.strips.new_scene(name="Picture", scene=scene, channel=1, frame_start=scene.frame_start)
    pic.transform.offset_y = bar / 2
    if not script:
        return sheet
    pieces = timeline(scene)
    if not pieces:  # built before the bar existed: one line per shot
        pieces = [{"start": a, "end": b, "shot_start": a, "shot_end": b, "shot": "", "label": t, "framing": "",
                   "lens": 0, "beat": None, "beats": 0, "text": ""}
                  for a, b, t in json.loads(scene.get("frameplot_captions", "[]"))]
    H = h + bar
    top = bar / H                      # the bar runs from 0 (bottom) to top
    small, big = max(10, round(H * .028)), max(12, round(H * .042))
    grey = (.75, .78, .8, 1)
    pad = .015
    shots = {}
    for i, p in enumerate(pieces):
        shots.setdefault(p["shot_start"], p)
        head = f"Beat {p['beat']} of {p['beats']}" if p.get("beat") else "No beat linked"
        line = f"{head}:  {p['text']}" if p.get("text") else head
        _text(ed.strips, f"Beat {i}", line, p["start"], p["end"], 3, pad, top - .36 * top, big)
    for start, p in shots.items():
        framing = p["framing"] if p["framing"].lower() != p["label"].lower() else ""
        about = " · ".join(x for x in (p["shot"], p["label"], framing, f"{p['lens']} mm" if p["lens"] else "") if x)
        _text(ed.strips, f"Shot {p['shot']}", about, start, p["shot_end"], 2, pad, top - .08 * top, small, grey)
        # the clock: whole film time and seconds into this shot, one strip per second
        sec = 0
        f = start
        total = (p["shot_end"] - start + 1) / FPS
        while f <= p["shot_end"]:
            g = min(p["shot_end"], f + round(scene.render.fps) - 1)
            whole = int((f - scene.frame_start) / FPS)
            _text(ed.strips, f"Clock {start}-{sec}",
                  f"{whole // 60}:{whole % 60:02d}  ·  shot second {sec + 1} of {math.ceil(total)}",
                  f, g, 4, 1 - pad, top - .08 * top, small, grey, anchor="RIGHT", wrap=.4)
            sec += 1
            f = g + 1
    return sheet


# ---------- phone camera tracks (Autoshot export.json) ----------
# Field names follow the export.json that Lightcraft's Autoshot writes for Jetset takes. Its layout is
# documented by the GPL AutoshotBlender add-on (exportbase.py). Positions and rotations are already in
# Blender's axes (metres, Z up). This is our own reader; no Autoshot code is copied.

TRACK_ROOT = "Phone takes"  # older builds kept takes here; never shared into take scenes


def _plain(data):
    """Unwrap Autoshot's {"__class__", "__attributes__"} / {"__enum__"} serialisation into plain dicts."""
    if isinstance(data, list):
        return [_plain(v) for v in data]
    if isinstance(data, dict):
        if "__enum__" in data:
            return str(data["__enum__"]).split(".")[-1]
        if "__attributes__" in data:
            return _plain(data["__attributes__"])
        return {k: _plain(v) for k, v in data.items()}
    return data


def read_phone_track(path):
    path = Path(bpy.path.abspath(path))
    if not path.is_file() or path.suffix.lower() != ".json":
        raise ValueError("Choose a camera track .json (Autoshot's export.json).")
    if path.stat().st_size > 200e6:
        raise ValueError("This track file is over 200 MB.")
    data = _plain(json.loads(path.read_text(encoding="utf-8")))
    if not isinstance(data, dict):
        raise ValueError("That file isn't a camera track.")
    cams = data.get("cameras") or ([data["camera"]] if isinstance(data.get("camera"), dict) else [])
    cams = [c for c in cams if isinstance(c, dict) and c.get("camera_frames")]
    if not cams:
        raise ValueError("No camera frames in this file. Is it an Autoshot export.json?")
    cam = cams[0]
    frames = []
    for f in cam["camera_frames"]:
        pose, rot = f.get("pose"), f.get("rotmat")
        if not (isinstance(pose, list) and len(pose) == 3 and isinstance(rot, list) and len(rot) == 3
                and all(isinstance(r, list) and len(r) == 3 for r in rot)):
            raise ValueError("A frame is missing its position or rotation.")
        vals = [*pose, *[v for r in rot for v in r], f.get("xFovDegrees", 0)]
        if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in vals):
            raise ValueError("A frame has a value that isn't a number.")
        frames.append(f)
    fps = num(data.get("fps"), 24.0, 1, 240)
    width, height = int(num(cam.get("width"), 1920, 16, 16384)), int(num(cam.get("height"), 1080, 16, 16384))
    media = data.get("media_camera") or {}
    return {"name": str(data.get("shortname") or data.get("jobname") or path.stem)[:50], "fps": fps,
            "start": int(num(data.get("timelinestartframe"), 1, -1e6, 1e6)), "frames": frames,
            "sensor": num(cam.get("sensorwidth"), 36.0, 1, 100), "lens": num(cam.get("focallength"), 0, 0, 1000),
            "width": width, "height": height, "depth": num(data.get("depth_amount"), 0, 0, 100),
            "media": media if isinstance(media, dict) else {}, "folder": path.parent}


def _media_image(track):
    """Load the take's footage as a Blender image (video file or image sequence), or None."""
    media, folder = track["media"], track["folder"]
    raw = media.get("path") or ""
    if not raw:
        return None
    candidates = [Path(raw)] if Path(raw).is_absolute() else [folder / raw, folder.parent / raw]
    for p in candidates:
        if p.is_file():
            img = bpy.data.images.load(str(p), check_existing=True)
            img.source = "MOVIE"
            return img
        if p.is_dir():
            files = sorted(q for q in p.iterdir() if q.suffix.lower() in (".png", ".jpg", ".jpeg", ".exr"))
            if files:
                img = bpy.data.images.load(str(files[0]), check_existing=True)
                img.source = "SEQUENCE"
                return img
    return None


def import_phone_track(path, card=True):
    track = read_phone_track(path)
    # Each take gets its own Blender scene that shares the set (FramePlot build, location models), so the
    # animatic's shot markers can't switch the camera away from the phone and the animatic stays as it was.
    home = bpy.context.scene
    if home.get("frameplot_take"):
        home = bpy.data.scenes.get(home.get("frameplot_home", ""), home)
    scene = bpy.data.scenes.new("Take · " + track["name"])
    scene["frameplot_take"] = True
    scene["frameplot_home"] = home.name
    for child in home.collection.children:
        if child.name != TRACK_ROOT:
            scene.collection.children.link(child)
    # Models imported straight into the top collection (File > Import puts them there) must show up in the take too.
    for ob in home.collection.objects:
        if not ob.get("frameplot_track") and ob.name not in scene.collection.objects:
            scene.collection.objects.link(ob)
    scene.world = home.world
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "TEXTURE"
    coll = bpy.data.collections.new("Take · " + track["name"])
    scene.collection.children.link(coll)

    origin = bpy.data.objects.new("Track origin · " + track["name"], None)
    origin.empty_display_type = "ARROWS"
    origin.empty_display_size = .5
    coll.objects.link(origin)
    origin["frameplot_track"] = True

    data = bpy.data.cameras.new("Phone · " + track["name"])
    data.sensor_fit = "HORIZONTAL"
    data.sensor_width = track["sensor"]
    data.sensor_height = track["sensor"] * track["height"] / track["width"]
    data.clip_start, data.clip_end = .05, 1000
    cam = bpy.data.objects.new("Phone · " + track["name"], data)
    coll.objects.link(cam)
    cam.parent = origin
    cam["frameplot_track"] = True

    cam.rotation_mode = "QUATERNION"
    frame, prev = track["start"], None
    for f in track["frames"]:
        q = Matrix(f["rotmat"]).to_quaternion()
        if prev is not None:
            q.make_compatible(prev)   # no sign flips between frames, so hand-held moves don't spin
        prev = q
        cam.location = Vector(f["pose"])
        cam.rotation_quaternion = q
        fov = num(f.get("xFovDegrees"), 0, 0, 179)
        data.lens = track["lens"] or (track["sensor"] / 2 / math.tan(math.radians(fov / 2)) if fov else 35)
        if "cx" in f and "cy" in f:
            data.shift_x = -(num(f["cx"], track["width"] / 2, -1e5, 1e5) / track["width"] - .5)
            data.shift_y = (num(f["cy"], track["height"] / 2, -1e5, 1e5) / track["height"] - .5) * track["height"] / track["width"]
        cam.keyframe_insert("location", frame=frame)
        cam.keyframe_insert("rotation_quaternion", frame=frame)
        data.keyframe_insert("lens", frame=frame)
        data.keyframe_insert("shift_x", frame=frame)
        data.keyframe_insert("shift_y", frame=frame)
        frame += 1
    end = frame - 1

    img = _media_image(track)
    if img:
        data.show_background_images = True
        bg = data.background_images.new()
        bg.image = img
        bg.image_user.frame_duration = len(track["frames"])
        bg.image_user.frame_start = track["start"]
        bg.image_user.use_auto_refresh = True
        if card:
            _footage_card(track, cam, img, coll)

    fps = track["fps"]
    if abs(fps - round(fps)) < 1e-3:
        scene.render.fps, scene.render.fps_base = int(round(fps)), 1.0
    else:
        scene.render.fps, scene.render.fps_base = int(round(fps * 1000)), 1000.0
    scene.frame_start, scene.frame_end = track["start"], end
    scene.render.resolution_x, scene.render.resolution_y = track["width"], track["height"]
    scene.camera = cam
    if bpy.context.window:
        bpy.context.window.scene = scene
    scene.frame_set(track["start"])
    return {"name": track["name"], "scene": scene.name, "frames": len(track["frames"]), "fps": fps, "footage": bool(img),
            "origin": origin, "camera": cam}


def _footage_card(track, cam, img, coll):
    """A plane that rides the phone camera and fills its frame, at the subject's distance (green-screen plate)."""
    import bmesh
    d = track["depth"] or num(track["frames"][0].get("depth"), 0, 0, 100) or 3.0
    lens = cam.data.lens or 35
    w = d * track["sensor"] / lens
    h = w * track["height"] / track["width"]
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=.5)
    for v in bm.verts:
        v.co = Vector((v.co.x * w + cam.data.shift_x * w, v.co.y * h + cam.data.shift_y * w, -d))
    me = bpy.data.meshes.new("Footage · " + track["name"])
    bm.to_mesh(me)
    bm.free()
    uv = me.uv_layers.new()
    for loop in me.loops:
        co = me.vertices[loop.vertex_index].co
        uv.data[loop.index].uv = ((co.x - cam.data.shift_x * w) / w + .5, (co.y - cam.data.shift_y * w) / h + .5)
    mat = bpy.data.materials.new("Footage · " + track["name"])
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.image_user.frame_duration = len(track["frames"])
    tex.image_user.frame_start = track["start"]
    tex.image_user.use_auto_refresh = True
    links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = .3
    links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED"
    me.materials.append(mat)
    ob = bpy.data.objects.new("Footage card · " + track["name"], me)
    coll.objects.link(ob)
    ob.parent = cam
    return ob


def line_up_track(origin, shot_cam, frame=None):
    """Move and turn the track origin so the take's first frame starts where the FramePlot shot camera stands.
    Height and tilt stay real (from the phone); only floor position and heading are matched."""
    scene = origin.users_scene[0] if origin.users_scene else bpy.context.scene
    cam = next((c for c in origin.children if c.type == "CAMERA"), None)
    if cam is None:
        raise ValueError("That track has no camera.")
    if shot_cam.name not in scene.objects:
        raise ValueError("That FramePlot camera isn't in this take's scene. Build the scene before importing takes.")
    scene.frame_set(frame if frame is not None else scene.frame_start)
    origin.matrix_world = Matrix.Identity(4)
    scene.view_layers[0].update()
    take = cam.matrix_world
    look_take = take.to_3x3() @ Vector((0, 0, -1))
    look_shot = shot_cam.matrix_world.to_3x3() @ Vector((0, 0, -1))
    turn = math.atan2(look_shot.y, look_shot.x) - math.atan2(look_take.y, look_take.x)
    rot = Matrix.Rotation(turn, 4, "Z")
    start = rot @ take.translation
    target = shot_cam.matrix_world.translation
    origin.matrix_world = Matrix.Translation((target.x - start.x, target.y - start.y, 0)) @ rot
    return math.degrees(turn)


# ---------- send the set to Jetset (USDZ with scene locators) ----------
# Lightcraft's docs (docs.lightcraft.pro › Create USD › Blender): Jetset reads USDZ; scene locators are empties
# named "sceneloc_<name>" (no spaces, scale 1) that Jetset snaps to the floor origin set on the phone. Textures
# should be small and the file well under ~100 MB. Blender's default USD export (Z up, metres) is what their
# round-trip tutorial uses.

LOCATOR_ROOT = "Jetset locators"


def _loc_name(text):
    safe = "".join(c if c.isalnum() else "_" for c in text).strip("_")
    while "__" in safe:
        safe = safe.replace("__", "_")
    return "sceneloc_" + (safe[:40] or "spot")


def make_locators(scene=None):
    """One floor locator per FramePlot shot camera (where the camera stands, facing where it looks), plus the
    set centre. Rebuilt each time; your own sceneloc_ empties elsewhere are left alone and still exported."""
    scene = scene or bpy.context.scene
    old = bpy.data.collections.get(LOCATOR_ROOT)
    if old:
        for ob in list(old.objects):
            bpy.data.objects.remove(ob)
        bpy.data.collections.remove(old)
    coll = bpy.data.collections.new(LOCATOR_ROOT)
    scene.collection.children.link(coll)

    def add(name, x, y, heading):
        ob = bpy.data.objects.new(name, None)
        ob.empty_display_type = "ARROWS"
        ob.empty_display_size = .6
        # +Y points the way you face (the shot's heading), +X to your right, Z up from the floor.
        ob.location = (x, y, 0)
        ob.rotation_euler = (0, 0, heading - math.pi / 2)
        coll.objects.link(ob)
        return ob

    made = [add("sceneloc_set_centre", 0, 0, math.pi / 2)]
    used = {made[0].name}
    shots = sorted((o for o in scene.objects if o.type == "CAMERA" and o.get("frameplot_id") is not None
                    and not o.get("frameplot_track")), key=lambda o: o.name)
    for cam in shots:
        look = cam.matrix_world.to_3x3() @ Vector((0, 0, -1))
        pos = cam.matrix_world.translation
        heading = math.atan2(look.y, look.x) if abs(look.x) + abs(look.y) > 1e-6 else math.pi / 2
        name = _loc_name(cam.name.replace("·", " "))
        n = 2
        while name in used:
            name = f"{name[:45]}_{n}"
            n += 1
        used.add(name)
        made.append(add(name, pos.x, pos.y, heading))
    return made


def send_to_jetset(folder, name, include_cast=True, texture="512"):
    folder = Path(bpy.path.abspath(folder or ""))
    models = folder / "models"
    if not models.is_dir():
        raise ValueError("Set up the film folder first (it needs a models folder).")
    safe = "".join(c if c.isalnum() or c in " -_" else "-" for c in name).strip() or "set"
    out = models / f"{safe} - jetset.usdz"
    scene = bpy.context.scene
    locators = make_locators(scene)
    cast = {ob for c in bpy.data.collections if c.name.startswith("Cast · ") for ob in c.objects}
    chosen, tris = [], 0
    vl = bpy.context.view_layer
    for ob in vl.objects:
        keep = False
        if ob.type == "EMPTY" and ob.name.startswith("sceneloc_"):
            keep = True
        elif (ob.type == "MESH" and ob.visible_get() and not ob.get("frameplot_track")
              and not ob.name.startswith(("Floor · ", "Ground · ", "Footage card · "))
              and (include_cast or (ob not in cast and not is_character(ob)))):
            keep = True
            ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data   # after modifiers, as exported
            tris += sum(max(len(p.vertices) - 2, 0) for p in ev.polygons)
        ob.select_set(keep)
        if keep:
            chosen.append(ob)
    if not any(o.type == "MESH" for o in chosen):
        raise ValueError("Nothing to send: build the scene or add a location model first.")
    bpy.ops.wm.usd_export(filepath=str(out), selected_objects_only=True, export_animation=False,
                          export_cameras=False, export_lights=False, export_materials=True,
                          export_hair=False, export_volumes=False, usdz_downscale_size=texture,
                          convert_world_material=False)
    if not out.is_file():
        raise RuntimeError("Blender didn't write the USDZ file.")
    mb = out.stat().st_size / 1e6
    warn = []
    if mb > 100:
        warn.append(f"{mb:.0f} MB is heavy for a phone; Lightcraft suggests well under 100 MB")
    if tris > 1_000_000:
        warn.append(f"{tris:,} triangles; add a Decimate modifier to big models")
    return {"path": out, "mb": mb, "triangles": tris, "locators": [o.name for o in locators], "warnings": warn}
