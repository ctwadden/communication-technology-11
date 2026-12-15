"""Models from Sketchfab, Fab and other sites: bring them in and keep their credit with the film.

Sketchfab downloads carry their own credit (title, author, licence, link) inside the .glb/.gltf
("asset.extras") and in license.txt. Fab downloads don't, so the student types the link and author once.
Every credit goes into <film>/exports/credits.json and credits.md, and onto the object in Blender.
"""
import json
import re
import struct
import time
import zipfile
from pathlib import Path
from urllib.parse import urlparse

MODEL_TYPES = (".glb", ".gltf", ".fbx", ".obj", ".usdz", ".usd", ".usda", ".usdc", ".blend")


def _gltf_json(path):
    path = Path(path)
    if path.suffix.lower() == ".gltf":
        return json.loads(path.read_text(encoding="utf-8"))
    with open(path, "rb") as f:
        head = f.read(20)
        if len(head) < 20 or head[:4] != b"glTF":
            return {}
        length = struct.unpack("<I", head[12:16])[0]
        if length > 64_000_000:
            return {}
        return json.loads(f.read(length))


def _split(value):
    """'Name (https://sketchfab.com/name)' -> ('Name', 'https://sketchfab.com/name')."""
    m = re.match(r"\s*(.*?)\s*\((https?://[^)]+)\)\s*$", value or "")
    return (m.group(1), m.group(2)) if m else ((value or "").strip(), "")


def site_of(url):
    host = urlparse(url or "").netloc.lower()
    if "sketchfab.com" in host:
        return "Sketchfab"
    if "fab.com" in host:
        return "Fab"
    return host.removeprefix("www.") or ""


def credit_from_file(model, license_txt=None):
    """Read the credit a site put inside the download. Returns a dict, or {} when there is none."""
    credit = {}
    try:
        extras = (_gltf_json(model).get("asset") or {}).get("extras") or {} if Path(model).suffix.lower() in (".glb", ".gltf") else {}
    except (OSError, ValueError, struct.error):
        extras = {}
    if extras.get("title") or extras.get("author"):
        author, author_url = _split(extras.get("author"))
        lic, lic_url = _split(extras.get("license"))
        credit = {"title": extras.get("title", ""), "author": author, "author_url": author_url,
                  "license": lic, "license_url": lic_url, "source": extras.get("source", "")}
    elif license_txt and Path(license_txt).is_file():
        text = Path(license_txt).read_text(encoding="utf-8", errors="replace")
        def field(name):
            m = re.search(rf"^\s*\*?\s*{name}:\s*(.+)$", text, re.I | re.M)
            return m.group(1).strip() if m else ""
        author, author_url = _split(field("author"))
        lic, lic_url = _split(field("license type") or field("license"))
        credit = {"title": field("title"), "author": author, "author_url": author_url,
                  "license": lic, "license_url": lic_url, "source": field("source")}
    if credit:
        credit["site"] = site_of(credit.get("source"))
    return credit


def unpack(zip_path, models_dir):
    """Unzip a download into models/<name>/ and return (model file, license.txt or None)."""
    zip_path = Path(zip_path)
    safe = "".join(c if c.isalnum() or c in " -_" else "-" for c in zip_path.stem).strip() or "model"
    dest = Path(models_dir) / safe
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as z:
        total = 0
        for info in z.infolist():
            target = (dest / info.filename).resolve()
            if not str(target).startswith(str(dest.resolve())):
                raise ValueError("This zip has unsafe file paths. Download the model again.")
            total += info.file_size
            if total > 2_000_000_000:
                raise ValueError("This model is over 2 GB unzipped. Choose a smaller download.")
        z.extractall(dest)
    files = [p for p in dest.rglob("*") if p.is_file()]
    order = {".glb": 0, ".gltf": 1, ".fbx": 2, ".blend": 3, ".obj": 4, ".usdz": 5, ".usd": 6, ".usdc": 6, ".usda": 6}
    models = sorted((p for p in files if p.suffix.lower() in order),
                    key=lambda p: (order[p.suffix.lower()], "source" in [x.lower() for x in p.parts], len(p.parts)))
    if not models:
        raise ValueError("No 3D model (.glb, .gltf, .fbx, .obj, .usdz, .blend) in this zip.")
    lic = next((p for p in files if p.name.lower() in ("license.txt", "licence.txt")), None)
    return models[0], lic


# ---------- the film's credits list ----------

def _credits_path(folder):
    return Path(folder) / "exports" / "credits.json"


def load(folder):
    try:
        return json.loads(_credits_path(folder).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def status(c):
    if not c.get("author") or not (c.get("source") or c.get("site")):
        if "CC0" in (c.get("license") or "").upper():
            return "Public domain (CC0): credit optional, but add the link so your crew can find it again"
        return "Credit needed: add the link and the author"
    if not c.get("license"):
        return "Check the licence before you use this model"
    return ""


def needs_fix(c):
    """True when the credit is missing something the licence requires (CC0 needs nothing)."""
    w = status(c)
    return bool(w) and not w.startswith("Public domain")


def line(c):
    """One credit line, e.g. 'Tie Fighter' by Cristianolop, Sketchfab, CC-BY-4.0. https://..."""
    title = c.get("title") or Path(c.get("file", "model")).stem
    parts = [f"\"{title}\" by {c.get('author') or 'unknown author'}"]
    if c.get("site"):
        parts.append(c["site"])
    parts.append(c.get("license") or "licence not given")
    text = ", ".join(parts) + "."
    if c.get("source"):
        text += " " + c["source"]
    if c.get("used_as"):
        text += f" (used as: {c['used_as']})"
    return text


def add(folder, credit):
    """Add or update one credit (matched by source link, else by file) and rewrite credits.md."""
    items = load(folder)
    def same(c):
        return (credit.get("file") and c.get("file") == credit.get("file")) or                (credit.get("source") and c.get("source") == credit.get("source"))
    items = [c for c in items if not same(c)]
    credit.setdefault("added", time.strftime("%Y-%m-%d"))
    items.append(credit)
    path = _credits_path(folder)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(items, indent=2), encoding="utf-8")
    write_md(folder, items)
    return items


def write_md(folder, items=None):
    items = load(folder) if items is None else items
    out = ["# Credits: 3D models", "",
           "Made automatically by the FramePlot add-on. Put these in your film's end credits and hand-in.", ""]
    for c in items:
        warn = status(c)
        out.append(f"- {line(c)}" + (f"  **{warn}**" if warn else ""))
    if not items:
        out.append("- No outside models yet.")
    (Path(folder) / "exports" / "credits.md").write_text("\n".join(out) + "\n", encoding="utf-8")
