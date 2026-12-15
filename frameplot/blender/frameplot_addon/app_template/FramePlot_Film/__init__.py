"""FramePlot Film: Blender's File › New › FramePlot Film. Starts empty (no cube, camera or light), in metres,
24 fps, 1920 × 1080, with tabs for Set design, Characters, Modeling, Look and light, and Animatic.

A template keeps its own preferences, so it switches the FramePlot add-on on itself (N › FramePlot).
It waits a moment first: when Blender starts with a template, extensions aren't ready yet."""
import addon_utils
import bpy


def _enable():
    import sys
    for mod in addon_utils.modules(refresh=True):
        name = mod.__name__
        if name.rsplit(".", 1)[-1] == "frameplot":
            if name not in bpy.context.preferences.addons:
                addon_utils.enable(name, default_set=True, persistent=True)
            return None
    print("FramePlot Film: install the FramePlot add-on (Get Extensions › Install from Disk).", file=sys.stderr)
    return None


def register():
    bpy.app.timers.register(_enable, first_interval=0.1, persistent=True)


def unregister():
    pass
