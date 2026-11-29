"""CubeSat accelerometer: Fusion OBJ export -> GLB for the web viewer.

    python3 site/cubesat3d.py <Cubesat.obj> <Cubesat.mtl> <out.glb> [--textures=<folder of KiCad renders>] [--report]

One glTF node per OBJ group (Fusion body), one primitive per material used in it.
Materials get PBR values chosen from Fusion's appearance names (metal, clear plastic, FR4...),
because the MTL only carries a diffuse colour. PCB textures are applied in a second step."""
import json, re, struct, sys
import numpy as np

# ------------------------------------------------------------------ materials
def pbr(name, kd):
    """Fusion appearance name + MTL diffuse -> glTF PBR parameters."""
    n = name.lower()
    m = {"baseColorFactor": [*kd, 1.0], "metallicFactor": 0.0, "roughnessFactor": 0.6}
    if any(k in n for k in ("steel", "chrome", "nickel", "aluminum", "aluminium")):
        m.update(metallicFactor=1.0, roughnessFactor=0.18 if ("chrome" in n or "polished" in n) else 0.38)
        if "brushed" in n: m["roughnessFactor"] = 0.3
    if any(k in n for k in ("acrylic", "polycarbonate", "glass")):
        m.update(baseColorFactor=[*kd, 0.28], roughnessFactor=0.05, transparent=True)
    if "glass" in n:  # the oil: Fusion's "light blue glass" carries a yellow diffuse, which is the oil colour
        m.update(baseColorFactor=[0.95, 0.78, 0.25, 0.45])
    if "rubber" in n or "nylon" in n: m["roughnessFactor"] = 0.85
    if "kapton" in n or "polymide" in n: m.update(baseColorFactor=[0.85, 0.45, 0.1, 1.0], roughnessFactor=0.35)
    if "fr4" in n: m.update(baseColorFactor=[0.16, 0.30, 0.85, 1.0], roughnessFactor=0.45)
    if "led" in n: m.update(emissive=[0.1, 0.15, 0.6])
    if "flake" in n: m.update(baseColorFactor=[0.08, 0.18, 0.6, 1.0], metallicFactor=0.6, roughnessFactor=0.35)
    return m


def read_mtl(path):
    mats, cur = {}, None
    for line in open(path, encoding="utf-8", errors="replace"):
        if line.startswith("newmtl "): cur = line[7:].strip(); mats[cur] = [0.7, 0.7, 0.7]
        elif line.startswith("Kd ") and cur: mats[cur] = [float(x) for x in line.split()[1:4]]
    return mats


# ------------------------------------------------------------------ OBJ
def read_obj(path):
    V, N = [], []
    groups = []            # [name, {material: [corner index triples]}]
    cur_g, cur_m = None, None
    for line in open(path, encoding="utf-8", errors="replace"):
        c = line[:2]
        if c == "v ": V.append(line[2:].split())
        elif c == "vn": N.append(line[3:].split())
        elif c == "f ":
            if cur_g is None: cur_g = ["unnamed", {}]; groups.append(cur_g)
            tri = []
            for tok in line[2:].split():
                p = tok.split("/")
                tri.append((int(p[0]) - 1, int(p[2]) - 1 if len(p) > 2 and p[2] else -1))
            cur_g[1].setdefault(cur_m, []).append(tri)
        elif c == "g ": cur_g = [line[2:].strip(), {}]; groups.append(cur_g)
        elif line.startswith("usemtl "): cur_m = line[7:].strip()
    return np.array(V, np.float32), np.array(N, np.float32), [g for g in groups if g[1]]


# ------------------------------------------------------------------ PCB textures
# (body, material) -> (KiCad render file, axis of the face normal). The render is cropped to the board
# and its orientation (4 rotations x mirror) is the one whose outline best matches the face's outline.
TEXTURES = {
    ("Body1:157", "FR4_1"): ("main-top.png", 2),            # main board (ESP32), top
    ("Body2:13", "FR4_1"): ("main-bottom.png", 2),          # main board, bottom
    ("Body1:89", "FR4_(1)"): ("upper-top.png", 2),          # upper board (BMS, Hall sensor), top
    ("Body1:89", "FR4_(1)_(2)"): ("upper-bottom.png", 2),   # upper board, bottom
    ("Body1:34", "Paint_-_Metal_Flake_(Blue)"): ("side-front.png", 0, (3, False)),  # side board, outer face; symmetric
    # outline, so the orientation is fixed by hand: LEO FLY logo at the top, as on the real board
}
TEX_DIR = None          # set from the command line: folder holding the renders
TEX_MAX = 2048


def board_mask(rgb):
    r, g, b = (rgb[..., i].astype(int) for i in range(3))
    blue = (b - r) > 60
    white = (r > 225) & (g > 225) & (b > 225)
    yellow = (r > 190) & (g > 190) & (b < 140)
    ys, xs = np.nonzero(blue)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1      # the board edge is solder-mask blue
    return (blue | white | yellow)[y0:y1, x0:x1], (x0, y0, x1, y1)


def face_frame(P, axis):
    """2D in-plane coordinates of the face points: right, up as seen from the + side of the axis."""
    return {2: (P[..., 0], P[..., 1]), 0: (P[..., 1], P[..., 2]), 1: (P[..., 0], P[..., 2])}[axis]


def texture_for(P, axis, image_path, force=None):
    from PIL import Image, ImageDraw
    u, v = face_frame(P, axis)
    umin, umax, vmin, vmax = u.min(), u.max(), v.min(), v.max()
    w = 256; h = max(1, round(w * (vmax - vmin) / (umax - umin)))
    sil = Image.new("L", (w, h), 0); d = ImageDraw.Draw(sil)
    for tu, tv in zip(u, v):
        d.polygon([((a - umin) / (umax - umin) * (w - 1), (vmax - b) / (vmax - vmin) * (h - 1)) for a, b in zip(tu, tv)], fill=255)
    sil = np.array(sil) > 127
    img = Image.open(image_path).convert("RGB"); arr = np.array(img)
    mask, (x0, y0, x1, y1) = board_mask(arr)
    crop = img.crop((x0, y0, x1, y1))
    best = None
    for k in range(4):
        for flip in (False, True):
            m = np.rot90(mask, k); m = m[:, ::-1] if flip else m
            mm = np.array(Image.fromarray(m.astype(np.uint8) * 255).resize((w, h), Image.BILINEAR)) > 127
            iou = (mm & sil).sum() / max((mm | sil).sum(), 1)
            if best is None or iou > best[0]: best = (iou, k, flip)
    iou, k, flip = best
    if force: k, flip = force
    tex = crop.rotate(90 * k, expand=True)
    if flip: tex = tex.transpose(Image.FLIP_LEFT_RIGHT)
    tw, th = tex.size; s = min(1.0, TEX_MAX / max(tw, th))
    if s < 1: tex = tex.resize((round(tw * s), round(th * s)), Image.LANCZOS)
    uv = lambda pts: np.stack([(face_frame(pts, axis)[0] - umin) / (umax - umin), (vmax - face_frame(pts, axis)[1]) / (vmax - vmin)], -1)
    return tex, uv, iou, (k, flip)


# ------------------------------------------------------------------ GLB
def build(obj, mtl, out, report=False):
    V, N, groups = read_obj(obj)
    kd = read_mtl(mtl)
    V = V / 10.0 / 1000.0 if np.abs(V).max() > 50 else V / 100.0   # Fusion OBJ is in cm -> metres
    names = sorted({m for _, d in groups for m in d})
    mat_index = {m: i for i, m in enumerate(names)}
    materials = []
    for m in names:
        p = pbr(m, kd.get(m, [0.7, 0.7, 0.7]))
        mat = {"name": m, "pbrMetallicRoughness": {k: p[k] for k in ("baseColorFactor", "metallicFactor", "roughnessFactor")}, "doubleSided": True}
        if p.get("transparent") or p["baseColorFactor"][3] < 1: mat["alphaMode"] = "BLEND"
        if "emissive" in p: mat["emissiveFactor"] = p["emissive"]
        materials.append(mat)

    blob, views, accessors, meshes, nodes = bytearray(), [], [], [], []
    images, textures = [], []
    def add(arr, target, comp, typ, minmax=False):
        while len(blob) % 4: blob.append(0)
        off = len(blob); blob.extend(arr.tobytes())
        views.append({"buffer": 0, "byteOffset": off, "byteLength": arr.nbytes, **({"target": target} if target else {})})
        acc = {"bufferView": len(views) - 1, "componentType": comp, "count": int(arr.shape[0]), "type": typ}
        if minmax: acc["min"] = arr.min(0).tolist(); acc["max"] = arr.max(0).tolist()
        accessors.append(acc); return len(accessors) - 1

    rows = []
    for gname, by_mat in groups:
        prims = []
        for m, tris in by_mat.items():
            t = np.array(tris, np.int64)                      # (F, 3, 2): vertex index, normal index
            pairs = t.reshape(-1, 2)
            uniq, inv = np.unique(pairs, axis=0, return_inverse=True)
            pos = V[uniq[:, 0]]
            nor = N[uniq[:, 1]] if (uniq[:, 1] >= 0).all() and len(N) else None
            idx = inv.reshape(-1).astype(np.uint32)
            attrs = {"POSITION": add(pos.astype(np.float32), 34962, 5126, "VEC3", True)}
            if nor is not None:
                nor = nor / np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-9)
                attrs["NORMAL"] = add(nor.astype(np.float32), 34962, 5126, "VEC3")
            material = mat_index[m]
            if TEX_DIR and (gname, m) in TEXTURES:
                import io
                fname, axis, *force = TEXTURES[(gname, m)]
                tex, uvf, iou, orient = texture_for(V[t[:, :, 0]], axis, f"{TEX_DIR}/{fname}", force[0] if force else None)
                attrs["TEXCOORD_0"] = add(uvf(pos).astype(np.float32), 34962, 5126, "VEC2")
                buf = io.BytesIO(); tex.save(buf, "JPEG", quality=88, optimize=True)
                while len(blob) % 4: blob.append(0)
                off = len(blob); blob.extend(buf.getvalue())
                views.append({"buffer": 0, "byteOffset": off, "byteLength": len(buf.getvalue())})
                images.append({"bufferView": len(views) - 1, "mimeType": "image/jpeg", "name": fname})
                textures.append({"source": len(images) - 1, "sampler": 0})
                base = materials[mat_index[m]]
                materials.append({"name": f"{m} ({fname})", "pbrMetallicRoughness": {"baseColorTexture": {"index": len(textures) - 1},
                                  "metallicFactor": 0.0, "roughnessFactor": 0.5}, "doubleSided": False})
                material = len(materials) - 1
                print(f"texture {fname:18s} on {gname} {m}: outline match {iou:.2f}, rotation {90 * orient[0]} deg, mirrored {orient[1]}, {tex.size[0]}x{tex.size[1]} px")
            prims.append({"attributes": attrs, "indices": add(idx, 34963, 5125, "SCALAR"), "material": material})
            if report:
                rows.append((gname, m, len(tris), pos.min(0) * 1000, pos.max(0) * 1000))
        meshes.append({"name": gname, "primitives": prims})
        nodes.append({"name": gname, "mesh": len(meshes) - 1})

    gltf = {"asset": {"version": "2.0", "generator": "site/cubesat3d.py"},
            "scene": 0, "scenes": [{"nodes": list(range(len(nodes)))}], "nodes": nodes, "meshes": meshes,
            "materials": materials, "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(blob)}]}
    if images:
        gltf.update(images=images, textures=textures, samplers=[{"magFilter": 9729, "minFilter": 9987, "wrapS": 33071, "wrapT": 33071}])
    js = json.dumps(gltf, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    while len(blob) % 4: blob.append(0)
    with open(out, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(blob)))
        f.write(struct.pack("<II", len(js), 0x4E4F534A)); f.write(js)
        f.write(struct.pack("<II", len(blob), 0x004E4942)); f.write(blob)
    if report:
        for g, m, n, lo, hi in sorted(rows, key=lambda r: -r[2]):
            print(f"{g:14s} {m:42s} {n:7d} tris  size mm {np.round(hi - lo, 1).tolist()}  min {np.round(lo, 1).tolist()}")
    print("wrote", out, len(groups), "bodies", len(names), "materials")


if __name__ == "__main__":
    for a in sys.argv:
        if a.startswith("--textures="): TEX_DIR = a.split("=", 1)[1]
    build(sys.argv[1], sys.argv[2], sys.argv[3], "--report" in sys.argv)
