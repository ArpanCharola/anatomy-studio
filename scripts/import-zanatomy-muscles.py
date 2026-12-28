# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["numpy","scipy","trimesh","fast-simplification"]
# ///
"""Register Z-Anatomy temporalis and latissimus dorsi to the male bones.
Run after import-zanatomy-muscles-source.py. Requires a C++17 compiler.
uv run scripts/import-zanatomy-muscles.py /tmp/muscles.npz

Temporalis takes one similarity transform from twelve skull bones. For
latissimus dorsi, each trunk bone is fitted by itself and a smooth field carries
those moves to the muscle. Small shifts then clear neighbors and skin.
"""

import gzip
import json
import runpy
import sys
from pathlib import Path

import fast_simplification
import numpy as np
import trimesh
from scipy import ndimage as nd
from scipy.interpolate import RBFInterpolator
from scipy.spatial import cKDTree

geo = runpy.run_path(str(Path(__file__).with_name("build-male-geometry.py")))
mesh, Grid, models = geo["mesh"], geo["Grid"], geo["models"]
source = np.load(sys.argv[1])
prefix = "ZA:muscle-"
filename = "zanatomy-muscles-male.bin"

skull = {
    "Frontal bone": 3200,
    "Occipital bone": 3309,
    "Sphenoid bone": 3394,
    "Mandible": 3289,
    "Temporal bone.l": 3281,
    "Temporal bone.r": 3386,
    "Parietal bone.l": 3274,
    "Parietal bone.r": 3380,
    "Zygomatic bone.l": 3287,
    "Zygomatic bone.r": 3392,
    "Maxilla.l": 3269,
    "Maxilla.r": 3375,
}
ribs = "First Second Third Fourth Fifth Sixth Seventh Eighth Ninth Tenth Eleventh Twelfth"
rib_ids = {
    "l": [3228, 3229, 3230, 3231, 3232, 3233, 3234, 3235, 3236, 3225, 3226, 3227],
    "r": [3334, 3336, 3338, 3340, 3342, 3344, 3346, 3347, 3348, 3330, 3331, 3332],
}
thoracic = [3158, 3160, 3163, 3166, 3169, 3171, 3173, 3174, 3175, 3154, 3155, 3156]
trunk = {f"Vertebra T{i + 1}": k for i, k in enumerate(thoracic)}
trunk |= {f"Vertebra L{i + 1}": k for i, k in enumerate([3157, 3159, 3162, 3165, 3168])}
trunk |= {"Sacrum": 3393, "Hip bone.l": 3288, "Hip bone.r": 3152}
trunk |= {"Scapula.l": 3279, "Scapula.r": 3384, "Humerus.l": 3262, "Humerus.r": 3368}
for s, ids in rib_ids.items():
    trunk |= {f"{n} rib.{s}": k for n, k in zip(ribs.split(), ids)}


def donor(name):
    m = trimesh.Trimesh(source[name], source[name + "-f"], process=False)
    if m.is_watertight and m.volume < 0:
        m.invert()
    return m


def points(m, step, seed=0):
    """Repeatable, area-weighted surface samples."""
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


def centers(pairs):
    a = [donor(k).bounds.mean(0) for k in pairs]
    b = [mesh(k).bounds.mean(0) for k in pairs.values()]
    t = similarity(np.array(a), np.array(b))
    e = np.linalg.norm(move(t, np.array(a)) - b, axis=1)
    print("bone centers", len(a), "scale %.4f, RMS %.2f mm" % (t[0], (e**2).mean() ** 0.5))
    return t


def fit_bone(name, key, t):
    """Trimmed closest-point fit of one donor bone to its counterpart."""
    p, q = points(donor(name), 2.5), points(mesh(key), 0.8, 1)
    tree = cKDTree(q)
    for _ in range(40):
        d, i = tree.query(move(t, p))
        near = d <= np.quantile(d, 0.9)
        t = similarity(p[near], q[i[near]])
    return t


head = centers(skull)
body = centers(trunk)
upper = {"Vertebra T1", "Vertebra T2", "Vertebra T3"}
upper |= {f"{n} rib.{s}" for n in ("First", "Second") for s in "lr"}
start, shift = [], []
for name, key in trunk.items():
    if name in upper:
        continue
    t = fit_bone(name, key, body)
    p = points(donor(name), 5, 2)
    start.append(move(body, p))
    shift.append(move(t, p) - start[-1])
field = RBFInterpolator(
    np.vstack(start), np.vstack(shift), kernel="linear", neighbors=120, smoothing=3
)


# The skin is a double wall with small openings. Close them by 4 mm to tell
# inside from outside, then use the smoothed depth for the outward direction.
skin = mesh(2810)
wall = Grid(skin.bounds[0] - 30, skin.bounds[1] + 30, 2.0)
wall.add(skin)
far = nd.distance_transform_edt(wall.blocked == 0, sampling=2.0)
air = nd.label(far > 4)[0]
inside = nd.distance_transform_edt(air != air[0, 0, 0], sampling=2.0) > 4
assert 5e7 < inside.sum() * 8 < 1e8
depth = nd.distance_transform_edt(inside, sampling=2.0)
depth -= nd.distance_transform_edt(~inside, sampling=2.0)
slope = np.gradient(nd.gaussian_filter(depth, 3))


def outward(x):
    q = ((x - wall.lo) / wall.step - 0.5).T
    n = -np.stack([nd.map_coordinates(g, q, order=1) for g in slope], 1)
    return n / (np.linalg.norm(n, axis=1)[:, None] + 1e-9)


sp, si = trimesh.sample.sample_surface(skin, int(skin.area / 1.2), seed=0)
sn = skin.face_normals[si] * np.sign(skin.volume)
outer = (sn * outward(sp)).sum(1) > 0.3
sp, sn = np.asarray(sp)[outer], sn[outer]
skin_tree = cKDTree(sp)


def beyond_skin(v):
    _, j = skin_tree.query(v, 8)
    return ((v[:, None] - sp[j]) * sn[j]).sum(2).mean(1)


def envelope(v, at, need, radius):
    """Largest nearby need, fading smoothly with distance."""
    out = np.zeros(len(v))
    v, at = v.astype("f4"), at.astype("f4")
    for a in range(0, len(v), 200):
        d2 = ((v[a : a + 200, None] - at[None]) ** 2).sum(2)
        out[a : a + 200] = (need * np.exp(-d2 / (2 * radius**2))).max(1)
    return out


def clear(m, keys, direction, radius, step, cap):
    """Shift a muscle outward (1) or inward (-1) until it leaves its neighbors."""
    lo, hi = m.bounds + [[-12], [12]]
    own, other = Grid(lo, hi, step), Grid(lo, hi, step)
    own.add(m)
    for k in keys:
        n = mesh(k)
        if (n.bounds[0] < hi).all() and (n.bounds[1] > lo).all():
            other.add(n)
    shared = np.argwhere((own.blocked > 0) & (other.blocked > 0))
    if not len(shared):
        return
    p = (shared + 0.5) * step + lo
    n = outward(p) * direction
    need = np.full(len(p), 0.3)
    for grid, sign in ((other, 1), (own, -1)):
        going = np.ones(len(p), bool)
        for d in np.arange(step / 2, cap, step / 2):
            q = np.floor((p + sign * d * n - lo) / step).astype(int)
            going &= grid.blocked[tuple(q.clip(0, np.array(grid.shape) - 1).T)] > 0
            need[going] += step / 2
    keep = np.unique((p // (2 * step)).astype(int), axis=0, return_index=True)[1]
    amount = envelope(m.vertices, p[keep], need[keep].clip(0, cap), radius)
    e = m.edges_unique
    count = np.bincount(e.ravel(), minlength=len(amount))
    for _ in range(4):
        near = np.bincount(e[:, 0], amount[e[:, 1]], len(amount))
        near += np.bincount(e[:, 1], amount[e[:, 0]], len(amount))
        amount = (amount + near / count) / 2
    m.vertices += outward(m.vertices) * direction * amount[:, None]


def tuck(m, radius, gap=0.8):
    """Bring any part near or beyond the skin back under it."""
    for _ in range(4):
        need = beyond_skin(m.vertices) + gap
        high = need > 0
        if not high.any():
            break
        amount = envelope(m.vertices, m.vertices[high], need[high], radius)
        m.vertices -= outward(m.vertices) * amount[:, None]


# Same-side serratus posterior inferior, iliocostalis, longissimus thoracis and
# serratus anterior lie deep to latissimus dorsi. It attaches to the lower ribs, so
# they are left out.
deep = [1541, 1526, 1527, 1528, 1535, 1459]
entries, groups = [], []
for s, side, m_ in (("l", "left", "M"), ("r", "right", "")):
    m = donor("Temporalis muscle." + s)
    m.vertices = move(head, m.vertices)
    if s == "l":  # Only the left side of the frontal bone differs from the donor.
        clear(m, [3200, 3274], 1, 3, 0.6, 2)
    tuck(m, 2.5)
    entries.append((f"{prefix}temporalis-{s}", f"{side.title()} temporalis", m))

    m = donor("Latissimus dorsi muscle." + s)
    v = move(body, m.vertices)
    m = trimesh.Trimesh(*fast_simplification.simplify(v + field(v), m.faces, target_count=9000))
    under = [f"FJ{k}{m_}" for k in deep]
    over = [f"FJ{k}{m_}" for k in (1520, 1521, 1554)]
    for cap in (8, 3):
        clear(m, under, 1, 7, 1, cap)
        clear(m, over, -1, 8, 1, cap)
    tuck(m, 6)
    entries.append((f"{prefix}latissimus-dorsi-{s}", f"{side.title()} latissimus dorsi", m))
for key, name in (("temporalis", "Temporalis"), ("latissimus-dorsi", "Latissimus dorsi")):
    items = [k for k, _, _ in entries if k.startswith(prefix + key)]
    groups.append((prefix + key, name, items))

data = bytearray()


def append(array):
    data.extend(bytes(-len(data) % 4))
    offset = len(data)
    data.extend(array.tobytes())
    return offset


atlas_path = models / "atlas.json"
atlas = json.loads(atlas_path.read_text())
old = [p for p in atlas["parts"] if p["id"].startswith(prefix)]
atlas["triangles"] -= sum(p["indexCount"] // 3 for p in old)
for k in ("parts", "concepts"):
    atlas[k] = [p for p in atlas[k] if not p["id"].startswith(prefix)]
url = "/models/" + filename
index = next((i for i, c in enumerate(atlas["chunks"]) if c["url"] == url), len(atlas["chunks"]))
for key, name, m in entries:
    v = (m.vertices / 1000).astype("<f4")
    f = m.faces.astype("<u4")
    check = trimesh.Trimesh(v, f, process=False)
    assert check.is_volume and check.area_faces.min() > 0, (key, check.is_watertight, check.volume)
    assert beyond_skin(v * 1000.0).max() < 0, key
    normals = np.rint(check.vertex_normals.clip(-1, 1) * 32767).astype("<i2")
    record = {"id": key, "name": name, "system": "muscular", "conceptId": key, "chunk": index}
    record |= {"positions": append(v), "normals": append(normals), "indices": append(f)}
    record |= {"vertexCount": len(v), "indexCount": f.size}
    record["bounds"] = [v.min(0).tolist(), v.max(0).tolist()]
    atlas["parts"].append(record)
    atlas["concepts"].append({"id": key, "name": name, "elements": [key]})
    atlas["triangles"] += len(f)
    print(name, len(f), "triangles, %.1f mL" % (check.volume * 1e6))
atlas["concepts"] += [{"id": k, "name": n, "elements": e} for k, n, e in groups]
packed = gzip.compress(bytes(data), mtime=0)
(models / (filename + ".gz")).write_bytes(packed)
chunk = {"url": url, "bytes": len(data), "gzip": url + ".gz", "gzipBytes": len(packed)}
atlas["chunks"][index : index + 1] = [chunk]
atlas_path.write_text(json.dumps(atlas, ensure_ascii=False, separators=(",", ":")))
print(filename, len(data), "bytes,", len(packed), "gzipped")
