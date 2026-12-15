"""Open in Blender: FramePlot (browser) -> frameplot://open?title=...&scene=N -> Blender opens the film.

Windows (the lab): the add-on registers the frameplot:// link for the signed-in user (no admin rights).
macOS (for testing): a tiny helper app in ~/Applications answers the link.
Both start Blender with the FramePlot Film template and pass the link after "--".
"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

import bpy

TEMPLATE = "FramePlot_Film"
SCHEME = "frameplot"


# ---------- the FramePlot Film template ----------

def install_template():
    """Copy the template that ships inside the add-on into Blender's user templates (File › New › FramePlot Film)."""
    src = Path(__file__).parent / "app_template" / TEMPLATE
    if not (src / "startup.blend").is_file():
        return False
    dest = Path(bpy.utils.user_resource("SCRIPTS", path="startup/bl_app_templates_user", create=True)) / TEMPLATE
    import hashlib
    stamp = hashlib.sha1(b"".join(p.read_bytes() for p in sorted(src.glob("*")) if p.is_file())).hexdigest()
    if dest.is_dir() and (dest / ".frameplot").is_file() and (dest / ".frameplot").read_text() == stamp:
        return True
    shutil.copytree(src, dest, dirs_exist_ok=True)
    (dest / ".frameplot").write_text(stamp)
    return True


# ---------- where films live ----------

def _config_file():
    # One place for every template and profile of this Blender version (templates keep their own preferences).
    return Path(bpy.utils.resource_path("USER")) / "config" / "frameplot.json"


def load_config():
    try:
        return json.loads(_config_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_config(**values):
    data = load_config()
    data.update(values)
    path = _config_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def films_root(pref=""):
    pref = pref or load_config().get("films_root", "")
    if pref:
        return Path(bpy.path.abspath(pref))
    candidates = []
    if sys.platform == "win32":
        for letter in "GHIJKLMNOPQRSTUVWXYZ":
            candidates.append(Path(f"{letter}:/My Drive"))
    else:
        cloud = Path.home() / "Library" / "CloudStorage"
        if cloud.is_dir():
            candidates += sorted(p / "My Drive" for p in cloud.glob("GoogleDrive-*"))
    candidates.append(Path.home() / "Google Drive" / "My Drive")
    for c in candidates:
        if c.is_dir():
            return c / "FramePlot"
    return Path.home() / "Documents" / "FramePlot"


def safe_name(text):
    return "".join(c if c.isalnum() or c in " -_" else "-" for c in (text or "")).strip()[:60] or "Film"


def parse_link(url):
    u = urlparse(url)
    q = {k: v[0] for k, v in parse_qs(u.query).items()}
    title = unquote(q.get("title", "")).strip() or "Film"
    try:
        scene = max(0, int(q.get("scene", "0")))
    except ValueError:
        scene = 0
    return title, scene


def plan_from_link(url):
    """The compressed plan FramePlot puts in the link (base64url of raw deflate). Returns the project dict or None."""
    import base64
    import zlib
    raw = parse_qs(urlparse(url).query).get("plan", [""])[0]
    if not raw:
        return None
    try:
        data = zlib.decompressobj(-15).decompress(base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)), 50_000_000)
        project = json.loads(data)
    except (ValueError, zlib.error):
        return None
    ok = isinstance(project, dict) and project.get("format") == "frameplot" and isinstance(project.get("scenes"), list)
    return project if ok and project["scenes"] else None


def link_from_argv(argv=None):
    argv = sys.argv if argv is None else argv
    if "--" in argv:
        for a in argv[argv.index("--") + 1:]:
            if a.lower().startswith(SCHEME + "://"):
                return a
    return None


# ---------- finding the project the browser just downloaded ----------

def _title_of(path):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return str(data.get("title", "")).strip() if data.get("format") == "frameplot" else None
    except (OSError, ValueError):
        return None


def newest_download(title, since):
    downloads = Path.home() / "Downloads"
    if not downloads.is_dir():
        return None
    found = [p for p in downloads.glob("*.json")
             if p.stat().st_mtime >= since and p.stat().st_size < 50_000_000 and _title_of(p) == title]
    return max(found, key=lambda p: p.stat().st_mtime) if found else None


def bring_in_project(folder, title, since):
    """Copy the browser's download into the film folder. Returns the project path in the folder, or None."""
    from . import core
    got = newest_download(title, since)
    if got:
        import re
        name = re.sub(r" \(\d+\)", "", got.name)          # Chrome adds " (1)" to repeat downloads
        if not name.endswith(".frameplot.json"):
            name = f"{safe_name(title)}.frameplot.json"
        dest = Path(folder) / name
        shutil.copy2(got, dest)
        os.utime(dest)  # newest in the folder
        return dest
    return core.find_project(str(folder))


# ---------- link registration ----------

def blender_command():
    return bpy.app.binary_path


def windows_register():
    import winreg
    cmd = f'"{blender_command()}" --app-template {TEMPLATE} -- "%1"'
    base = rf"Software\Classes\{SCHEME}"
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, base) as k:
        winreg.SetValueEx(k, "", 0, winreg.REG_SZ, "URL:FramePlot film")
        winreg.SetValueEx(k, "URL Protocol", 0, winreg.REG_SZ, "")
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, base + r"\DefaultIcon") as k:
        winreg.SetValueEx(k, "", 0, winreg.REG_SZ, f'"{blender_command()}",1')
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, base + r"\shell\open\command") as k:
        winreg.SetValueEx(k, "", 0, winreg.REG_SZ, cmd)
    return cmd


def windows_registered():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{SCHEME}\shell\open\command") as k:
            return blender_command().lower() in str(winreg.QueryValue(k, "")).lower()
    except OSError:
        return False


MAC_APP = Path.home() / "Applications" / "FramePlot Link.app"


def mac_register():
    env = os.environ.get("BLENDER_USER_RESOURCES")
    prefix = f"BLENDER_USER_RESOURCES='{env}' " if env else ""   # keep the same Blender profile
    script = (
        "on open location theURL\n"
        f"  do shell script \"{prefix}\" & quoted form of \"{blender_command()}\" & \" --app-template {TEMPLATE} -- \" & "
        "quoted form of theURL & \" > /dev/null 2>&1 &\"\n"
        "end open location\n")
    MAC_APP.parent.mkdir(parents=True, exist_ok=True)
    if MAC_APP.exists():
        shutil.rmtree(MAC_APP)
    src = Path(bpy.app.tempdir or "/tmp") / "frameplot_link.applescript"
    src.write_text(script)
    subprocess.run(["osacompile", "-o", str(MAC_APP), str(src)], check=True)
    plist = MAC_APP / "Contents" / "Info.plist"
    pb = "/usr/libexec/PlistBuddy"
    for cmd in ("Delete :CFBundleURLTypes", "Add :CFBundleURLTypes array",
                "Add :CFBundleURLTypes:0 dict", "Add :CFBundleURLTypes:0:CFBundleURLName string FramePlot film",
                "Add :CFBundleURLTypes:0:CFBundleURLSchemes array",
                f"Add :CFBundleURLTypes:0:CFBundleURLSchemes:0 string {SCHEME}",
                "Set :CFBundleIdentifier ca.frameplot.link", "Add :LSBackgroundOnly bool true"):
        subprocess.run([pb, "-c", cmd, str(plist)], capture_output=True)
    lsreg = ("/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework"
             "/Support/lsregister")
    subprocess.run([lsreg, "-f", str(MAC_APP)], capture_output=True)
    return str(MAC_APP)


def register_link():
    if sys.platform == "win32":
        return windows_register()
    if sys.platform == "darwin":
        return mac_register()
    raise RuntimeError("Open in Blender links work on Windows and macOS.")


def link_ready():
    if sys.platform == "win32":
        return windows_registered()
    if sys.platform == "darwin":
        return (MAC_APP / "Contents" / "Info.plist").is_file()
    return False


# ---------- opening the film ----------

_pending = {}


def open_film(url, root_pref="", since=None, wait=90):
    """Start opening a film from a link. Runs from a timer: returns seconds to wait, or None when done."""
    from . import core
    title, scene = parse_link(url)
    since = since or time.time() - 600
    folder = films_root(root_pref) / safe_name(title)
    folder.mkdir(parents=True, exist_ok=True)
    core.setup_folder(str(folder))
    plan = plan_from_link(url)
    if plan is not None:
        project = folder / f"{safe_name(title)} {time.strftime('%Y-%m-%d')}.frameplot.json"
        project.write_text(json.dumps(plan, indent=1), encoding="utf-8")
    else:
        project = bring_in_project(folder, title, since)
    fresh = plan is not None or (project is not None and project.stat().st_mtime >= since)
    if not fresh and time.time() < _pending.setdefault("deadline", time.time() + wait):
        return 1.0                                       # the browser may still be saving the download
    _pending.clear()
    if project is None:
        return _message(f"No plan found for \"{title}\". In FramePlot, click Open in Blender again, "
                        f"or put the downloaded .frameplot.json in {folder}.")
    blend = folder / f"{safe_name(title)}.blend"
    _pending.update(folder=str(folder), project=str(project), scene=scene, title=title)
    if blend.is_file() and Path(bpy.data.filepath or "") != blend:
        with _override():
            bpy.ops.wm.open_mainfile(filepath=str(blend))   # finish() runs from the load_post handler
        return None
    if not bpy.data.filepath:
        with _override():
            bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    finish()
    return None


def finish():
    from . import core
    if not _pending.get("project"):
        return
    job = dict(_pending)
    _pending.clear()
    scene = bpy.context.scene
    st = scene.frameplot
    st.folder = job["folder"]
    st.project_file = job["project"]
    project = core.load_project(job["project"])
    index = min(job["scene"], len(project["scenes"]) - 1)
    st.scene = str(index)
    info = core.build_scene(project, index)
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.show_region_ui = True
    with _override():
        bpy.ops.wm.save_mainfile()
    _message(f"Opened {job['title']}: {info['shots']} shots, {info['objects']} set items built from your plan. "
             "Your set and character work in this file is kept.")


class _override:
    def __enter__(self):
        wm = bpy.context.window_manager
        win = wm.windows[0] if wm and wm.windows else None
        self.cm = bpy.context.temp_override(window=win) if win else None
        if self.cm:
            self.cm.__enter__()

    def __exit__(self, *exc):
        if self.cm:
            self.cm.__exit__(*exc)


def _message(text):
    print("FramePlot:", text)
    wm = bpy.context.window_manager
    if wm and wm.windows and not bpy.app.background:
        def draw(self, context):
            import textwrap
            for row in textwrap.wrap(text, 60):
                self.layout.label(text=row)
        with _override():
            wm.popup_menu(draw, title="FramePlot", icon="INFO")
    return None
