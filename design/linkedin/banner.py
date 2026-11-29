"""LinkedIn banner, 1584 x 396 (LinkedIn's size), in the site's style.

    python3 design/linkedin/banner.py      -> design/linkedin/banner.html
    node design/linkedin/render.js         -> banner.png (1584 x 396), banner@2x.png, preview-*.png

Edit the settings below and re-run both. Photos come from docs/assets/img (already published on the site).
LinkedIn covers the bottom-left corner with the profile photo (more of it on phones): keep that corner empty."""
import html, pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "site"))
import isocp  # noqa: E402

# ------------------------------------------------------------------ settings
W, H = 1584, 396
PANELS_LEFT = 500          # where the photo panels start (px); everything left of it is the text area
PANEL_TOP, PANEL_H = 34, 300
GAP = 14
# (image, panel width px, crop focus "x% y%", label, zoom)
PANELS = [
    ("cubesat-section-976", 300, "50% 45%", "SECTION A-A", 1.0),
    ("cubesat-final-953",   232, "55% 50%", "FINAL BUILD", 1.0),
    ("cubesat-talk-1200",   300, "8% 40%", "PRESENTING IT", 1.0),
    ("cnc-machine-1400",    180, "45% 55%", "MY CNC ROUTER", 1.0),
]
TITLE = "CUBESAT|ACCELEROMETER"          # ISOCP, "|" = new line; empty string to drop it
NOTE = "Magnet, ortho-planar spring, oil damping, two Hall sensors. Designed, modelled and machined by me."
URL = "gabrielgorithme.github.io/CNC-Business-card-"
LANG = "en"
# ------------------------------------------------------------------ end of settings


def page():
    x = PANELS_LEFT
    panels = []
    for name, w, focus, lab, zoom in PANELS:
        panels.append(f'''<figure class="panel" style="left:{x}px;width:{w}px">
  <div class="frame"><img src="../../docs/assets/img/{name}.webp" alt="" style="object-position:{focus};transform:scale({zoom})"></div>
  <figcaption>{isocp.svg(lab, weight=1/10, track=0.6)}</figcaption>
</figure>''')
        x += w + GAP
    title = f'<div class="title">{isocp.svg(TITLE, weight=1/13, track=0.8, lead=1.4)}</div>' if TITLE else ""
    return f"""<!doctype html>
<html lang="{LANG}"><head><meta charset="utf-8"><title>LinkedIn banner</title>
<style>
@font-face {{ font-family: "Atkinson Next"; src: url("../../docs/assets/fonts/atkinson-next.woff2") format("woff2"); font-weight: 200 800; }}
:root {{ --alu: #d4d7db; --alu-hi: #e6e8eb; --eng: #3f454c; --eng2: #6f767f; --cut: #0f1113; }}
* {{ box-sizing: border-box; margin: 0; }}
html, body {{ width: {W}px; height: {H}px; overflow: hidden; }}
body {{ position: relative; background: linear-gradient(100deg, #dfe2e5 0%, #d2d5d9 45%, #cfd2d6 70%, #d9dcdf 100%); color: var(--cut); font-family: "Atkinson Next", Arial, sans-serif; }}
.isocp {{ display: block; height: calc(var(--cap) * var(--h)); width: auto; overflow: visible; }}
.title {{ position: absolute; left: 44px; top: 30px; --cap: 28px; color: var(--eng); }}
.note {{ position: absolute; left: 46px; top: 124px; width: 400px; font-size: 17px; line-height: 1.4; color: var(--eng); }}
.url {{ position: absolute; left: 46px; top: 178px; font-size: 16px; font-weight: 700; color: var(--cut); }}
.url::before {{ content: ""; display: block; width: 34px; height: 1.5px; background: var(--eng); margin-bottom: 9px; }}
.panel {{ position: absolute; top: {PANEL_TOP}px; }}
.frame {{ width: 100%; height: {PANEL_H}px; overflow: hidden; border: 1.5px solid var(--eng); background: #c9ccd0; }}
.frame img {{ width: 100%; height: 100%; object-fit: cover; display: block; transform-origin: center; }}
.panel figcaption {{ margin-top: 9px; --cap: 10px; color: var(--eng); }}
</style></head>
<body>
{title}
<p class="note">{html.escape(NOTE)}</p>
<p class="url">{html.escape(URL)}</p>
{''.join(panels)}
</body></html>
"""


if __name__ == "__main__":
    (HERE / "banner.html").write_text(page(), encoding="utf-8")
    print("wrote", HERE / "banner.html")
