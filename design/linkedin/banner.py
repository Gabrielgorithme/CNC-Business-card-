"""LinkedIn banner, 1584 x 396 (LinkedIn's size), in the site's style.

    python3 design/linkedin/banner.py      -> design/linkedin/banner.html
    node design/linkedin/render.js         -> banner.png (1584 x 396), banner@2x.png, preview-*.png

Edit the settings below and re-run both. Photos come from docs/assets/img (already published on the site).
LinkedIn covers the bottom-left corner with the profile photo (on phones up to about x = 500 px), so the
leftmost photo should be one that can lose its lower-left corner, and the captions sit at the top of each photo."""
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
# "split:A+B" shows image A on the left half and image B on the right half (same framing), captions "LEFT+RIGHT".
PANELS = [
    ("cubesat-section-976", 400, "50% 42%", "SECTION A-A", 1.0),
    ("cubesat-final-953",   330, "55% 50%", "FINAL BUILD", 1.0),
    ("split:crossbow-cad-490+crossbow-proto-490", 230, "50% 45%", "CAD+PROTOTYPE", 1.0),
    ("cubesat-talk-1200",   474, "20% 40%", "PRESENTING IT", 1.0),
]
LANG = "en"
# ------------------------------------------------------------------ end of settings


def tag_html(cap, side):
    return f'<span class="tag {side}">{isocp.svg(cap, weight=1/9, track=0.6)}<span class="sr">{html.escape(cap)}</span></span>'


def page():
    avail = W - 2 * MARGIN - GAP * (len(PANELS) - 1)
    total = sum(p[1] for p in PANELS)
    x, panels = MARGIN, []
    for i, (name, w, focus, cap, zoom) in enumerate(PANELS):
        w = round(w * avail / total) if i < len(PANELS) - 1 else W - MARGIN - x
        style = f"object-position:{focus};transform:scale({zoom})"
        if name.startswith("split:"):
            a, b = name[6:].split("+")
            caps = cap.split("+") if cap else ["", ""]
            tags = (tag_html(caps[0], "left") + tag_html(caps[1], "right")) if CAPTIONS else ""
            inner = (f'<img src="../../docs/assets/img/{b}.webp" alt="" style="{style}">'
                     f'<img class="half" src="../../docs/assets/img/{a}.webp" alt="" style="{style}">'
                     f'<span class="seam"></span>{tags}')
        else:
            inner = f'<img src="../../docs/assets/img/{name}.webp" alt="" style="{style}">' + (tag_html(cap, "left") if CAPTIONS and cap else "")
        panels.append(f'''<figure class="panel" style="left:{x}px;width:{w}px">
  {inner}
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
.panel img {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; display: block; transform-origin: center; }}
.panel img.half {{ clip-path: inset(0 50% 0 0); }}
.seam {{ position: absolute; top: 0; bottom: 0; left: 50%; width: 2px; margin-left: -1px; background: var(--alu-hi); box-shadow: 0 0 0 1px var(--cut); }}
.tag.right {{ left: auto; right: 10px; }}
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
