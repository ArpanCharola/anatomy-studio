# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["numpy", "scipy", "scikit-image", "trimesh", "networkx", "pillow", "fast-simplification"]
# ///
"""Build the female perineal anatomy from outlines traced on photographs of the donor.

The outlines in female-perineum-outlines.json were read from the Visible Human
Female color cryosections (avf1860a to avf1950a, 1 mm apart). The photographs
were placed on the model through the slices already used in the Section panel, and
the pubic bones line up with them. Outlines are blended between slices, smoothed
and turned into surfaces.

The donor was frozen lying down with the thighs together, which pushed the labia
forward and down. The external parts are therefore refitted to the skin of the
model: positions along the body come from the photographs, while their depth and
projection follow the model's own midline.

It also moves the lower vagina back by up to about 11 mm, where the photographs
show it, and opens it at the vestibule. Run it once on the released female files.

Usage: python scripts/trace-female-perineum.py
"""
import gzip
import hashlib
import json
from pathlib import Path

import networkx
import numpy as np
import trimesh
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from skimage import measure

HERE = Path(__file__).resolve().parent
MODELS = HERE.parent / "public" / "models"
PREFIX, URL = "FIT:peri-", "/models/female-perineum.bin"
STEP = 0.4  # mm
SLICE = 1.05  # mm of body height per slice number
X, Z = np.arange(-42, 42, STEP), np.arange(-112, 6, STEP)
outlines = json.loads((HERE / "female-perineum-outlines.json").read_text())["outlines"]
atlas = json.loads((MODELS / "atlas-female.json").read_text())


def height(n):
    return 749.4 - (n - 1905) * SLICE


def distance(outline):
    """Signed distance from one outline, negative inside."""
    fine = 4
    im = Image.new("L", (len(X) * fine, len(Z) * fine))
    ImageDraw.Draw(im).polygon([((x - X[0] + STEP / 2) / STEP * fine, (z - Z[0] + STEP / 2) / STEP * fine) for x, z in outline], fill=255)
    inside = np.array(im) > 0
    d = (ndi.distance_transform_edt(~inside) - ndi.distance_transform_edt(inside)) * STEP / fine
    return ndi.zoom(d, 1 / fine, order=1)


def blend(name, slices, close):
    """Distances at every level. `close` rounds off the two ends."""
    keys = {int(k): distance(v) for k, v in outlines[name].items()}
    ks = sorted(keys)
    out = []
    for n in slices:
        i = int(np.clip(np.searchsorted(ks, n) - 1, 0, len(ks) - 2))
        w = np.clip((n - ks[i]) / (ks[i + 1] - ks[i]), 0, 1)
        beyond = max(ks[0] - n, n - ks[-1], 0)
        out.append(keys[ks[i]] * (1 - w) + keys[ks[i + 1]] * w + beyond * close)
    return np.array(out)


def read(pid):
    part = next(p for p in atlas["parts"] if p["id"] == pid)
    data = gzip.open(MODELS / (Path(atlas["chunks"][part["chunk"]]["url"]).name.removesuffix(".gz") + ".gz")).read()
    v = np.frombuffer(data, "<f4", part["vertexCount"] * 3, part["positions"]).reshape(-1, 3).astype(float) * 1000
    return trimesh.Trimesh(v, np.frombuffer(data, "<u4", part["indexCount"], part["indices"]).reshape(-1, 3), process=False)


class Line:
    """A line in the midsagittal plane, from front to back, with depth measured into the body."""

    def __init__(self, points):
        p = np.array(points, float)
        d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
        self.length = d[-1]
        self.s = np.linspace(0, self.length, 400)
        smooth = [ndi.gaussian_filter1d(np.interp(self.s, d, p[:, k]), 18, mode="nearest") for k in (0, 1)]
        self.p = np.array(smooth).T
        t = np.gradient(self.p, axis=0)
        t /= np.linalg.norm(t, axis=1, keepdims=True)
        self.inward = np.c_[t[:, 1], -t[:, 0]]
        self.inward *= np.sign(self.inward[:, 1].sum())  # up, into the body

    def measure(self, z, y):
        q = np.c_[z, y]
        i = ((q[:, None] - self.p[None]) ** 2).sum(2).argmin(1)
        return self.s[i] / self.length, ((q - self.p[i]) * self.inward[i]).sum(1)

    def place(self, u, depth):
        at = np.clip(u, 0, 1) * self.length
        p = np.array([np.interp(at, self.s, self.p[:, k]) for k in (0, 1)]).T
        n = np.array([np.interp(at, self.s, self.inward[:, k]) for k in (0, 1)]).T
        return p + n * np.asarray(depth)[:, None]


MIDLINE = -3.9  # mm, of the donor in these photographs
# The free edge of the donor's labia majora, front to back (z, y).
DONOR = Line([(-2, 746), (-3, 743), (-6, 740), (-9.5, 737), (-12, 734), (-15, 730), (-19.5, 727), (-23, 724), (-27, 721),
              (-31, 718), (-37, 715), (-42, 712), (-49, 708), (-65, 705), (-95, 702)])


def skin_line(front, back):
    """The model's own skin along the midline, between two z positions."""
    skin = read("HRAF0003")
    cut = skin.section(plane_origin=[MIDLINE, 0, 0], plane_normal=[1, 0, 0]).vertices
    cut = cut[(cut[:, 1] > 690) & (cut[:, 1] < 800)]
    z = np.arange(front, back, -2.0)
    return Line([(k, cut[np.abs(cut[:, 2] - k) < 3][:, 1].min()) for k in z])


def fit_majora(v):
    line = skin_line(-8, -97)
    u, d = DONOR.measure(v[:, 2], v[:, 1])
    out = v.copy()
    # Both ends sink into the skin. The front end narrows toward the mons.
    project = np.interp(u, [0, 0.12, 0.4, 0.75, 1], [-5, 1.5, 7, 6.5, 0])
    nose = np.interp(u, [0, 0.1, 0.28], [0.3, 0.72, 1])
    out[:, [2, 1]] = line.place(u, 0.42 * d * nose - project)
    wide = (v[:, 0] - MIDLINE) * np.interp(u, [0, 0.35, 1], [0.72, 0.8, 0.95])
    middle = np.sign(np.median(wide)) * 11
    out[:, 0] = MIDLINE + middle + (wide - middle) * nose
    return out


def fit_minora(v, side):
    line = skin_line(-22, -92)
    u, d = DONOR.measure(v[:, 2], v[:, 1])
    lo, hi = np.percentile(u, (0.5, 99.5))
    u = (u - lo) / (hi - lo)
    a, b = np.percentile(d, (0.5, 99.5))
    out = v.copy()
    out[:, [2, 1]] = line.place(u, -4.5 * np.sin(np.pi * np.clip(u, 0, 1)) ** 0.6 + 11 * np.clip((d - a) / (b - a), 0, 1))
    # Together in front as the hood, apart behind around the vestibule.
    apart = np.interp(u, [0, 0.3, 0.5, 0.85, 1], [0, 0, 1.6, 4.2, 2.2])
    out[:, 0] = MIDLINE + (v[:, 0] - MIDLINE) * 0.75 + side * apart
    return out


def fit_clitoris(v):
    """The crura and the angle stay where the photographs place them. The body shortens to end under the hood."""
    out = v.copy()
    low = np.clip(757 - v[:, 1], 0, None)
    out[:, 1] = np.where(v[:, 1] < 757, 757 - 0.52 * low, v[:, 1])
    out[:, 2] += 0.12 * low
    return out


def fit_urethra(v):
    """Its opening reaches the vestibule."""
    out = v.copy()
    out[:, 1] -= 8.5 * np.clip((768 - v[:, 1]) / 22, 0, 1) ** 1.5
    return out


def reshape(mesh, move):
    mesh.vertices = move(np.array(mesh.vertices))
    trimesh.smoothing.filter_taubin(mesh, iterations=10)
    if mesh.volume < 0:
        mesh.invert()
    return mesh


def surface(field, slices, blur, triangles):
    field = ndi.gaussian_filter(field, blur)
    v, f, _, _ = measure.marching_cubes(field, 0)
    y = np.interp(v[:, 0], np.arange(len(slices)), [height(n) for n in slices])
    mesh = trimesh.Trimesh(np.c_[X[0] + v[:, 2] * STEP, y, Z[0] + v[:, 1] * STEP], f)
    mesh = max(mesh.split(only_watertight=False), key=lambda m: len(m.faces))
    trimesh.smoothing.filter_taubin(mesh, iterations=20)
    mesh = mesh.simplify_quadric_decimation(face_count=triangles)
    if mesh.volume < 0:
        mesh.invert()
    return mesh


levels = np.arange(1872, 1956, STEP / SLICE)
f = {k: blend(k, levels, 4.5 if "majus" in k else 1.6) for k in outlines}
clitoris = np.minimum(np.minimum(f["crus_right"], f["crus_left"]), f["clitoral_body"])
minora = np.maximum.reduce([f["minora"], 0.35 - f["clitoral_body"], 0.35 - f["majus_right"], 0.35 - f["majus_left"]])
middle = X[None, None, :] - MIDLINE
long, fine = (4, 2, 2), (1.8, 0.9, 0.9)
meshes = [
    ("clitoris", "Clitoris", "reproductive", reshape(surface(clitoris, levels, (1.4, 0.8, 0.8), 3600), fit_clitoris)),
    ("bulb-l", "Left bulb of vestibule", "reproductive", surface(f["bulb_left"], levels, long, 1400)),
    ("bulb-r", "Right bulb of vestibule", "reproductive", surface(f["bulb_right"], levels, long, 1400)),
    ("urethra", "Female urethra", "urinary", reshape(surface(f["urethra"], levels, (3, 1.5, 1.5), 1200), fit_urethra)),
    ("majus-l", "Left labium majus", "reproductive", reshape(surface(f["majus_left"], levels, long, 4000), fit_majora)),
    ("majus-r", "Right labium majus", "reproductive", reshape(surface(f["majus_right"], levels, long, 4000), fit_majora)),
    ("minus-l", "Left labium minus", "reproductive", reshape(surface(np.maximum(minora, 0.2 - middle), levels, fine, 2600), lambda v: fit_minora(v, 1))),
    ("minus-r", "Right labium minus", "reproductive", reshape(surface(np.maximum(minora, middle + 0.2), levels, fine, 2600), lambda v: fit_minora(v, -1))),
]
GROUPS = [("bulb", "Bulb of vestibule"), ("majus", "Labia majora"), ("minus", "Labia minora")]


def open_end(mesh, y):
    """Remove the closed tip below y and join the inner and outer walls around the opening."""
    v, keep, made = [list(p) for p in mesh.vertices], [], {}

    def crossing(a, b):
        key = (min(a, b), max(a, b))
        if key not in made:
            w = (y - v[a][1]) / (v[b][1] - v[a][1])
            made[key] = len(v)
            v.append([v[a][0] + w * (v[b][0] - v[a][0]), y, v[a][2] + w * (v[b][2] - v[a][2])])
        return made[key]

    for t in mesh.faces.tolist():
        above = [v[k][1] >= y for k in t]
        if all(above):
            keep.append(t)
        elif any(above):
            shape = []
            for k in range(3):
                p, q = t[k], t[(k + 1) % 3]
                if above[k]:
                    shape.append(p)
                if above[k] != above[(k + 1) % 3]:
                    shape.append(crossing(p, q))
            keep += [[shape[0], shape[k], shape[k + 1]] for k in range(1, len(shape) - 1)]
    cut = trimesh.Trimesh(v, keep)
    edges = np.sort(cut.edges, axis=1)
    _, first, count = np.unique(edges, axis=0, return_index=True, return_counts=True)
    rim = cut.edges[first[count == 1]]
    rim = rim[(np.abs(cut.vertices[rim][:, :, 1] - y) < 1e-3).all(1)]
    loops = [np.array(c) for c in networkx.connected_components(networkx.Graph(rim.tolist())) for c in [list(c)]]
    flat = [cut.vertices[k][:, [0, 2]] for k in loops]
    assert len(loops) == 2, len(loops)
    middle = min(flat, key=lambda q: np.ptp(q, 0).prod()).mean(0)
    rings = []
    for k, q in sorted(zip(loops, flat), key=lambda t: -np.ptp(t[1], 0).prod()):
        angle = np.arctan2(*(q - middle).T)
        order = np.argsort(angle)
        rings.append((k[order], angle[order]))
    (o, oa), (i, ia) = rings
    faces, a, b = [], 0, 0
    while a < len(o) or b < len(i):
        next_o = oa[a + 1] if a + 1 < len(o) else np.pi + 1 if a < len(o) else 9
        next_i = ia[b + 1] if b + 1 < len(i) else np.pi + 1 if b < len(i) else 9
        if next_o <= next_i:
            faces.append([o[a % len(o)], o[(a + 1) % len(o)], i[b % len(i)]])
            a += 1
        else:
            faces.append([i[(b + 1) % len(i)], i[b % len(i)], o[a % len(o)]])
            b += 1
    faces = np.array(faces)
    ring = trimesh.Trimesh(cut.vertices, faces, process=False)
    if ring.face_normals[:, 1].sum() > 0:  # the rim faces down
        faces = faces[:, ::-1]
    return trimesh.Trimesh(cut.vertices, np.r_[cut.faces, faces], process=False)


# The vagina, moved to the path seen in the photographs. Its top stays on the cervix.
part = next(p for p in atlas["parts"] if p["id"] == "HRAF0406")
chunk = atlas["chunks"][part["chunk"]]
data = gzip.open(MODELS / (Path(chunk["url"]).name.removesuffix(".gz") + ".gz")).read()
n = part["vertexCount"]
v = np.frombuffer(data, "<f4", n * 3, part["positions"]).reshape(-1, 3).astype(float) * 1000
if hashlib.sha256(v.astype("<f4").tobytes()).hexdigest()[:12] != "f1ef86514a0c":
    raise SystemExit("The vagina is not the source mesh. Restore the female files first.")
tri = np.frombuffer(data, "<u4", part["indexCount"], part["indices"]).reshape(-1, 3)
at = np.arange(744, 800, 4.0)
center = np.array([(lambda q: (q.min(0) + q.max(0)) / 2)(v[np.abs(v[:, 1] - y) < 3][:, [0, 2]]) for y in at])
seen_y = [742, 748, 755, 761, 767, 774, 780, 786, 792, 798]
seen = np.array([[-3, -80], [-3, -82.5], [-3, -83.5], [-2.5, -84], [-2.5, -83.5], [-3, -83], [-4, -83], [-4, -84], [-4, -86], [-2, -86]])
move = np.array([np.interp(at, seen_y, seen[:, k]) - center[:, k] for k in (0, 1)]).T
move = ndi.gaussian_filter1d(move, 1, axis=0, mode="nearest")
move *= np.clip((796 - at) / 22, 0, 1)[:, None]  # nothing moves where it meets the cervix
moved = v.copy()
moved[:, 0] += np.interp(v[:, 1], at, move[:, 0])
moved[:, 2] += np.interp(v[:, 1], at, move[:, 1])
# The source ends in a closed tip 10 mm inside the skin. Carry it down to the vestibule.
moved[:, 1] -= 16.5 * np.clip((768 - v[:, 1]) / 26, 0, 1) ** 1.5
vagina = open_end(trimesh.Trimesh(moved, tri), 731.5)
print(f"Vagina moved by up to {np.linalg.norm(moved - v, axis=1).max():.1f} mm")

raw, parts, concepts = bytearray(), [], []


def put(array):
    raw.extend(b"\0" * (-len(raw) % 4))
    raw.extend(array.tobytes())
    return len(raw) - array.nbytes


# The reshaped vagina keeps its ID and moves to the new file.
part.update({
    "chunk": len(atlas["chunks"]), "positions": put((vagina.vertices / 1000).astype("<f4")),
    "normals": put(np.rint(vagina.vertex_normals * 32767).astype("<i2")), "indices": put(vagina.faces.astype("<u4")),
    "vertexCount": len(vagina.vertices), "indexCount": int(vagina.faces.size),
    "bounds": [(vagina.vertices.min(0) / 1000).tolist(), (vagina.vertices.max(0) / 1000).tolist()],
})
for key, name, system, mesh in meshes:
    x, faces = mesh.vertices / 1000, mesh.faces
    parts.append({
        "id": PREFIX + key, "name": name, "system": system, "conceptId": PREFIX + key, "chunk": len(atlas["chunks"]),
        "positions": put(x.astype("<f4")), "normals": put(np.rint(mesh.vertex_normals * 32767).astype("<i2")), "indices": put(faces.astype("<u4")),
        "vertexCount": len(x), "indexCount": int(faces.size), "bounds": [x.min(0).tolist(), x.max(0).tolist()],
    })
    concepts.append({"id": PREFIX + key, "name": name, "elements": [PREFIX + key]})
    print(f"{name}: {len(faces)} triangles, {mesh.volume / 1000:.1f} mL, closed {mesh.is_watertight}")
for key, name in GROUPS:
    concepts.append({"id": PREFIX + key, "name": name, "elements": [p["id"] for p in parts if p["id"].startswith(PREFIX + key + "-")]})
packed = gzip.compress(bytes(raw), 9, mtime=0)
(MODELS / "female-perineum.bin.gz").write_bytes(packed)
atlas["chunks"].append({"url": URL, "bytes": len(raw), "gzip": URL + ".gz", "gzipBytes": len(packed)})
atlas["parts"] += parts
atlas["concepts"] += concepts
atlas["triangles"] = sum(p["indexCount"] // 3 for p in atlas["parts"])
(MODELS / "atlas-female.json").write_text(json.dumps(atlas, ensure_ascii=False, separators=(",", ":")))
print(f"{len(packed) / 1024:.0f} KB")
