"""CubeSat accelerometer: Fusion OBJ export -> GLB for the web viewer.

    python3 site/cubesat3d.py <Cubesat.obj> <Cubesat.mtl> <out.glb> [--textures=<folder of KiCad renders>] [--report]

One glTF node per OBJ group (Fusion body), one primitive per material used in it.
Materials are chosen per part (see BODIES and PRESETS): the export keeps Fusion's appearance names but not
the appearances. PCB faces get the KiCad renders as textures."""
import json, re, struct, sys
import numpy as np

# ------------------------------------------------------------------ materials
# Fusion's appearances don't survive the export: the MTL only carries a diffuse colour, sometimes not even the one in
# the appearance name. So every part gets a material chosen for what it really is, in linear colour (glTF) from sRGB.
def lin(c):
    c = np.asarray(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).round(4).tolist()


ALU = {"color": lin([0.9, 0.91, 0.92]), "metal": 0.8, "rough": 0.38}     # raw machined 6061, silver from every angle
PRESETS = {     # appearance family -> material
    "aluminum": ALU,
    "steel": {"color": lin([0.75, 0.75, 0.76]), "metal": 1.0, "rough": 0.3},
    "chrome": {"color": lin([0.9, 0.9, 0.9]), "metal": 1.0, "rough": 0.12},
    "nickel": {"color": lin([0.85, 0.83, 0.78]), "metal": 1.0, "rough": 0.2},
    "nylon": {"color": lin([0.22, 0.22, 0.23]), "metal": 0.0, "rough": 0.85},        # MJF nylon, dark grey
    "rubber": {"color": lin([0.12, 0.12, 0.13]), "metal": 0.0, "rough": 0.8},
    "kapton": {"color": lin([0.82, 0.48, 0.12]), "metal": 0.0, "rough": 0.35},     # opaque: only the oil and tank are see-through
    "fr4": {"color": lin([0.12, 0.25, 0.75]), "metal": 0.0, "rough": 0.45},
    "led": {"color": lin([0.92, 0.92, 0.95]), "metal": 0.0, "rough": 0.3},
    "green": {"color": lin([0.55, 0.78, 0.5]), "metal": 0.0, "rough": 0.6},            # battery wrap
    "white": {"color": lin([0.92, 0.92, 0.9]), "metal": 0.0, "rough": 0.5},
    "flake": {"color": lin([0.12, 0.25, 0.75]), "metal": 0.0, "rough": 0.45},
    "clear": {"color": lin([0.92, 0.95, 1.0]), "metal": 0.0, "rough": 0.05, "alpha": 0.1},
}
BODIES = {      # specific parts, by Fusion body
    "Body1:5": {"color": lin([0.96, 0.96, 0.93]), "metal": 0.0, "rough": 0.35},           # the spring, white POM-C
    "Body1:3": {"color": lin([0.88, 0.87, 0.83]), "metal": 0.55, "rough": 0.3},          # the magnet, nickel-plated NdFeB (less mirror, so it reads inside the tank)
    "Body1:4": {"color": lin([1.0, 0.8, 0.22]), "metal": 0.0, "rough": 0.05, "alpha": 0.2},   # the oil, golden as in the photo
    "Body1:1": PRESETS["clear"], "Body1:2": PRESETS["clear"],                             # PMMA tank halves
    "Reeljoint": {"color": lin([0.16, 0.16, 0.17]), "metal": 0.0, "rough": 0.75},        # TPU 60A seal
    "Body1:34": PRESETS["fr4"],                                                          # side board body
    "Body1:158": PRESETS["fr4"],                                                         # main board body
}


# plain names for the parts the viewer treats specially (three.js strips ":" from node names)
ROLES = {"Body1:5": "spring", "Body1:3": "magnet", "Body1:4": "oil", "Body1:1": "tank-lower", "Body1:2": "tank-upper"}


# the seven LED light pipes on the side board, top to bottom, coloured as in the section render
LED = lambda rgb: {"color": lin(rgb), "metal": 0.0, "rough": 0.3, "emissive": [round(c * 0.35, 3) for c in lin(rgb)]}
RED, YELLOW, GREEN, BLUE = LED([0.9, 0.12, 0.1]), LED([0.95, 0.85, 0.1]), LED([0.2, 0.8, 0.2]), LED([0.25, 0.3, 0.9])
LEDS = {"Body1:41": RED, "Body1:40": YELLOW, "Body1:36": GREEN, "Body1:35": BLUE, "Body1:37": GREEN, "Body1:38": YELLOW, "Body1:39": RED}


def material_for(body, name):
    if body in LEDS and "steel" not in name.lower(): return LEDS[body]     # the legs stay steel
    if body in BODIES: return BODIES[body]
    n = name.lower()
    m = re.match(r"opaque\((\d+),(\d+),(\d+)\)", n)
    if m: return {"color": lin([int(x) / 255 for x in m.groups()]), "metal": 0.0, "rough": 0.55}
    for key, words in (("aluminum", ("aluminum", "aluminium")), ("chrome", ("chrome",)), ("nickel", ("nickel",)),
                       ("steel", ("steel",)), ("nylon", ("nylon",)), ("rubber", ("rubber",)), ("kapton", ("kapton", "polymide")),
                       ("fr4", ("fr4",)), ("led", ("led",)), ("green", ("green",)), ("white", ("white",)), ("flake", ("flake",)),
                       ("clear", ("acrylic", "polycarbonate", "glass"))):
        if any(w in n for w in words): return PRESETS[key]
    return {"color": lin([0.6, 0.6, 0.6]), "metal": 0.0, "rough": 0.6}


def gltf_material(name, spec):
    m = {"name": name, "pbrMetallicRoughness": {"baseColorFactor": [*spec["color"], spec.get("alpha", 1.0)],
         "metallicFactor": spec["metal"], "roughnessFactor": spec["rough"]}, "doubleSided": True}
    if spec.get("alpha", 1.0) < 1: m["alphaMode"] = "BLEND"
    if "emissive" in spec: m["emissiveFactor"] = spec["emissive"]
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


def label(mask):
    """Connected components (8-neighbour) of a boolean image, on a 2x downsample, without scipy."""
    small = mask[::2, ::2]
    h, w = small.shape
    parent = np.arange(h * w)
    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]; i = parent[i]
        return i
    idx = np.arange(h * w).reshape(h, w)
    for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
        a = small[: h - dy, max(0, -dx): w - max(0, dx)] & small[dy:, max(0, dx): w - max(0, -dx) if dx < 0 else w][:, : w - abs(dx)]
        ia = idx[: h - dy, max(0, -dx): w - max(0, dx)][a]; ib = idx[dy:, max(0, dx):][:, : w - abs(dx)][a] if dx >= 0 else idx[dy:, : w + dx][a]
        for i, j in zip(ia.tolist(), ib.tolist()):
            ri, rj = find(i), find(j)
            if ri != rj: parent[ri] = rj
    roots = np.array([find(i) for i in range(h * w)]).reshape(h, w)
    roots[~small] = -1
    _, lab = np.unique(roots, return_inverse=True); lab = lab.reshape(h, w)
    lab = lab - lab[~small].min() if (~small).any() else lab + 1    # background -> 0
    lab[~small] = 0
    return np.kron(lab, np.ones((2, 2), int))[: mask.shape[0], : mask.shape[1]]


def board_mask(rgb):
    r, g, b = (rgb[..., i].astype(int) for i in range(3))
    blue = (b - r) > 60
    white = (r > 225) & (g > 225) & (b > 225)
    yellow = (r > 190) & (g > 190) & (b < 140)
    # bounds of the board = the largest connected area of solder-mask blue; small blue bits outside the board
    # (the axis gizmo in a KiCad screenshot) are ignored
    lab = label(blue)
    big = np.argmax(np.bincount(lab.ravel())[1:]) + 1
    ys, xs = np.nonzero(lab == big)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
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
    _, vid = np.unique(np.round(V * 1e4).astype(np.int64), axis=0, return_inverse=True); vid = vid.ravel()

    def open_edges(gname, by_mat):
        """Edges not shared by exactly two triangles: 0 for a closed solid."""
        T = vid[np.concatenate([np.array(t)[:, :, 0] for t in by_mat.values()])]
        e = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), axis=1)
        return int((np.unique(e, axis=0, return_counts=True)[1] != 2).sum())

    kd = read_mtl(mtl)
    V = V / 10.0 / 1000.0 if np.abs(V).max() > 50 else V / 100.0   # Fusion OBJ is in cm -> metres
    materials, mat_cache = [], {}
    def mat_index(body, name):
        spec = material_for(body, name)
        key = json.dumps(spec, sort_keys=True)
        if key not in mat_cache:
            mat_cache[key] = len(materials); materials.append(gltf_material(name if body not in BODIES else body, spec))
        return mat_cache[key]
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
            material = mat_index(gname, m)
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
                materials.append({"name": f"{m} ({fname})", "pbrMetallicRoughness": {"baseColorTexture": {"index": len(textures) - 1},
                                  "metallicFactor": 0.0, "roughnessFactor": 0.5}, "doubleSided": False})
                material = len(materials) - 1
                print(f"texture {fname:18s} on {gname} {m}: outline match {iou:.2f}, rotation {90 * orient[0]} deg, mirrored {orient[1]}, {tex.size[0]}x{tex.size[1]} px")
            prims.append({"attributes": attrs, "indices": add(idx, 34963, 5125, "SCALAR"), "material": material})
            if report:
                rows.append((gname, m, len(tris), pos.min(0) * 1000, pos.max(0) * 1000))
        meshes.append({"name": gname, "primitives": prims})
        node = {"name": ROLES.get(gname, gname), "mesh": len(meshes) - 1}
        if open_edges(gname, by_mat) > 50:
            node["extras"] = {"cap": False}     # not a closed solid: the viewer won't fill its section
        nodes.append(node)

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
    print("wrote", out, len(groups), "bodies", len(materials), "materials")


if __name__ == "__main__":
    for a in sys.argv:
        if a.startswith("--textures="): TEX_DIR = a.split("=", 1)[1]
    build(sys.argv[1], sys.argv[2], sys.argv[3], "--report" in sys.argv)
