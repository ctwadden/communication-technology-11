"""FramePlot Film: Blender's File › New › FramePlot Film. Starts empty (no cube, camera or light), in metres,
24 fps, 1920 × 1080, with tabs for Set design, Characters, Modeling, Look and light, and Animatic.

A template keeps its own preferences, so it switches the FramePlot add-on on itself (N › FramePlot), and Learning
Studio VP too when it is installed (N › VP Plan).
It waits a moment first: when Blender starts with a template, extensions aren't ready yet."""
import addon_utils
import bpy


def _enable():
    import sys
    found = {mod.__name__.rsplit(".", 1)[-1]: mod.__name__ for mod in addon_utils.modules(refresh=True)}
    for short in ("frameplot", "learning_studio_vp"):
        name = found.get(short)
        if name and name not in bpy.context.preferences.addons:
            addon_utils.enable(name, default_set=True, persistent=True)
    if "frameplot" in found:
        return None
    print("FramePlot Film: install the FramePlot add-on (Get Extensions › Install from Disk).", file=sys.stderr)
    return None


def register():
    import sys
    if any(a.startswith("frameplot:") for a in sys.argv):    # Open in Blender: show the film, not the welcome screen
        bpy.context.preferences.view.show_splash = False
    bpy.app.timers.register(_enable, first_interval=0.1, persistent=True)


def unregister():
    pass
