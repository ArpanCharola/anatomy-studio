# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["numpy","scipy","trimesh"]
# ///
"""Refit the cephalic veins and the origin of the clavicular deltoid.
Requires a C++17 compiler.
uv run scripts/refit-male-shoulder.py

These BodyParts3D meshes keep their IDs, points and triangles. Only positions and
normals change. The originals stay in the source files, so every run starts from
the same points. Lengths in millimeters, x to the body's left, y up, z forward.
"""

import gzip
import json
import runpy
from pathlib import Path

import numpy as np
import trimesh
from scipy import ndimage as nd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree

geo = runpy.run_path(str(Path(__file__).with_name("build-male-geometry.py")))
mesh, Grid, models, atlas = geo["mesh"], geo["Grid"], geo["models"], geo["atlas"]
FILE = "male-shoulder-refits.bin"
# file, positions, normals, indices, vertices, index count
ORIGINAL = {
    "FJ2220": ("body-8", 685284, 715812, 731076, 2544, 15096),
    "FJ2272": ("body-8", 1502976, 1533216, 1548336, 2520, 14928),
    "FJ1468M": ("body-3", 2397992, 2423708, 2436568, 2143, 4500),
    "FJ1468": ("body-3", 2341980, 2367432, 2380160, 2121, 4458),
}
SIDES = {
    1: {"vein": "FJ2220", "deltoid": "FJ1468M", "clavicle": "FJ3237"},
    -1: {"vein": "FJ2272", "deltoid": "FJ1468", "clavicle": "FJ3362"},
}

# The left groove between pectoralis major and deltoid, from level sections of both.
GUIDE = [
    (110.5, 1402.4, 7.8),
    (114, 1401.3, 9),
    (118, 1400.2, 10.2),
    (123, 1398, 12.5),
    (129, 1395, 14),
    (136, 1391, 15),
    (142, 1386, 16),
    (149, 1379, 18),
    (156, 1371, 19.5),
    (162, 1363, 20),
    (170, 1355, 19),
    (178, 1347, 16),
    (185, 1339, 13),
    (191, 1329, 8),
]


def smoothstep(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


class Part:
    def __init__(self, key):
        name, p, n, i, count, size = ORIGINAL[key]
        b = gzip.open(models / f"{name}.bin.gz").read()
        self.raw = np.frombuffer(b, "<f4", count * 3, p).reshape(-1, 3)
        self.shade = np.frombuffer(b, "<i2", count * 3, n).reshape(-1, 3)
        self.corners = np.frombuffer(b, "<u4", size, i).reshape(-1, 3)
        _, first, link = np.unique(self.raw, axis=0, return_index=True, return_inverse=True)
        self.link = link.reshape(-1)
        self.f = self.link[self.corners]
        self.v = self.raw[first].astype(float) * 1000
        self.start = self.v.copy()

    def mesh(self):
        good = (self.f != np.roll(self.f, 1, 1)).all(1)
        return trimesh.Trimesh(self.v, self.f[good], process=False)

    def pack(self, reshade):
        """Points that stay keep their exact source position and shading."""
        moved = (self.v != self.start).any(1)
        touched = np.zeros(len(self.v), bool)
        touched[self.f[moved[self.f].any(1)]] = reshade
        at = np.where(moved[self.link, None], self.v[self.link] / 1000, self.raw).astype("<f4")
        smooth = np.rint(self.mesh().vertex_normals.clip(-1, 1) * 32767).astype("<i2")
        shade = np.where(touched[self.link, None], smooth[self.link], self.shade).astype("<i2")
        return at, shade, self.corners.astype("<u4"), moved


def around(lo, hi, wanted, step=0.4):
    grid = Grid(lo, hi, step)
    for p in atlas["parts"]:
        a, b = np.array(p["bounds"]) * 1000
        if wanted(p) and (a < hi).all() and (b > lo).all():
            grid.add(mesh(p["id"]))
    return grid.finish(True)


def course(part, step=2.0):
    """Middle line of a tube from its upper end, with the place of every point."""
    m = part.mesh()
    e = m.edges_unique
    size = np.linalg.norm(part.v[e[:, 0]] - part.v[e[:, 1]], axis=1)
    link = coo_matrix((size, (e[:, 0], e[:, 1])), shape=(len(part.v),) * 2)
    far = dijkstra(link, False, indices=int(np.argmax(part.v[:, 1])))
    q, face = trimesh.sample.sample_surface(m, 60000, seed=0)
    along = far[m.faces[face]].mean(1)
    used = np.isfinite(along)
    q, along = q[used], along[used]
    for _ in range(4):
        edges = np.arange(0, along.max() + step, step)
        n = np.histogram(along, edges)[0]
        c = np.stack([np.histogram(along, edges, weights=x)[0] for x in q.T], 1)[n > 0] / n[n > 0, None]
        c = nd.gaussian_filter1d(c, 1.5, axis=0, mode="nearest")
        along, line = place(c, q), c
    return line


def place(line, q):
    """Distance along a line of the point nearest to each q."""
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    fine = np.linspace(0, s[-1], int(s[-1] / 0.1))
    dense = np.stack([np.interp(fine, s, x) for x in line.T], 1)
    i = cKDTree(dense).query(q)[1]
    way = np.gradient(dense, fine, axis=0)[i]
    return fine[i] + ((q - dense[i]) * way).sum(1).clip(-0.1, 0.1)


def frames(line):
    t = nd.gaussian_filter1d(np.gradient(line, axis=0), 1.5, axis=0, mode="nearest")
    return t / np.linalg.norm(t, axis=1)[:, None]


def turn(a, b, w):
    """Rotate w by the smallest turn that takes direction a to b."""
    axis, c = np.cross(a, b), (a * b).sum(1)[:, None]
    return w * c + np.cross(axis, w) + axis * (axis * w).sum(1)[:, None] / (1 + c)


def reroute(side):
    """Bring the vein out of clavicular pectoralis major into the groove beside
    deltoid. It passes the outer edge of pectoralis to its old junction."""
    names = SIDES[side]
    part = Part(names["vein"])
    old = course(part)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(old, axis=0), axis=1))]
    last = 190.0  # Below this length the vein keeps its old course.
    rest = old[(s > 140) & (s < last)]
    guide = np.vstack([np.array(GUIDE) * [side, 1, 1], rest])
    new, zone = old.copy(), s < last
    g = np.r_[0, np.cumsum(np.linalg.norm(np.diff(guide, axis=0), axis=1))]
    new[zone] = np.stack([np.interp(s[zone] / last * g[-1], g, x) for x in guide.T], 1)
    span = np.vstack([new[s < last + 20], old[s < last + 20]])
    solid = around(span.min(0) - 12, span.max(0) + 12, lambda p: p["system"] in ("muscular", "skeletal", "arterial"))
    hold = 1 - smoothstep((s - last + 15) / 30)
    hold *= smoothstep(s / 12)  # The end lies along the inside of the axillary vein.
    for _ in range(600):
        # Even out the bends, rest on the muscles, then leave them the nearest way.
        pull = (np.roll(new, 1, 0) + np.roll(new, -1, 0)) / 2 - new
        new[1:-1] += (0.5 * hold[:, None] * pull)[1:-1]
        gap = 3.2 - solid.sample(new)
        push = solid.gradient(new)
        push /= np.linalg.norm(push, axis=1)[:, None] + 1e-9
        amount = np.clip(gap, 0, 1.0) * hold * smoothstep((s - 10) / 10)
        step = amount[:, None] * push
        step[:, 2] -= 0.12 * (gap < 0) * hold * smoothstep((s - 14) / 12) * (1 - smoothstep((s - 90) / 30))
        new += 0.6 * nd.gaussian_filter1d(step, 1.0, axis=0) 
    a, b = frames(old), frames(new)
    at = place(old, part.v)
    near = at < last + 40

    def on(line):
        return np.stack([np.interp(at, s, x) for x in line.T], 1)

    ta, tb = on(a), on(b)
    ta /= np.linalg.norm(ta, axis=1)[:, None]
    tb /= np.linalg.norm(tb, axis=1)[:, None]
    v = on(new) + turn(ta, tb, part.v - on(old))
    shift = np.linalg.norm(on(new) - on(old), axis=1)
    keep = ~near | (shift < 1e-3)
    part.v = np.where(keep[:, None], part.v, v)
    return part, old, new


def seat(side):
    """Tuck the upper edge of deltoid just under the surface of the clavicle.
    The two lay within half a millimeter and showed through each other."""
    names = SIDES[side]
    part = Part(names["deltoid"])
    bone = mesh(names["clavicle"])
    bone.merge_vertices()
    near, d, face = trimesh.proximity.closest_point(bone, part.v)
    out = bone.face_normals[face]
    d = np.where(((part.v - near) * out).sum(1) < 0, -d, d)
    share = 1 - smoothstep((d - 0.6) / 0.6)
    sink = np.minimum(d, -0.6)
    part.v = part.v + out * ((sink - d) * share)[:, None]
    return part


def ship(parts):
    """Point the entries in atlas.json at one small file with the refits."""
    path = models / "atlas.json"
    atlas = json.loads(path.read_text())
    url = "/models/" + FILE
    index = next((i for i, c in enumerate(atlas["chunks"]) if c["url"] == url), len(atlas["chunks"]))
    names = {p["id"]: p["name"] for p in atlas["parts"]}
    data = bytearray()

    def append(array):
        data.extend(bytes(-len(data) % 4))
        data.extend(array.tobytes())
        return len(data) - array.nbytes

    for key, part in parts.items():
        # Deltoid moves about a millimeter, so its source shading still fits.
        v, n, f, moved = part.pack("cephalic" in names[key])
        p = next(p for p in atlas["parts"] if p["id"] == key)
        p |= {"chunk": index, "positions": append(v), "normals": append(n), "indices": append(f)}
        p["bounds"] = [v.min(0).astype(float).tolist(), v.max(0).astype(float).tolist()]
        far = np.linalg.norm(part.v - part.start, axis=1)
        print(f"{p['name']}: {moved.sum()} of {len(moved)} points moved, up to {far.max():.2f} mm")
    packed = gzip.compress(bytes(data), mtime=0)
    (models / (FILE + ".gz")).write_bytes(packed)
    chunk = {"url": url, "bytes": len(data), "gzip": url + ".gz", "gzipBytes": len(packed)}
    atlas["chunks"][index : index + 1] = [chunk]
    path.write_text(json.dumps(atlas, ensure_ascii=False, separators=(",", ":")))
    print(FILE, len(data), "bytes,", len(packed), "gzipped")


if __name__ == "__main__":
    parts = {}
    for side, names in SIDES.items():
        parts[names["vein"]] = reroute(side)[0]
        parts[names["deltoid"]] = seat(side)
    ship(parts)
