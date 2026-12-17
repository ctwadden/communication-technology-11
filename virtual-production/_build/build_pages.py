"""Wrap each page body in _build/pages/<name>.html with the shared header and series nav.
python3 build_pages.py   (writes ../<name>.html)
First lines of a page file:  title | kicker | h1 | lead"""
import os, glob, html
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.dirname(HERE)
NAV = [("index", "Start here"), ("u1-plan", "1 · Plan"), ("u2-set", "2 · Build the set"),
       ("u3-animatic", "3 · Animatic"), ("u4-floor", "4 · Real floor"), ("u5-shoot", "5 · Shoot"),
       ("u6-take-home", "6 · Take home"), ("tools", "Add-on tool guide"), ("jetset", "Jetset, screen by screen")]
SEARCH = ("A Grade 11 virtual production handbook: plan shots in the FramePlot web app, build the set in Blender "
          "with the FramePlot add-on, render an animatic, film with Lightcraft Jetset on an iPhone and bring the "
          "tracked take back into Blender. Short units with numbered steps, real screenshots, three levels, "
          "fix-it tips and hand-in checklists.")
for path in sorted(glob.glob(os.path.join(HERE, "pages", "*.html"))):
    name = os.path.basename(path)[:-5]
    head, body = open(path, encoding="utf-8").read().split("\n", 1)
    title, kicker, h1, lead = [s.strip() for s in head.split("|")]
    nav = "".join(f'<a{" class=\"here\"" if n == name else ""} href="{n}.html">{t}</a>' for n, t in NAV)
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title><meta name="claude:search" content="{SEARCH}"><link rel="stylesheet" href="workbook.css"></head>
<body>
<header class="top"><div class="kicker">{kicker}</div>
<h1>{h1}</h1><p>{lead}</p></header>
<nav class="series">{nav}</nav>
<main>
{body.strip()}
</main></body></html>
"""
    open(os.path.join(OUT, name + ".html"), "w", encoding="utf-8").write(page)
    print("wrote", name)
