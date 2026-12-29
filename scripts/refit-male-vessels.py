# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["numpy","scipy","trimesh"]
# ///
"""Bring surface veins out of the muscles they sank into, and tuck back the deep
vessels and nerves that poke through. Requires a C++17 compiler.
uv run scripts/refit-male-vessels.py

The meshes keep their IDs, points and triangles. Only positions and normals
change. The originals stay in the source files, so every run starts from the
same points. Lengths in millimeters, x to his left, y up, z forward.
"""

import gzip
import json
import runpy
from pathlib import Path

import numpy as np
import trimesh
from scipy import ndimage as nd
from scipy.sparse import coo_matrix, diags
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree

geo = runpy.run_path(str(Path(__file__).with_name("build-male-geometry.py")))
shoulder = runpy.run_path(str(Path(__file__).with_name("refit-male-shoulder.py")), run_name="shapes")
Grid, models, atlas, mesh = geo["Grid"], geo["models"], geo["atlas"], geo["mesh"]
FILE = "male-vessel-refits.bin"
# file, positions, normals, indices, vertices, index count
ORIGINAL = {
    "FJ3483": ("body-14", 15680, 17144, 17876, 122, 492),
    "FJ3564": ("body-14", 881696, 885896, 887996, 350, 2064),
    "FJ2103": ("body-7", 2396248, 2437300, 2457828, 3421, 19824),
    "FJ2145": ("body-7", 3157136, 3197840, 3218192, 3392, 19818),
    "FJ2121": ("body-7", 2766196, 2787772, 2798560, 1798, 10776),
    "FJ2176": ("body-7", 3777372, 3798948, 3809736, 1798, 10776),
    "FJ2233": ("body-8", 932116, 936940, 939352, 402, 2400),
    "FJ2285": ("body-8", 1748840, 1753676, 1756096, 403, 2406),
    "FJ2045": ("body-7", 1558640, 1562024, 1563716, 282, 1422),
    "FJ2065": ("body-7", 1733468, 1756472, 1767976, 1917, 11490),
    "FJ2130": ("body-7", 2902040, 2924936, 2936384, 1908, 11436),
    "FJ2076": ("body-7", 1934188, 1938844, 1941172, 388, 2310),
    "FJ2150": ("body-7", 3297464, 3302156, 3304504, 391, 2328),
    "ZA:nerve-lateral-pectoral-r": ("zanatomy-nerves-male", 915228, 922788, 926568, 630, 3720),
}
SOLID = ("muscular", "skeletal")


def smoothstep(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def window(y, lo, hi, soft):
    """One between two heights, with a smooth change at both ends."""
    return smoothstep((y - lo) / soft) * smoothstep((hi - y) / soft)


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
        self.start = self.raw[first].astype(float) * 1000
        self.v = self.start.copy()

    def mesh(self):
        good = (self.f != np.roll(self.f, 1, 1)).all(1)
        return trimesh.Trimesh(self.v, self.f[good], process=False)

    def pack(self):
        """Points that stay keep their exact source position and shading."""
        moved = np.linalg.norm(self.v - self.start, axis=1) > 0.02
        touched = np.zeros(len(self.v), bool)
        touched[self.f[moved[self.f].any(1)]] = True
        at = np.where(moved[self.link, None], self.v[self.link] / 1000, self.raw).astype("<f4")
        smooth = np.rint(self.mesh().vertex_normals.clip(-1, 1) * 32767).astype("<i2")
        shade = np.where(touched[self.link, None], smooth[self.link], self.shade).astype("<i2")
        return at, shade, self.corners.astype("<u4"), moved


class Skeleton:
    """Rings of a branching tube, 2 mm apart, linked along its branches."""

    def __init__(self, part, step=2.0):
        m = part.mesh()
        e, v = m.edges_unique, part.start
        size = np.linalg.norm(v[e[:, 0]] - v[e[:, 1]], axis=1)
        link = coo_matrix((size, (e[:, 0], e[:, 1])), shape=(len(v),) * 2)
        # Some nerves are several tubes laid end to end. Measure each from its top.
        _, piece = connected_components(link, False)
        tops = [np.flatnonzero(piece == i)[np.argmax(v[piece == i, 1])] for i in np.unique(piece)]
        far = dijkstra(link, False, indices=tops)
        far = np.where(np.isfinite(far), far, 0).sum(0) + 10000.0 * piece
        q, face = trimesh.sample.sample_surface(m, max(20000, int(m.area * 12)), seed=0)
        bary = trimesh.triangles.points_to_barycentric(m.triangles[face], q)
        along = (far[m.faces[face]] * bary).sum(1)
        band = np.floor(along / step).astype(int)
        # Split a band where two branches run at the same distance.
        pairs = cKDTree(q).query_pairs(0.7, output_type="ndarray")
        pairs = pairs[band[pairs[:, 0]] == band[pairs[:, 1]]]
        _, ring = connected_components(coo_matrix((np.ones(len(pairs)), pairs.T), shape=(len(q),) * 2), False)
        big = np.bincount(ring) > 25
        q, band, ring = q[big[ring]], band[big[ring]], np.unique(ring[big[ring]], return_inverse=True)[1]
        k = ring.max() + 1
        count = np.bincount(ring)
        at = np.stack([np.bincount(ring, x) for x in q.T], 1) / count[:, None]
        level = np.zeros(k, int)
        level[ring] = band
        # Each ring continues the nearest one a little closer to the start.
        links = []
        for i in range(k):
            j = np.flatnonzero((level < level[i]) & (level >= level[i] - 3))
            d = np.linalg.norm(at[j] - at[i], axis=1) + 0.5 * (level[i] - level[j])
            if not len(j):  # The top of a piece joins the piece it touches.
                j = np.flatnonzero(level // 5000 != level[i] // 5000)
                d = np.linalg.norm(at[j] - at[i], axis=1)
            if len(j) and d.min() < 8:
                links.append((i, j[d.argmin()]))
        i, j = np.array(links).T
        link = coo_matrix((np.ones(2 * len(i)), (np.r_[i, j], np.r_[j, i])), shape=(k, k)).tocsr()
        self.mean = diags(1 / np.maximum(1, np.asarray(link.sum(1)).ravel())) @ link
        for _ in range(3):
            at += 0.5 * (self.mean @ at - at)
        self.at = at
        reach = np.linalg.norm(q - at[ring], axis=1)
        self.radius = np.array([np.median(reach[ring == i]) for i in range(k)])
        self.radius = np.minimum(self.radius, 1.3 * np.median(self.radius))

    def carry(self, part, u):
        """Points follow the rings near them, so a tube bends and keeps its width."""
        near, i = cKDTree(self.at).query(part.start, k=min(12, len(self.at)))
        w = np.exp(-0.5 * ((near - near[:, :1]) / 2.0) ** 2)
        part.v = part.start + (w[:, :, None] * u[i]).sum(1) / w.sum(1)[:, None]


def body(lo, hi, step, close, systems, extra):
    """Signed distance to the outside of the muscles and bones in a box.
    Grooves narrower than twice `close` count as inside."""
    grid = Grid(lo, hi, step)
    for p in atlas["parts"]:
        a, b = np.array(p["bounds"]) * 1000
        wanted = p["system"] in systems or p["id"] in extra
        if wanted and (a < hi).all() and (b > lo).all():
            grid.add(mesh(p["id"]))
    solid = grid.blocked > 0
    if close:
        wide = np.pad(solid, int(close / step) + 2)
        wide = nd.distance_transform_edt(~wide) * step <= close
        wide = nd.distance_transform_edt(wide) * step > close
        pad = int(close / step) + 2
        solid |= wide[pad:-pad, pad:-pad, pad:-pad]
    grid.blocked[:] = solid
    return grid.finish(True)


def settle(part, zone, side, margin, close=3.0, limit=25.0, systems=SOLID, extra=(), pin=None, snug=False, rounds=900):
    """Smallest smooth shift that brings a tube outside the muscles (side = 1)
    or under their surface (side = -1), inside a zone of its course. A snug tube
    keeps the same height everywhere. A pin sets the shift of chosen rings."""
    bones = Skeleton(part)
    q = bones.at
    want = zone(q)
    active = want > 0.01
    lo, hi = q[active].min(0) - limit, q[active].max(0) + limit
    grid = body(lo, hi, 0.5, close, systems, extra)
    u = np.zeros_like(q)
    target = bones.radius + margin
    for i in range(rounds):
        u += 0.5 * (bones.mean @ u - u)
        u *= (want > 0)[:, None]
        at = q + u
        d = side * grid.sample(at)
        d[~active] = 99
        push = side * grid.gradient(at)
        push /= np.linalg.norm(push, axis=1)[:, None] + 1e-9
        lack = np.clip(target * smoothstep(want) - d, 0, 0.5) * (want > 0.5)
        if snug:
            lack += np.clip(target - d, -0.5, 0) * (want > 0.5)
        u += (0.6 * lack)[:, None] * push * active[:, None]
        if pin:
            u[pin[0](q)] = pin[1]
    for _ in range(20):
        u += 0.5 * (bones.mean @ u - u)
    bones.carry(part, u)
    left = np.clip(target - side * grid.sample(q + u), 0, None)[want > 0.95]
    print(f"  short of its place by up to {left.max():.2f} mm, median {np.median(left):.2f}")
    return part


def withdraw(part, start=10.0, end=22.5):
    """The branch left the kidney and came out through the back wall. Shorten it
    along its own course, so that it ends inside the kidney."""
    old = shoulder["course"](part)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(old, axis=0), axis=1))]
    new = np.where(s < start, s, start + (s - start) * (end - start) / (s[-1] - start))
    line = np.stack([np.interp(new, s, x) for x in old.T], 1)
    a, b = shoulder["frames"](old), shoulder["frames"](old)
    b = np.stack([np.interp(new, s, x) for x in b.T], 1)
    b /= np.linalg.norm(b, axis=1)[:, None]
    at = shoulder["place"](old, part.v)

    def on(path):
        return np.stack([np.interp(at, s, x) for x in path.T], 1)

    ta, tb = on(a), on(b)
    ta /= np.linalg.norm(ta, axis=1)[:, None]
    tb /= np.linalg.norm(tb, axis=1)[:, None]
    v = on(line) + shoulder["turn"](ta, tb, part.v - on(old))
    part.v = np.where((at < start)[:, None], part.v, v)
    return part


# Where each structure should lie on the muscles, or under them.
def heights(lo, hi, soft):
    return lambda q: window(q[:, 1], lo, hi, soft)


def on_surface(lo, hi, soft=14, margin=0.35, snug=False):
    return lambda p: settle(p, heights(lo, hi, soft), 1, margin, snug=snug)


def off_tibia(side):
    """The lower end keeps its joint with the dorsalis pedis artery, which starts
    just in front of the bone."""
    pin = (lambda q: q[:, 1] < 87, np.array([1.2 * side, -1.0, 3.0]))
    return lambda p: settle(p, heights(60, 122, 10), 1, -0.4, close=0, systems=("skeletal",), pin=pin)


def under_tract(tract, side):
    """Slide the artery straight inward until it passes deep to the tract."""

    def job(part):
        bones, band = Skeleton(part), mesh(tract)
        q = bones.at
        start = np.c_[np.full(len(q), side * 200.0), q[:, 1:]]
        hit, ray, _ = band.ray.intersects_location(start, np.tile([-side, 0.0, 0.0], (len(q), 1)))
        inner = np.full(len(q), np.inf)
        np.minimum.at(inner, ray, side * hit[:, 0])
        need = np.clip(side * q[:, 0] - (inner - bones.radius - 0.3), 0, 6)
        shift = need.copy()
        for _ in range(60):
            shift = np.maximum(shift + 0.5 * (bones.mean @ shift - shift), need)
        for _ in range(4):
            shift += 0.5 * (bones.mean @ shift - shift)
        bones.carry(part, np.outer(shift, [-side, 0.0, 0.0]))
        return part

    return job


def under_pectoralis(p):
    return settle(p, lambda q: smoothstep((q[:, 2] - 28) / 10), -1, 0.9, close=1.5)


def behind_thyroid(side, x, z, low):
    """Lean the open upper end of the common carotid back, out of the thyroid
    lobe, to meet the upper part from import-zanatomy-neck.py. It starts above the
    loop of the recurrent laryngeal nerve on the right."""

    def job(part):
        back = smoothstep((part.v[:, 1] - low) / (1450 - low))
        out = smoothstep((part.v[:, 1] - 1430) / 20)
        part.v = part.v + np.c_[side * x * out, 0 * out, z * back]
        return part

    return job


JOBS = {
    "FJ3483": behind_thyroid(1, 4.0, -7.0, 1414),
    "FJ3564": behind_thyroid(-1, 6.0, -13.0, 1426),
    "FJ2103": on_surface(452, 862, margin=-1.5, snug=True),
    "FJ2145": on_surface(452, 862, margin=-1.5, snug=True),
    "FJ2121": on_surface(215, 420),
    "FJ2176": on_surface(215, 420),
    "FJ2233": on_surface(1100, 1322),
    "FJ2285": on_surface(1100, 1322),
    "FJ2045": withdraw,
    "FJ2065": off_tibia(1),
    "FJ2130": off_tibia(-1),
    "FJ2076": under_tract("FJ1423M", 1),
    "FJ2150": under_tract("FJ1423", -1),
    "ZA:nerve-lateral-pectoral-r": under_pectoralis,
}


def ship(parts):
    """Point the entries in atlas.json at one small file with the refits."""
    path = models / "atlas.json"
    atlas = json.loads(path.read_text())
    url = "/models/" + FILE
    index = next((i for i, c in enumerate(atlas["chunks"]) if c["url"] == url), len(atlas["chunks"]))
    data = bytearray()

    def append(array):
        data.extend(bytes(-len(data) % 4))
        data.extend(array.tobytes())
        return len(data) - array.nbytes

    for key, part in parts.items():
        v, n, f, moved = part.pack()
        p = next(p for p in atlas["parts"] if p["id"] == key)
        p |= {"chunk": index, "positions": append(v), "normals": append(n), "indices": append(f)}
        p["bounds"] = [v.min(0).astype(float).tolist(), v.max(0).astype(float).tolist()]
    packed = gzip.compress(bytes(data), mtime=0)
    (models / (FILE + ".gz")).write_bytes(packed)
    chunk = {"url": url, "bytes": len(data), "gzip": url + ".gz", "gzipBytes": len(packed)}
    atlas["chunks"][index : index + 1] = [chunk]
    path.write_text(json.dumps(atlas, ensure_ascii=False, separators=(",", ":")))
    print(FILE, len(data), "bytes,", len(packed), "gzipped")


def fit():
    parts = {}
    for key, job in JOBS.items():
        print(next(p["name"] for p in atlas["parts"] if p["id"] == key))
        part = parts[key] = job(Part(key))
        far = np.linalg.norm(part.v - part.start, axis=1)
        before = trimesh.Trimesh(part.start, part.mesh().faces, process=False).volume
        print(f"  {(far > 0.02).sum()} of {len(far)} points moved, up to {far.max():.2f} mm, volume x{part.mesh().volume / before:.3f}")
    return parts


if __name__ == "__main__":
    ship(fit())
