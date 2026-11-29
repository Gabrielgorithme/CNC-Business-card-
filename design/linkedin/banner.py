"""LinkedIn banner, 1584 x 396 (LinkedIn's size), in the site's style.

    python3 design/linkedin/banner.py      -> design/linkedin/banner.html
    node design/linkedin/render.js         -> banner.png (1584 x 396), banner@2x.png, preview-*.png

Edit the settings below and re-run both. Photos come from docs/assets/img (already published on the site).
LinkedIn covers the bottom-left corner with the profile photo (more of it on phones), so the leftmost
photo should be one that can lose its lower-left corner, and the captions sit at the top of each photo."""
import html, pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "site"))
import isocp  # noqa: E402

# ------------------------------------------------------------------ settings
W, H = 1584, 396
MARGIN = 22                # outer margin around the photo row (px)
GAP = 12                   # space between photos (px)
CAPTIONS = True            # small ISOCP captions in the top-left corner of each photo
# (image in docs/assets/img, width px, crop focus "x% y%", caption, zoom). Widths are rescaled to fill the row.
PANELS = [
    ("cnc-machine-1400",    300, "40% 45%", "MY CNC ROUTER", 1.0),
    ("cubesat-section-976", 400, "50% 42%", "SECTION A-A", 1.0),
    ("cubesat-final-953",   330, "55% 50%", "FINAL BUILD", 1.0),
    ("cubesat-talk-1200",   474, "20% 40%", "PRESENTING IT", 1.0),
]
LANG = "en"
# ------------------------------------------------------------------ end of settings


def page():
    avail = W - 2 * MARGIN - GAP * (len(PANELS) - 1)
    total = sum(p[1] for p in PANELS)
    x, panels = MARGIN, []
    for i, (name, w, focus, cap, zoom) in enumerate(PANELS):
        w = round(w * avail / total) if i < len(PANELS) - 1 else W - MARGIN - x
        tag = f'<span class="tag">{isocp.svg(cap, weight=1/9, track=0.6)}<span class="sr">{html.escape(cap)}</span></span>' if CAPTIONS and cap else ""
        panels.append(f'''<figure class="panel" style="left:{x}px;width:{w}px">
  <img src="../../docs/assets/img/{name}.webp" alt="" style="object-position:{focus};transform:scale({zoom})">{tag}
</figure>''')
        x += w + GAP
    return f"""<!doctype html>
<html lang="{LANG}"><head><meta charset="utf-8"><title>LinkedIn banner</title>
<style>
:root {{ --alu: #d4d7db; --alu-hi: #e6e8eb; --eng: #3f454c; --cut: #0f1113; }}
* {{ box-sizing: border-box; margin: 0; }}
html, body {{ width: {W}px; height: {H}px; overflow: hidden; }}
body {{ position: relative; background: linear-gradient(100deg, #dfe2e5 0%, #d2d5d9 45%, #cfd2d6 70%, #d9dcdf 100%); }}
.sr {{ position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }}
.panel {{ position: absolute; top: {MARGIN}px; height: {H - 2 * MARGIN}px; overflow: hidden; border: 1.5px solid var(--eng); background: #c9ccd0; }}
.panel img {{ width: 100%; height: 100%; object-fit: cover; display: block; transform-origin: center; }}
.tag {{ position: absolute; left: 10px; top: 10px; padding: 4px 6px 5px; background: rgb(230 232 235 / .9); border: 1px solid var(--eng); color: var(--cut); --cap: 9px; }}
.isocp {{ display: block; height: calc(var(--cap) * var(--h)); width: auto; overflow: visible; }}
</style></head>
<body>
{''.join(panels)}
</body></html>
"""


if __name__ == "__main__":
    (HERE / "banner.html").write_text(page(), encoding="utf-8")
    print("wrote", HERE / "banner.html")
