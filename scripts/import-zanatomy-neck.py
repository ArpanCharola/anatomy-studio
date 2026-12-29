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
those moves to the vessels. Their ends then meet ours, and small shifts clear
the neighbors. Lengths in millimeters, x to his left, y up, z forward.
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
source = np.load(sys.argv[1])
FILE = "zanatomy-neck-male.bin"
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


def end(key, top, depth=(1.0, 7.0)):
    """Center, direction and radius of one of our vessels near its open end."""
    m = mesh(key)
    q = np.asarray(trimesh.sample.sample_surface(m, 40000, seed=0)[0])
    y = q[:, 1].max() - q[:, 1] if top else q[:, 1] - q[:, 1].min()
    cut = [q[(y > lo) & (y < lo + 1.5)] for lo in np.arange(*depth, 1.0)]
    c = np.array([x.mean(0) for x in cut])
    r = np.median([np.median(np.linalg.norm((x - x.mean(0))[:, [0, 2]], axis=1)) for x in cut])
    return c, r


def ease(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def pull(line, target, reach, first=True):
    """Bring one end of a line to a point and fade the shift along the line."""
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    s = s if first else s[-1] - s
    return line + (1 - ease(s / reach))[:, None] * (target - line[0 if first else -1])


def shifted(line, first, last):
    """Move a line so both ends arrive, sharing the change along its length."""
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    w = (s / s[-1])[:, None]
    return line + (1 - w) * (first - line[0]) + w * (last - line[-1])


def at_height(line, y):
    return np.array([np.interp(y, line[:, 1], line[:, k]) for k in range(3)])


FIRM = ("skeletal", "respiratory", "digestive")


def surroundings(lo, hi, systems):
    """Signed distance to the parts of some systems, positive outside them."""
    grid = Grid(lo, hi, 0.5)
    for p in atlas["parts"]:
        x, y = np.array(p["bounds"]) * 1000
        if p["system"] in systems and (x < hi).all() and (y > lo).all():
            grid.add(mesh(p["id"]))
    return grid.finish(True)


def through(line, stops, side):
    """Bend a line toward a few points on the left side, given as height, x and z.
    The change between them is smooth, and the ends stay."""
    from scipy.interpolate import PchipInterpolator

    stops = np.array(stops, float)
    y = line[:, 1]
    at = np.array([at_height(line, h) for h in stops[:, 0]])
    want = np.c_[side * stops[:, 1], stops[:, 0], stops[:, 2]]
    order = np.r_[y[0], stops[:, 0], y[-1]]
    d = np.vstack([np.zeros(3), want - at, np.zeros(3)])
    out = line.copy()
    for k in (0, 2):
        out[:, k] += PchipInterpolator(order, d[:, k])(y.clip(order[0], order[-1]))
    return out


def settle(q, radii, fork, firm, rounds=400):
    """Keep artery, branch and vein off bone, cartilage and airway and hold them
    apart, with the smallest smooth shift from their course. The ends stay."""
    base = [x.copy() for x in q]
    u = [np.zeros_like(x) for x in q]
    for _ in range(rounds):
        for i, line in enumerate(base):
            v = u[i]
            v[1:-1] += 0.5 * ((v[:-2] + v[2:]) / 2 - v[1:-1])
            at = line + v
            g = firm.gradient(at)
            g[:, 1] = 0
            g /= np.linalg.norm(g, axis=1)[:, None] + 1e-9
            v += 0.4 * np.clip(radii[i] + 0.3 - firm.sample(at), 0, 1)[:, None] * g
            for j in range(len(q)):
                if i == j:
                    continue
                other = base[j] + u[j]
                d, k = cKDTree(other).query(at)
                need = radii[i] + radii[j][k] + 0.3 - d
                if {i, j} == {0, 1}:
                    # The two carotids leave one trunk, so they part gradually.
                    need *= ease((np.linalg.norm(at - fork, axis=1) - 8) / 12) * (at[:, 1] > fork[1])
                away = at - other[k]
                away[:, 1] = 0
                away /= np.linalg.norm(away, axis=1)[:, None] + 1e-9
                v += 0.3 * np.clip(need, 0, 1)[:, None] * away
            v[0] = v[-1] = 0
    return [x + v for x, v in zip(base, u)]


def neck(side):
    s, word = (1, "Left") if side == "l" else (-1, "Right")
    lower = {"l": ("FJ3483", "FJ3485", "FJ1682M"), "r": ("FJ3564", "FJ3585", "FJ1682")}[side]
    (ca, ra), (cj, rj) = end(lower[0], True, (2, 6)), end(lower[1], True, (2, 6))
    ci, ri = end(lower[2], False, (1.5, 6))
    common, r1 = tube(word + " common carotid artery")
    inner, r2 = tube("Internal carotid artery." + side)
    outer, r3 = tube("External carotid artery." + side)
    vein, r4 = tube("Internal jugular vein." + side)
    vein, r4 = vein[::-1], r4[::-1]
    # The common and internal carotid form one line from cut end to cut end.
    fork = inner[0].copy()
    low, high = common[:, 1] > ca[-1][1], inner[:, 1] < ci[-1][1]
    line, size = np.vstack([common[low], inner[high][1:]]), np.r_[r1[low], r2[high][1:]]
    line, size = even(shifted(line, ca[-1], ci[-1]), size)
    top = int(np.argmax(vein[:, 1] > 1571))  # Mouth of the jugular foramen.
    up = (vein[:, 1] > cj[-1][1]) & (np.arange(len(vein)) <= top)
    vein = vein[up]
    vein, r4 = even(vein + (1 - ease((vein[:, 1] - cj[-1][1]) / 45))[:, None] * (cj[-1] - vein[0]), r4[up])
    # Artery behind the thyroid lobe, vein on its outer side.
    # The artery passes the outer side of the thyroid lobe and in front of the
    # phrenic nerve. The right lobe is larger and reaches higher.
    course = {
        "l": ([(1457, 26.5, 0.5), (1467, 31.7, 1), (1478, 32.5, -1), (1487, 30.5, -4), (1495, 28.8, -4.5), (1505, 31, 0.5)],
              [(1463, 28.8, 14.5), (1474, 35, 5), (1486, 37.6, -9), (1497, 36.5, -10.5), (1505, 35, -9), (1516, 33.5, -10.5), (1530, 31.5, -13)]),
        "r": ([(1457, 26.5, 0.5), (1467, 31.5, 1.5), (1480, 33.8, -2), (1494, 32, -5), (1505, 32.5, 0)],
              [(1463, 28.3, 14.5), (1474, 35.5, 5), (1486, 39, -7.5), (1497, 38.5, -9.5), (1505, 37.5, -9.5), (1516, 35, -11), (1530, 32, -13)]),
    }[side]  # fmt: skip
    line, vein = through(line, course[0], s), through(vein, course[1], s)
    fork = at_height(line, fork[1])
    # Our internal carotid runs forward of the donor, close behind the jaw. The
    # external carotid starts in front of it and passes to its outer side.
    outer = outer + fork - outer[0]
    outer = through(outer, [(1508, 27.8, 5), (1516, 29, 10), (1530, 30.5, 11), (1540, 33.5, 9), (1550, 35.5, 5.5),
                            (outer[-1, 1] - 0.5, 36.5, 3)], s)
    outer, r3 = even(outer[:-1], r3[:-1])
    # Widths meet those of our cut ends.
    t = np.linspace(0, len(line) - 1, len(line))
    size = size + (ra - size[0]) * (1 - ease(t / 20)) + (ri - size[-1]) * (1 - ease((t[-1] - t) / 12))
    r4 = r4 + (rj - r4[0]) * (1 - ease(np.arange(len(r4)) / 20))
    q, radii = [line, outer, vein], [size, r3, r4]
    lo = np.vstack(q).min(0) - 14
    hi = np.vstack(q).max(0) + 14
    q = settle(q, radii, fork, surroundings(lo, hi, FIRM))
    split = int(np.argmin(np.linalg.norm(q[0] - at_height(q[0], fork[1]), axis=1)))
    return q, radii, split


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


if __name__ == "__main__":
    entries, joined = [], {}
    mates = {"l": ("FJ3483", "FJ1682M", "FJ3485"), "r": ("FJ3564", "FJ1682", "FJ3585")}
    for side, word in (("l", "Left"), ("r", "Right")):
        (line, outer, vein), (size, r3, r4), split = neck(side)
        pieces = (
            ("common-carotid", "common carotid artery", "arterial", line[: split + 2], size[: split + 2], mates[side][0]),
            ("internal-carotid", "internal carotid artery", "arterial", line[split:], size[split:], mates[side][1]),
            ("external-carotid", "external carotid artery", "arterial", outer, r3, None),
            ("internal-jugular", "internal jugular vein", "venous", vein, r4, mates[side][2]),
        )
        for slug, name, system, path, radius, mate in pieces:
            key = f"ZA:neck-{slug}-{side}"
            path, radius = even(path, radius, 1.5)
            entries.append((key, f"{word} {name}", system, geo["tube"](path, radius, SIDES)))
            if mate:
                joined[key] = mate
            s = np.linalg.norm(np.diff(path, axis=0), axis=1).sum()
            print(f"{word} {name}: {s:.0f} mm long, radius {radius[0]:.1f} to {radius[-1]:.1f}")
    publish(entries, joined)
