"""Add footage: make a filmed plate ready for tracking and keying, inside the film folder.

One source (a video, or the first PNG/JPG of a numbered sequence) becomes, in footage/<name>/:
  <name>.mov   square pixels, at most 1920 wide, ProRes 422 HQ  -> Learning Studio's green-screen key
  frames/      numbered PNGs of the same picture                 -> CameraTracker's image folder
  footage.json what was done (source, squeeze, fps, frame count)
Squeezed (anamorphic) frames are stretched back out, so the solved camera and every render use square pixels.
"""
import json
import re
import shutil
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".exr"}
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".mkv", ".avi", ".webm", ".mxf"}
MAX_WIDTH = 1920

# Common squeezed HD frame sizes (width, height) -> pixel aspect. Others are taken as square.
KNOWN_SQUEEZE = {(1280, 1080): 1.5, (1440, 1080): 4 / 3, (960, 720): 4 / 3}


def find_ffmpeg():
    """FFmpeg from CameraTracker 7/6 (bundled), then Learning Studio's lookup, then the system."""
    exe = "ffmpeg.exe" if sys.platform == "win32" else "ffmpeg"
    for mod in list(sys.modules.values()):
        name = getattr(mod, "__name__", "")
        if name.endswith(("cameratracker_v7", "cameratracker_v6")) and getattr(mod, "__file__", None):
            base = Path(mod.__file__).parent / "assets" / "Dependencies" / "workflow"
            if base.is_dir():
                hits = sorted((p for p in base.rglob(exe) if p.is_file()), key=lambda p: len(p.parts))
                if hits:
                    return str(hits[0])
    for mod in list(sys.modules.values()):
        if getattr(mod, "__name__", "").endswith("learning_studio_vp.connectors"):
            try:
                found = mod.cameratracker_tool("ffmpeg") or mod.bundled_tool("ffmpeg")
                if found:
                    return found
            except Exception:
                pass
    return shutil.which(exe) or ""


def sequence_of(first):
    """(pattern for ffmpeg, start number, frame count, files) for a numbered image sequence."""
    first = Path(first)
    m = re.match(r"^(.*?)(\d+)$", first.stem)
    if not m:
        raise ValueError("Pick the first frame of a numbered sequence (like plate.0000.png), or a video.")
    head, digits = m.group(1), m.group(2)
    rx = re.compile(re.escape(head) + r"(\d{%d})" % len(digits) + re.escape(first.suffix) + "$")
    nums = sorted(int(rx.match(p.name).group(1)) for p in first.parent.iterdir() if rx.match(p.name))
    start = int(digits)
    nums = [n for n in nums if n >= start]
    count = 0
    for i, n in enumerate(nums):           # stop at the first gap
        if n != start + i:
            break
        count += 1
    pattern = str(first.parent / f"{head}%0{len(digits)}d{first.suffix}")
    return pattern, start, count


STANDARD_RATES = (Fraction(24000, 1001), Fraction(24), Fraction(25), Fraction(30000, 1001), Fraction(30),
                  Fraction(48), Fraction(50), Fraction(60000, 1001), Fraction(60))


def snap_rate(value):
    """Phones report rates like 29.99: use the standard rate it is close to."""
    best = min(STANDARD_RATES, key=lambda r: abs(float(r) - value))
    return best if abs(float(best) - value) < 0.06 else Fraction(value).limit_denominator(1001)


def probe(ffmpeg, src):
    """(width, height, fps Fraction or None, frames or None) read from ffmpeg's banner."""
    out = subprocess.run([ffmpeg, "-hide_banner", "-i", str(src)], capture_output=True, text=True).stderr
    m = re.search(r"Video:.*?(\d{2,5})x(\d{2,5})", out)
    if not m:
        raise ValueError("FFmpeg couldn't read a picture from that file.")
    w, h = int(m.group(1)), int(m.group(2))
    fps = None
    f = re.search(r"([\d.]+) tbr", out) or re.search(r"([\d.]+) fps", out)
    if f:
        fps = snap_rate(float(f.group(1)))
    d = re.search(r"Duration: (\d+):(\d+):([\d.]+)", out)
    frames = None
    if d and fps:
        secs = int(d.group(1)) * 3600 + int(d.group(2)) * 60 + float(d.group(3))
        frames = int(round(secs * fps))
    rot = re.search(r"rotation of (-?[\d.]+)|rotate\s*:\s*(-?\d+)", out)
    if rot and abs(float(rot.group(1) or rot.group(2))) in (90.0, 270.0):
        w, h = h, w
    return w, h, fps, frames


def plan_size(w, h, squeeze):
    """Square-pixel output size, at most MAX_WIDTH wide, even numbers."""
    sw = w * squeeze
    scale = min(1.0, MAX_WIDTH / sw)
    ow, oh = int(round(sw * scale / 2)) * 2, int(round(h * scale / 2)) * 2
    return ow, oh


def prepare(src, film_folder, fps=24.0, squeeze=0.0, name=None, ffmpeg=None):
    """Make footage/<name>/<name>.mov and frames/. squeeze 0 = guess from the frame size. Returns the info dict."""
    src = Path(src)
    if not src.is_file():
        raise ValueError("Choose a video, or the first frame of a numbered image sequence.")
    film = Path(film_folder)
    if not film.is_dir():
        raise ValueError("Set up the film folder first (step 1).")
    ffmpeg = ffmpeg or find_ffmpeg()
    if not ffmpeg:
        raise ValueError("FFmpeg not found. Enable CameraTracker (it brings FFmpeg) and try again.")
    ext = src.suffix.lower()
    if ext in IMAGE_EXT:
        pattern, start, count = sequence_of(src)
        w, h, _, _ = probe(ffmpeg, src)
        rate = Fraction(fps).limit_denominator(1001)
        inp = ["-framerate", str(rate), "-start_number", str(start), "-i", pattern]
        stem = re.sub(r"[._ -]*\d+$", "", src.stem) or "plate"
    elif ext in VIDEO_EXT:
        w, h, rate, count = probe(ffmpeg, src)
        rate = rate or Fraction(fps).limit_denominator(1001)
        inp = ["-i", str(src)]
        stem = src.stem
    else:
        raise ValueError("That isn't a video or an image frame FramePlot knows.")
    if not squeeze:
        squeeze = KNOWN_SQUEEZE.get((w, h), 1.0)
    name = name or re.sub(r"[^\w\- ]+", "", stem).strip() or "plate"
    ow, oh = plan_size(w, h, squeeze)
    out_dir = film / "footage" / name
    frames = out_dir / "frames"
    frames.mkdir(parents=True, exist_ok=True)
    for old in frames.glob("*.png"):
        old.unlink()
    vf = f"scale={ow}:{oh}:flags=lanczos,setsar=1"
    mov = out_dir / f"{name}.mov"
    common = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y"]
    # one decode, two outputs: the key video and the tracker's frames
    cmd = common + inp + ["-map", "0:v:0", "-vf", vf, "-r", str(rate), "-c:v", "prores_ks", "-profile:v", "3",
                          "-pix_fmt", "yuv422p10le", "-an", str(mov),
                          "-map", "0:v:0", "-vf", vf, "-r", str(rate), "-start_number", "1", "-pix_fmt", "rgb24",
                          str(frames / "%04d.png")]
    run = subprocess.run(cmd, capture_output=True, text=True)
    if run.returncode != 0 or not mov.is_file():
        raise ValueError("FFmpeg failed: " + (run.stderr.strip().splitlines() or ["no message"])[-1])
    made = len(list(frames.glob("*.png")))
    info = {"source": str(src), "video": str(mov), "frames": str(frames), "count": made,
            "fps": float(rate), "fps_fraction": [rate.numerator, rate.denominator],
            "source_size": [w, h], "squeeze": squeeze, "size": [ow, oh]}
    (out_dir / "footage.json").write_text(json.dumps(info, indent=2))
    return info


def apply_to_scene(scene, info):
    """Frame range, fps and size from the footage; point CameraTracker and Learning Studio at it."""
    num, den = info["fps_fraction"]
    scene.render.fps, scene.render.fps_base = (num, 1.0) if den == 1 else (round(num / den), (round(num / den)) * den / num)
    scene.frame_start, scene.frame_end = 1, info["count"]
    scene.render.resolution_x, scene.render.resolution_y = info["size"]
    scene.render.resolution_percentage = 100
    scene.render.pixel_aspect_x = scene.render.pixel_aspect_y = 1.0
    told = []
    # The plate now sets this scene's length and camera. The plan's camera cues (timeline markers that switch
    # cameras) would keep pulling the view back to a plan camera instead of the tracked one, so turn them off.
    # The plan cameras stay in the scene to compare with.
    cues = [m for m in scene.timeline_markers if m.camera is not None]
    for m in cues:
        m.camera = None
    info["cues_off"] = len(cues)
    scene["frameplot_plate"] = info["video"]  # Build scene keeps the plate's camera, length and size from now on
    import bpy
    root = bpy.data.collections.get("FramePlot")
    for c in (root.children if root else []):
        if "Set · " + c.name in c.children:  # a plan build: its stand-ins stay visible but no longer render
            c.hide_render = True
    if hasattr(scene, "sna_ct_image_path"):
        scene.sna_ct_image_path = info["frames"]
        told.append("CameraTracker")
    lsvp = getattr(scene, "lsvp_footage", None)
    if lsvp is not None and hasattr(lsvp, "footage"):
        lsvp.footage = info["video"]
        told.append("Learning Studio")
    mask = getattr(scene, "lsvp_mask", None)  # Learning Studio's Object Masking keeps its own footage and range
    if mask is not None and hasattr(mask, "footage"):
        mask.footage = info["video"]
        mask.first, mask.last = 1, info["count"]
    return told
