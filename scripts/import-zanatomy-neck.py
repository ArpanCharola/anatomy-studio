# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["numpy","scipy","trimesh"]
# ///
"""Fill the gap in the carotid arteries and internal jugular veins of the neck.
Run after import-zanatomy-neck-source.py. Requires a C++17 compiler.
uv run scripts/import-zanatomy-neck.py /tmp/neck.npz

The BodyParts3D common carotids and jugulars stop halfway up the neck, and its
internal carotids start under the skull. Z-Anatomy has whole vessels. Each donor
bone and cartilage of the neck is fitted to ours, and a smooth field carries
those moves to the vessels. The donor gives the widths, the height of the fork
and the way through the skull. In between, each vessel takes the smoothest
course that joins our cut ends and clears its neighbors, and the cut ends of our
own vessels bend with it. Lengths in millimeters, x to the body's left, y up, z forward.
"""

import gzip
import json
import runpy
import sys
from pathlib import Path

import numpy as np
import trimesh
from scipy import ndimage as nd
from scipy.interpolate import RBFInterpolator
from scipy.spatial import cKDTree

here = Path(__file__).parent
geo = runpy.run_path(str(here / "build-male-geometry.py"))
mesh, Grid, models, atlas = geo["mesh"], geo["Grid"], geo["models"], geo["atlas"]
shoulder = runpy.run_path(str(here / "refit-male-shoulder.py"), run_name="shapes")
source = np.load(sys.argv[1])
FILE = "zanatomy-neck-male.bin"
OWN_FILE = "male-neck-refits.bin"
SIDES = 12
bones = {
    "Mandible": 3289, "Occipital bone": 3309, "Sphenoid bone": 3394, "Hyoid bone": 2772,
    "Thyroid cartilage": 2808, "Cricoid cartilage": 2769, "Atlas (C1)": 3176, "Axis (C2)": 3177,
    "Vertebra C3": 3161, "Vertebra C4": 3164, "Vertebra C5": 3167, "Vertebra C6": 3170,
    "Vertebra C7": 3172, "Vertebra T1": 3158, "Vertebra T2": 3160,
    "Temporal bone.l": 3281, "Temporal bone.r": 3386, "Clavicle.l": 3237, "Clavicle.r": 3362,
    "First rib.l": 3228, "First rib.r": 3334,
}  # fmt: skip


def donor(name):
    return trimesh.Trimesh(source[name], source[name + "-f"], process=False)


def points(m, step, seed=0):
    n = max(300, int(m.area / step**2))
    return np.asarray(trimesh.sample.sample_surface(m, n, seed=seed)[0])


def similarity(a, b):
    ca, cb = a.mean(0), b.mean(0)
    u, d, v = np.linalg.svd((b - cb).T @ (a - ca))
    k = np.diag([1, 1, np.sign(np.linalg.det(u @ v))])
    r = u @ k @ v
    s = (d * np.diag(k)).sum() / ((a - ca) ** 2).sum()
    return s, r, cb - s * r @ ca


def move(t, x):
    return t[0] * x @ t[1].T + t[2]


a = np.array([donor(k).bounds.mean(0) for k in bones])
b = np.array([mesh(k).bounds.mean(0) for k in bones.values()])
whole = similarity(a, b)
print("scale %.4f, landmark RMS %.2f mm" % (whole[0], (((move(whole, a) - b) ** 2).sum(1).mean()) ** 0.5))
start, shift = [], []
for name, key in bones.items():
    p, q = points(donor(name), 2), points(mesh(key), 0.8, 1)
    tree, t = cKDTree(q), whole
    t = (t[0], t[1], t[2] + mesh(key).bounds.mean(0) - move(t, donor(name).bounds.mean(0)[None])[0])
    for _ in range(40):
        d, i = tree.query(move(t, p))
        near = d <= np.quantile(d, 0.9)
        t = similarity(p[near], q[i[near]])
    print(f"  {name}: {np.median(tree.query(move(t, p))[0]):.2f} mm")
    x = points(donor(name), 5, 2)
    start.append(move(whole, x))
    shift.append(move(t, x) - start[-1])
field = RBFInterpolator(np.vstack(start), np.vstack(shift), kernel="linear", neighbors=150, smoothing=5)


def tube(name):
    """Center line and radius of a donor vessel in our frame."""
    rings = source[name].reshape(-1, SIDES, 3)
    line = rings.mean(1)
    radius = np.linalg.norm(rings - line[:, None], axis=2).mean(1) * whole[0]
    keep = np.r_[True, np.linalg.norm(np.diff(line, axis=0), axis=1) > 0.05]
    line = move(whole, line[keep])
    return line + field(line), radius[keep]


def even(line, radius, step=1.0):
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    t = np.linspace(0, s[-1], int(s[-1] / step) + 1)
    return np.stack([np.interp(t, s, x) for x in line.T], 1), np.interp(t, s, radius)


def ease(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def at_height(line, y):
    return np.stack([np.interp(y, line[:, 1], line[:, k]) for k in range(3)], -1)


# Our own vessels, read from their original files, so every run starts equal.
# file, positions, normals, indices, vertices, index count
OURS = {
    "FJ3483": ("body-14", 15680, 17144, 17876, 122, 492),
    "FJ3564": ("body-14", 881696, 885896, 887996, 350, 2064),
    "FJ1682M": ("body-5", 2391176, 2393852, 2395192, 223, 1266),
    "FJ1682": ("body-5", 2382200, 2384840, 2386160, 220, 1254),
    "FJ3485": ("body-14", 32672, 34520, 35444, 154, 816),
    "FJ3585": ("body-14", 1128208, 1130044, 1130964, 153, 678),
}


class Own(shoulder["Part"]):
    """One of our vessels with its middle line, one point per millimeter of height."""

    def __init__(self, key):
        shoulder["ORIGINAL"][key] = OURS[key]
        super().__init__(key)
        q = np.asarray(trimesh.sample.sample_surface(self.mesh(), 80000, seed=0)[0])
        lo, hi = np.ceil(q[:, 1].min() + 1.5), np.floor(q[:, 1].max() - 1.5)
        y = np.arange(lo, hi + 1)
        c = []
        for h in y:
            near = q[abs(q[:, 1] - h) < 1.5]
            c.append(near.mean(0) if len(near) else [np.nan] * 3)
        c = np.array(c)
        c[:, 1] = y
        for k in (0, 2):
            c[:, k] = nd.gaussian_filter1d(c[:, k], 2, mode="nearest")
        self.line = c

    def width(self, y, share=0.5):
        """Radius across the vessel at one height, by quantile of its surface."""
        q = np.asarray(trimesh.sample.sample_surface(self.mesh(), 80000, seed=0)[0])
        q = q[abs(q[:, 1] - y) < 1.5]
        t = at_height(self.line, y + 2) - at_height(self.line, y - 2)
        t /= np.linalg.norm(t)
        d = q - at_height(self.line, y)
        return np.quantile(np.linalg.norm(d - (d @ t)[:, None] * t, axis=1), share)

    def follow(self, new):
        """Carry the vessel to a new middle line and keep its thickness."""
        y = self.line[:, 1]
        target = at_height(new, y)
        gone = np.linalg.norm(target - self.line, axis=1)
        a, b = shoulder["frames"](self.line), shoulder["frames"](target)
        h = self.v[:, 1].clip(y[0], y[-1])

        def on(table):
            return np.stack([np.interp(h, y, x) for x in table.T], 1)

        ta, tb = on(a), on(b)
        ta /= np.linalg.norm(ta, axis=1)[:, None]
        tb /= np.linalg.norm(tb, axis=1)[:, None]
        v = on(target) + shoulder["turn"](ta, tb, self.v - on(self.line))
        keep = np.interp(h, y, gone) < 0.02
        self.v = np.where(keep[:, None], self.v, v)


def around(lo, hi, wanted):
    grid = Grid(lo, hi, 0.5)
    for p in atlas["parts"]:
        x, y = np.array(p["bounds"]) * 1000
        if wanted(p) and (x < hi).all() and (y > lo).all():
            grid.add(mesh(p["id"]))
    return grid


def beyond_muscle(lo, hi, side):
    """Sternocleidomastoid and platysma with everything on their outer side, so
    the way out of the muscle always leads inward."""
    names = ("sternocleidomastoid", "platysma")
    grid = around(lo, hi, lambda p: any(n in p["name"].lower() for n in names))
    nx, ny, nz = grid.shape
    x = grid.lo[0] + (np.arange(nx) + 0.5) * grid.step
    z = grid.lo[2] + (np.arange(nz) + 0.5) * grid.step
    X, Z = np.meshgrid(x, z, indexing="ij")
    # Look outward from the spine side of the airway, one degree at a time.
    R, A = np.hypot(X, Z + 12), np.degrees(np.arctan2(Z + 12, side * X))
    a = np.round(A).astype(int) + 180
    for j in range(ny):
        hit = grid.blocked[:, j] > 0
        first = np.full(362, np.inf)
        np.minimum.at(first, a[hit], R[hit])
        first = nd.minimum_filter1d(first, 3)
        # Behind the muscle there is only fat and skin, so carry its depth on.
        known = np.flatnonzero(np.isfinite(first))
        if len(known):
            first = np.interp(np.arange(362), known, first[known])
        grid.blocked[:, j] = R >= first[a]
    return grid.finish(True)


def cloud(keys):
    """Points on thin nerves and ducts that the vessels must clear."""
    out = []
    for file in ("thorax-fit.json", "male-thorax-nerves.json"):
        book = json.loads((geo["root"] / "app" / file).read_text())
        raw = geo["read_chunk"](models / Path(book["chunk"]["url"]).name)
        for p in book["parts"]:
            if p["id"] in keys:
                v = np.frombuffer(raw, "<f4", p["vertexCount"] * 3, p["positions"])
                out.append(v.reshape(-1, 3) * 1000.0)
    return cKDTree(np.vstack(out))


def solve(lines, radii, grips, fork, side, fields, thin, rounds=2500):
    """Smoothest courses that keep clear of the neighbors. Heights stay fixed.
    Bending is solved implicitly, so a push spreads along the whole vessel."""
    q = [x.copy() for x in lines]
    stiff = []
    for x, grip in zip(lines, grips):
        n = len(x)
        d = np.zeros((n - 2, n))
        i = np.arange(n - 2)
        d[i, i], d[i, i + 1], d[i, i + 2] = 1, -2, 1
        stiff.append(np.linalg.inv(np.eye(n) + STIFF * d.T @ d + np.diag(grip)))
    for _ in range(rounds):
        for i, line in enumerate(q):
            force = np.zeros_like(line)
            for f, (grid, weight, margin, most) in enumerate(fields):
                if f == 2:  # Outer muscles, by vessel.
                    weight, margin = MUSCLE[i]
                g = grid.gradient(line)
                g[:, 1] = 0
                g /= np.linalg.norm(g, axis=1)[:, None] + 1e-9
                force += weight * np.clip(radii[i] + margin - grid.sample(line), 0, most)[:, None] * g
            d, k = thin.query(line)
            away = line - thin.data[k]
            away[:, 1] = 0
            away /= np.linalg.norm(away, axis=1)[:, None] + 1e-9
            force += 12.0 * np.clip(radii[i] + 0.9 - d, 0, 2)[:, None] * away
            for j, other in enumerate(q):
                if i == j:
                    continue
                d, k = cKDTree(other).query(line)
                need = radii[i] + radii[j][k] + 0.4 - d
                away = line - other[k]
                away[:, 1] = 0
                if {i, j} == {0, 1}:
                    need *= ease((line[:, 1] - fork - 3) / 14)
                elif 2 in (i, j) and i != j:
                    # The vein keeps to the outer side of the artery in the neck.
                    away[:, 0] += side * (2 if i == 2 else -2) * (1 - ease((line[:, 1] - 1505) / 20))
                away /= np.linalg.norm(away, axis=1)[:, None] + 1e-9
                force += 1.5 * np.clip(need, 0, 2)[:, None] * away
            hold = grips[i][:, None] * lines[i]
            for k in (0, 2):
                line[:, k] = stiff[i] @ (line[:, k] + force[:, k] + hold[:, k])
        start = at_height(q[0], q[1][0, 1])
        shift = start - q[1][0]
        q[1] += shift * (1 - ease(np.arange(len(q[1])) / 12))[:, None]
    return q


def neck(side):
    s, word = (1, "Left") if side == "l" else (-1, "Right")
    keys = {"l": ("FJ3483", "FJ1682M", "FJ3485"), "r": ("FJ3564", "FJ1682", "FJ3585")}[side]
    trunk, inner, stub = (Own(k) for k in keys)
    common, r1 = tube(word + " common carotid artery")
    donor_in, r2 = tube("Internal carotid artery." + side)
    outer, r3 = tube("External carotid artery." + side)
    vein, r4 = tube("Internal jugular vein." + side)
    vein, r4 = vein[::-1], r4[::-1]
    fork = donor_in[0, 1]

    # First guess: our own middle lines, joined straight, as one vessel each.
    def joined(*pieces):
        pts = np.vstack(pieces)
        y = np.arange(pts[0, 1], pts[-1, 1] + 1)
        return at_height(pts, y)

    artery = joined(trunk.line[trunk.line[:, 1] < 1435], [[s * 30, 1480, -2]], inner.line[(inner.line[:, 1] > 1530) & (inner.line[:, 1] < 1562)])
    y = artery[:, 1]
    own_low, own_high = trunk.line[-1, 1], inner.line[0, 1]
    wide_low, wide_high = trunk.width(own_low - 3), inner.width(own_high + 3)
    donor_r = np.interp(y, np.r_[common[:, 1], donor_in[1:, 1]], np.r_[r1, r2[1:]])
    size = wide_low + (donor_r - wide_low) * ease((y - own_low) / 20)
    size += (wide_high - size) * ease((y - own_high + 14) / 16)
    turn = vein[:, 1] < 1550
    course = joined(stub.line[stub.line[:, 1] < 1440], [[s * 36, 1485, -6]], vein[turn & (vein[:, 1] > 1532)])
    yv = course[:, 1]
    top = stub.line[-1, 1]
    wide_vein = stub.width(top - 3)
    size_v = np.interp(yv, vein[turn][:, 1], r4[turn])
    size_v = wide_vein + (size_v - wide_vein) * ease((yv - top) / 25)
    yo = np.arange(np.ceil(fork) - 4, np.floor(outer[-1, 1]) + 1)
    branch = np.c_[s * np.interp(yo, [fork, 1530, 1564], [30, 31, 36.5]), yo, np.interp(yo, [fork, 1512, 1530, 1564], [-2, 7, 10, 3])]
    size_o = np.interp(yo, outer[:, 1], r3) * (0.75 + 0.25 * ease((yo - fork + 4) / 6))

    # Free in the neck, held toward our own course below and above.
    def grip(h, low, high, firm=8.0):
        return firm * np.maximum(1 - ease((h - low[0]) / (low[1] - low[0])), ease((h - high[0]) / (high[1] - high[0]))) ** 2

    grips = [
        grip(y, *LIMITS[side][0]),
        0.02 * ease((yo - 1545) / 10),
        grip(yv, *LIMITS[side][1]),
    ]
    q, radii = [artery, branch, course], [size, size_o, size_v]
    lo, hi = np.vstack(q).min(0) - 16, np.vstack(q).max(0) + 16
    fields = [
        (around(lo, hi, lambda p: p["system"] in ("skeletal", "respiratory", "digestive")).finish(True), 3.0, 0.3, 2),
        (around(lo, hi, lambda p: p["system"] == "endocrine").finish(True), 1.0, 0.0, 2),
        (beyond_muscle(lo, hi, s), 0, 0, 3),
        (around(lo, hi, lambda p: p["system"] == "muscular" and "platysma" not in p["name"] and "leidomastoid" not in p["name"]).finish(True), 0.05, -1.0, 2),
    ]
    thin = cloud({"FIT:thoracic-duct", *(f"FIT:{n}-{side}" for n in ("phrenic", "recurrent-laryngeal"))})
    q = solve(q, radii, grips, fork, s, fields, thin)
    # Above the neck the vein follows the donor through the jugular foramen. The
    # last few millimeters reach our sigmoid sinus.
    rest = vein[np.argmax(~turn):]
    end = rest[-1] + (np.array(SINUS[side]) - rest[-1])
    tail = np.vstack([rest, (rest[-1] + end) / 2, end])
    tail_r = np.r_[np.maximum(r4[np.argmax(~turn):], 1.3), 1.5, 1.7]
    q = [np.c_[nd.gaussian_filter1d(x[:, 0], 2, mode="nearest"), x[:, 1], nd.gaussian_filter1d(x[:, 2], 2, mode="nearest")] for x in q]
    # Our own vessels keep their exact place below these heights.
    for line, own, (low, _) in ((q[0], trunk, LIMITS[side][0]), (q[2], stub, LIMITS[side][1])):
        w = ease((line[:, 1] - low[0]) / 8)[:, None]
        w[line[:, 1] > low[0] + 8] = 1
        line[:] = at_height(own.line, line[:, 1]) * (1 - w) + line * w
    # The branch leaves the trunk along its own direction.
    w = (1 - ease((q[1][:, 1] - fork + 4) / 14))[:, None]
    q[1] = w * at_height(q[0], q[1][:, 1]) + (1 - w) * q[1]
    for k in (0, 2):
        q[1][:, k] = nd.gaussian_filter1d(q[1][:, k], 2, mode="nearest")
    trunk.follow(q[0])
    inner.follow(np.vstack([q[0], inner.line[inner.line[:, 1] > q[0][-1, 1]]]))
    stub.follow(q[2])
    seen = {n: g for n, g in zip(('bone', 'gland', 'outer', 'muscle'), (f[0] for f in fields))}
    return dict(fields=seen, thin=thin, own=dict(zip(keys, (trunk, inner, stub))), lines=q, radii=radii, fork=fork,
                caps=(own_low, own_high, top), tail=(tail, tail_r))


STIFF = 3000  # Resistance to bending
# Push out of the outer muscles and overlap allowed: carotid, external carotid, vein.
MUSCLE = ((0.3, -2.5), (0.6, -1.5), (0.3, -3.0))
# Heights over which our own vessels start and stop bending: artery, then vein.
LIMITS = {
    "l": (((1402, 1432), (1522, 1552)), ((1424, 1446), (1528, 1546))),
    "r": (((1420, 1440), (1522, 1552)), ((1426, 1446), (1528, 1546))),
}
SINUS = {"l": (44.2, 1575.8, -36.0), "r": (-45.6, 1575.6, -35.9)}


def publish(entries, joined):
    """Write the vessels to their own file and add them to the atlas. A piece of a
    vessel we already have joins its concepts, so both light up together."""
    path = models / "atlas.json"
    book = json.loads(path.read_text())
    url = "/models/" + FILE
    ours = {e[0] for e in entries}
    book["triangles"] += sum(len(e[3].faces) for e in entries)
    book["triangles"] -= sum(p["indexCount"] // 3 for p in book["parts"] if p["id"] in ours)
    book["parts"] = [p for p in book["parts"] if p["id"] not in ours]
    book["concepts"] = [c for c in book["concepts"] if c["id"] not in ours | {"ZA:neck-external-carotid"}]
    for c in book["concepts"]:
        c["elements"] = [k for k in c["elements"] if k not in ours]
    index = next((i for i, c in enumerate(book["chunks"]) if c["url"] == url), len(book["chunks"]))
    data = bytearray()

    def append(array):
        data.extend(bytes(-len(data) % 4))
        data.extend(array.tobytes())
        return len(data) - array.nbytes

    for key, name, system, m in entries:
        v, f = (m.vertices / 1000).astype("<f4"), m.faces.astype("<u4")
        check = trimesh.Trimesh(v, f, process=False)
        assert check.is_volume and check.area_faces.min() > 1e-13, key
        n = np.rint(check.vertex_normals.clip(-1, 1) * 32767).astype("<i2")
        mate = joined.get(key)
        concept = next(p["conceptId"] for p in book["parts"] if p["id"] == mate) if mate else key
        book["parts"].append({
            "id": key, "name": name, "system": system, "conceptId": concept,
            "chunk": index, "positions": append(v), "normals": append(n), "indices": append(f),
            "vertexCount": len(v), "indexCount": int(f.size),
            "bounds": [v.min(0).astype(float).tolist(), v.max(0).astype(float).tolist()],
        })  # fmt: skip
        if mate:
            for c in book["concepts"]:
                if mate in c["elements"] and any(w in c["name"] for w in ("carotid artery", "jugular vein")):
                    c["elements"].append(key)
        else:
            book["concepts"].append({"id": key, "name": name, "elements": [key]})
    pair = ["ZA:neck-external-carotid-l", "ZA:neck-external-carotid-r"]
    for c in book["concepts"]:
        if c["name"] == "subdivision of common carotid artery":
            c["elements"] += pair
    book["concepts"].append({"id": "ZA:neck-external-carotid", "name": "External carotid artery", "elements": pair})
    packed = gzip.compress(bytes(data), mtime=0)
    (models / (FILE + ".gz")).write_bytes(packed)
    chunk = {"url": url, "bytes": len(data), "gzip": url + ".gz", "gzipBytes": len(packed)}
    book["chunks"][index : index + 1] = [chunk]
    path.write_text(json.dumps(book, ensure_ascii=False, separators=(",", ":")))
    print(FILE, len(data), "bytes,", len(packed), "gzipped,", sum(len(e[3].faces) for e in entries), "triangles")


def ship_own(parts):
    """Our own six vessels go to a file of their own, under their own license."""
    path = models / "atlas.json"
    book = json.loads(path.read_text())
    url = "/models/" + OWN_FILE
    index = next((i for i, c in enumerate(book["chunks"]) if c["url"] == url), len(book["chunks"]))
    data = bytearray()

    def append(array):
        data.extend(bytes(-len(data) % 4))
        data.extend(array.tobytes())
        return len(data) - array.nbytes

    for key, part in parts.items():
        v, n, f, moved = part.pack(True)
        p = next(p for p in book["parts"] if p["id"] == key)
        p |= {"chunk": index, "positions": append(v), "normals": append(n), "indices": append(f)}
        p["bounds"] = [v.min(0).astype(float).tolist(), v.max(0).astype(float).tolist()]
        far = np.linalg.norm(part.v - part.start, axis=1)
        old = trimesh.Trimesh(part.start, part.mesh().faces, process=False).volume
        print(f"{p['name']}: {moved.sum()} of {len(moved)} points moved, up to {far.max():.1f} mm, volume x{part.mesh().volume / old:.3f}")
    packed = gzip.compress(bytes(data), mtime=0)
    (models / (OWN_FILE + ".gz")).write_bytes(packed)
    chunk = {"url": url, "bytes": len(data), "gzip": url + ".gz", "gzipBytes": len(packed)}
    book["chunks"][index : index + 1] = [chunk]
    path.write_text(json.dumps(book, ensure_ascii=False, separators=(",", ":")))
    print(OWN_FILE, len(data), "bytes,", len(packed), "gzipped")


def sleeve(line, radius, y, wide, narrow, up):
    """At a cut end the new tube is a hair wider and covers the old rim. Past
    it, the tube narrows and ends inside our vessel."""
    h = (line[:, 1] - y) * (1 if up else -1)  # Positive on the new side.
    cover = 1 - ease((h - 1) / 14)
    r = radius + (np.maximum(wide, radius) - radius) * cover
    return np.where(h < -2, r + (narrow - r) * ease((-2 - h) / 5), r)


if __name__ == "__main__":
    mates = {"l": ("FJ3483", "FJ1682M", "FJ3485"), "r": ("FJ3564", "FJ1682", "FJ3585")}
    done = {side: neck(side) for side in "lr"}
    ship_own({k: p for n in done.values() for k, p in n["own"].items()})
    entries, joined = [], {}
    for side, word in (("l", "Left"), ("r", "Right")):
        n = done[side]
        (artery, branch, vein), (size, r3, r4) = n["lines"], n["radii"]
        low, high, top = n["caps"]
        trunk, inner, stub = n["own"].values()
        fork = n["fork"]
        rim = {k: Own(k).width(h, 0.97) + 0.1 for k, h in zip(mates[side], (low - 1, high + 1, top - 1))}
        size = sleeve(artery, size, low, rim[mates[side][0]], 0.75 * size[0], True)
        size = sleeve(artery, size, high, rim[mates[side][1]], 0.7 * size[-1], False)
        r4 = sleeve(vein, r4, top, rim[mates[side][2]], 0.75 * r4[0], True)
        y = artery[:, 1]
        # The two carotid pieces overlap at the fork, one inside the other.
        lower, upper = (y >= low - 8) & (y <= fork + 5), (y >= fork - 5) & (y <= high + 8)
        size_low = size[lower] * (1 - 0.35 * ease((y[lower] - fork - 1) / 4))
        size_up = size[upper] * (1 - 0.35 * ease((fork - 1 - y[upper]) / 4))
        tail, tail_r = n["tail"]
        keep = vein[:, 1] >= top - 8
        whole = np.vstack([vein[keep], tail[tail[:, 1] > vein[-1, 1] + 2]])
        wide = np.r_[r4[keep], tail_r[tail[:, 1] > vein[-1, 1] + 2]]
        pieces = (
            ("common-carotid", "common carotid artery", "arterial", artery[lower], size_low, mates[side][0]),
            ("internal-carotid", "internal carotid artery", "arterial", artery[upper], size_up, mates[side][1]),
            ("external-carotid", "external carotid artery", "arterial", branch, r3, None),
            ("internal-jugular", "internal jugular vein", "venous", whole, wide, mates[side][2]),
        )
        for slug, name, system, path, radius, mate in pieces:
            key = f"ZA:neck-{slug}-{side}"
            if system == "venous":  # Round off where the solved and donor courses meet.
                path, radius = even(path, radius, 0.5)
                smooth = np.stack([nd.gaussian_filter1d(x, 3, mode="nearest") for x in path.T], 1)
                path = path + (smooth - path) * ease((path[:, 1] - path[0, 1] - 12) / 8)[:, None]
            path, radius = even(path, radius, 1.2)
            entries.append((key, f"{word} {name}", system, geo["tube"](path, radius, 14)))
            if mate:
                joined[key] = mate
            length = np.linalg.norm(np.diff(path, axis=0), axis=1).sum()
            print(f"{word} {name}: {length:.0f} mm long, radius {radius.min():.1f} to {radius.max():.1f}")
    publish(entries, joined)
