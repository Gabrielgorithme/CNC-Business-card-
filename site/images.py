"""Export the site's images from the source photos (kept out of the repo) into docs/assets/img.

    python3 site/images.py <source-assets dir> <uploads dir>

Every image gets WebP variants at a few widths for srcset; crops remove garage clutter.
The REXUS module photo is only ever taken from its face-cropped version."""
import json, pathlib, sys
from PIL import Image, ImageOps

SRC, UP = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
OUT = pathlib.Path(__file__).resolve().parent.parent / "docs" / "assets" / "img"
OUT.mkdir(parents=True, exist_ok=True)

# name: (source, crop box or None, widths)
IMAGES = {
    "cubesat-section": (SRC / "01-cubesat-accelerometer/2-cad-render-section.webp", None, (640, 976)),
    "cubesat-final":   (SRC / "01-cubesat-accelerometer/5-final-product.webp", None, (480, 953)),
    "cubesat-pcbs":    (SRC / "01-cubesat-accelerometer/3-pcbs.webp", None, (400, 532)),
    "cubesat-spring":  (SRC / "01-cubesat-accelerometer/7-spring.webp", (0, 230, 709, 945), (480, 709)),
    "cubesat-photo-aligned": (SRC / "01-cubesat-accelerometer/5-final-product.webp", None, (640, 976)),
    "cubesat-proto":   (SRC / "01-cubesat-accelerometer/1-prototype-v1-red-table.webp", None, (480, 926)),
    "cubesat-tank":    (SRC / "01-cubesat-accelerometer/6-pmma-oil-tank.webp", None, (400, 532)),
    "cubesat-talk":    (SRC / "01-cubesat-accelerometer/4-talk.webp", None, (640, 1200)),
    "stard-tank":      (SRC / "04-rexus-stard/2-pcm-tank.webp", None, (480, 709)),
    "stard-module":    (SRC / "04-rexus-stard/1-module-crop.webp", None, (480, 709)),
    "crossbow-cad":    (SRC / "03-crossbow/1-cad.png", None, (490,)),
    "crossbow-proto":  (SRC / "03-crossbow/2-proto-front.webp", None, (490,)),
    "crossbow-cam":    (SRC / "03-crossbow/3-cam.webp", (0, 60, 709, 945), (480, 709)),
    "crossbow-top":    (SRC / "03-crossbow/4-proto-top.webp", (0, 190, 709, 720), (480, 709)),
    "crossbow-sim":    (UP / "sim-latch.png", None, (640, 1100)),
    "crossbow-lever":  (SRC / "03-crossbow/5-lever.webp", (0, 120, 709, 945), (480, 709)),
    "hook-deployed":   (UP / "87f2da8de536e18cd5def6a3f862a54a.png", (40, 300, 1320, 1961), (480, 960)),
    "hook-folded":     (UP / "b5130b8e2caeb78f328fd56872b955d5.png", None, (480, 960)),
    "hook-cnc-manual": (SRC / "02-grappling-hook/3-cnc-vs-man.webp", None, (480, 955)),
    "hook-lathe":      (SRC / "02-grappling-hook/1-lathe.webp", None, (640, 1260)),
    "hook-arm":        (SRC / "02-grappling-hook/2-arm-half.webp", None, (480, 709)),
    "hook-fea":        (SRC / "02-grappling-hook/4-fea.webp", None, (640, 1200)),
    "mudguard-scan":   (SRC / "05-mudguard/1-scan-cad.png", None, (480, 720)),
    "mudguard-layup":  (SRC / "05-mudguard/3-layup.webp", None, (400, 532)),
    "mudguard-fitted": (SRC / "05-mudguard/2-fitted.webp", (0, 200, 994, 945), (480, 994)),
    "cnc-machine":     (UP / "eadca23c63ffbc190c0a0576d2287183.jpg", (0, 900, 4284, 5712), (480, 960, 1400)),
    "portrait":        (UP / "b88b6f4e55536f13602a9dec436dbf46.jpg", (0, 200, 2021, 3400), (420, 840)),
    "leofly-stand":    (SRC / "06-leofly/3-stand.webp", None, (480, 709)),
    "leofly-teach-lathe": (UP / "teach-lathe.jpg", None, (480, 960)),
    "leofly-teach-group": (UP / "teach-group.jpg", None, (640, 1280)),
    "ambiance-showcase":   (UP / "showcase.jpg", None, (480, 960)),
    "ambiance-notredame":  (UP / "notredame-stair.jpg", None, (480, 960)),
    "ambiance-belfry":     (UP / "notredame-bell.jpg", None, (480, 960)),
    "ambiance-4axis":  (SRC / "07-ambiance/3-4axis.webp", None, (480, 709)),
    "ambiance-rig":    (SRC / "07-ambiance/4-test-rig.webp", None, (480, 709)),
    "ambiance-cfd":    (SRC / "07-ambiance/5-cfd-flow.png", None, (640, 1368)),
}

# CubeSat photo -> the section render's frame (976 x 945), for the render/photo slider. The two cameras sit at
# different angles, so a thin-plate spline pins matching points (render, photo) and bends the photo smoothly between.
CS_PAIRS = [
    ((85, 130), (65, 160)), ((905, 85), (840, 125)), ((625, 185), (495, 270)), ((420, 40), (430, 55)),  # acorn nuts: left, right, front, back
    ((100, 640), (85, 560)), ((885, 575), (835, 560)),                                                   # left and right rods, bottom
    ((620, 750), (505, 745)), ((623, 470), (501, 508)),                                                  # front rod: bottom nut, midpoint
    ((240, 262), (195, 342)),                                                                            # side board, top-left corner
    ((75, 655), (70, 650)), ((905, 660), (860, 640)), ((610, 870), (505, 860)),                          # base corners: left, right, front
    ((150, 462), (130, 530)),                                                                            # tank seal, left
]


def tps_warp(photo, size, pairs):
    import numpy as np
    R = np.array([a for a, _ in pairs], float); P = np.array([b for _, b in pairs], float)
    U = lambda r2: np.where(r2 == 0, 0, r2 * np.log(r2 + 1e-12))
    n = len(R); L = np.zeros((n + 3, n + 3)); Pm = np.hstack([np.ones((n, 1)), R])
    L[:n, :n] = U(((R[:, None] - R[None]) ** 2).sum(-1)) + 1e-3 * np.eye(n); L[:n, n:] = Pm; L[n:, :n] = Pm.T
    coef = np.linalg.solve(L, np.vstack([P, np.zeros((3, 2))]))
    W, H = size; ys, xs = np.mgrid[0:H, 0:W]; G = np.stack([xs.ravel(), ys.ravel()], 1).astype(float)
    S = np.concatenate([U(((g[:, None] - R[None]) ** 2).sum(-1)) @ coef[:n] + coef[n] + g @ coef[n + 1:] for g in np.array_split(G, 8)])
    pa = np.asarray(photo).astype(float)
    sx = np.clip(S[:, 0], 0, photo.width - 1.001); sy = np.clip(S[:, 1], 0, photo.height - 1.001)
    x0, y0 = sx.astype(int), sy.astype(int); fx, fy = (sx - x0)[:, None], (sy - y0)[:, None]
    v = pa[y0, x0] * (1 - fx) * (1 - fy) + pa[y0, x0 + 1] * fx * (1 - fy) + pa[y0 + 1, x0] * (1 - fx) * fy + pa[y0 + 1, x0 + 1] * fx * fy
    return Image.fromarray(v.reshape(H, W, 3).clip(0, 255).astype("uint8"))


meta = {}
for name, (src, box, widths) in IMAGES.items():
    im = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
    if box: im = im.crop(box)
    if name == "crossbow-proto":
        # Map the photo onto the CAD view's frame (490 x 841) so the slider and the banner's split line up.
        # Scale and offset fitted on the centre column (rail top, string rollers, cam centres):
        # CAD (265,22) (199,419) (295,440) (192,163) (349,184) <-> photo (327,133) (288,460) (359,488) (259,224) (410,263).
        im = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
        im = im.transform((490, 841), Image.AFFINE, data=(0.807, 0, 119.8, 0, 0.845, 109.9), resample=Image.BICUBIC)
    if name == "cubesat-photo-aligned":
        im = tps_warp(im, (976, 945), CS_PAIRS)
    out = []
    for w in widths:
        w = min(w, im.width); h = round(im.height * w / im.width)
        im.resize((w, h), Image.LANCZOS).save(OUT / f"{name}-{w}.webp", "WEBP", quality=78, method=6)
        out.append(w)
    meta[name] = {"w": im.width if len(out) == 1 else max(out), "h": round(im.height * max(out) / im.width), "widths": out}
(OUT / "sizes.json").write_text(json.dumps(meta, indent=1))

# Open Graph image: the section render, 1200 x 630
im = Image.open(SRC / "01-cubesat-accelerometer/2-cad-render-section.webp").convert("RGB")
im = im.resize((1200, round(im.height * 1200 / im.width)), Image.LANCZOS)
top = (im.height - 630) // 2 - 40
im.crop((0, top, 1200, top + 630)).save(OUT.parent / "og.jpg", "JPEG", quality=84, optimize=True)
print(len(meta), "images")
