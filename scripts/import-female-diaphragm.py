# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["numpy==2.4.6","scipy==1.17.1","trimesh==5.2.6"]
# ///
"""Approximate a female diaphragm from the female ribs, spine and adjacent organs.

Run uv run scripts/import-female-diaphragm.py --apply after importing organs.
The output is a landmark-based study aid, not a segmented muscle. One smooth
sheet passes under the lungs and heart and over the liver, spleen, stomach and
kidneys, then follows the inside of the lower ribs to the costal margin. The
central tendon and muscle slips are not modeled. No vertices from the male or
previous diaphragm participate in construction.
"""

import argparse
import gzip
import json
import re
import runpy
from pathlib import Path

read_chunk = runpy.run_path(str(Path(__file__).with_name("lib") / "read_chunk.py"))["read_chunk"]

import numpy as np
import trimesh
from scipy.interpolate import PchipInterpolator
from scipy.sparse import coo_matrix, diags
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import splu
from scipy.spatial import cKDTree

helpers = runpy.run_path(
    str(Path(__file__).with_name("import-female-bonehub-skeleton.py"))
)
models = helpers["MODELS"]
reader = helpers["AtlasReader"](models / "atlas-female.json")
ID = "FIT:diaphragm"
FILE = "diaphragm-female.bin"

# Millimeters. The sheet is a distance from CENTER along each direction.
CENTER = np.array([0, 1120, -62.0])
GAP = 2.3
STIFFNESS = 0.6
# Lower edge by direction around the body, 0 in front and 90 on the left side:
# xiphoid, costal margin, ribs 11 and 12, then beside the first lumbar vertebra.
ANGLE = [-180, -172, -164, -154, -146, -135, -120, -105, -90, -75, -60, -45, -30, -15, 0,
         15, 30, 45, 60, 75, 90, 105, 120, 135, 146, 156, 166, 172, 180]
EDGE = [1140, 1134, 1104, 1092, 1096, 1076, 1056, 1058, 1078, 1100, 1130, 1160, 1180, 1191, 1198,
        1196, 1185, 1168, 1142, 1104, 1080, 1062, 1058, 1072, 1090, 1088, 1104, 1134, 1140]


def samples(ids, step=1.0):
    """Points spread evenly over the triangles of several parts."""
    out = []
    rng = np.random.default_rng(1)
    for pid in ids:
        v, f = reader.mesh_mm(pid)
        a, b, c = v[f].transpose(1, 0, 2)
        area = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
        i = np.repeat(np.arange(len(f)), np.maximum(1, (area / step**2).astype(int)))
        s, t = rng.random((2, len(i)))
        over = s + t > 1
        s[over], t[over] = 1 - s[over], 1 - t[over]
        out.append(a[i] + s[:, None] * (b - a)[i] + t[:, None] * (c - a)[i])
    return np.vstack(out)


def parts(test):
    return [pid for pid, p in reader.parts.items() if test(pid, p["name"], p["system"])]


def pairs(f):
    return np.unique(np.sort(np.vstack([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1), axis=0)


def clip(v, f, keep, snap=0.22):
    """Cut the sheet where keep is zero. Vertices close to the cut move onto it."""
    v, keep = v.copy(), keep.copy()
    e = pairs(f)
    x = e[(keep[e[:, 0]] > 0) != (keep[e[:, 1]] > 0)]
    nearest = {}
    for (a, b), q in zip(x, keep[x[:, 0]] / (keep[x[:, 0]] - keep[x[:, 1]])):
        for i, j, z in ((a, b, q), (b, a, 1 - q)):
            if z < snap and z < nearest.get(i, (9,))[0]:
                nearest[i] = (z, j)
    moved = v.copy()
    for i, (z, j) in nearest.items():
        moved[i] = v[i] + z * (v[j] - v[i])
        keep[i] = 0
    v, points, cuts, out = moved, list(moved), {}, []

    def cut(a, b):
        k = (min(a, b), max(a, b))
        if k not in cuts:
            cuts[k] = len(points)
            points.append(v[a] + keep[a] / (keep[a] - keep[b]) * (v[b] - v[a]))
        return cuts[k]

    for face in f:
        if all(keep[i] <= 0 for i in face):
            continue
        ring = []
        for a, b in zip(face, np.roll(face, -1)):
            if keep[a] >= 0:
                ring.append(a)
            if keep[a] * keep[b] < 0:
                ring.append(cut(a, b))
        out += [[ring[0], ring[i], ring[i + 1]] for i in range(1, len(ring) - 1)]
    v, f = np.array(points), np.array(out)
    area = np.linalg.norm(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1)
    return largest(v, f[area > 1e-6])


def largest(v, f):
    e = pairs(f)
    _, label = connected_components(coo_matrix((np.ones(len(e)), e.T), shape=(len(v),) * 2), False)
    label = label[f[:, 0]]
    used, f = np.unique(f[label == np.bincount(label).argmax()], return_inverse=True)
    return v[used], f.reshape(-1, 3)


def inside(points, pid):
    """Winding number test for a closed vessel wall."""
    v, f = reader.mesh_mm(pid)
    a, b, c = v[f].transpose(1, 0, 2)
    out = np.zeros(len(points), bool)
    lo, hi = v.min(0), v.max(0)
    for i in np.nonzero(((points > lo) & (points < hi)).all(1))[0]:
        x, y, z = a - points[i], b - points[i], c - points[i]
        p, q, r = [np.linalg.norm(k, axis=1) for k in (x, y, z)]
        det = (x * np.cross(y, z)).sum(1)
        div = p * q * r + (x * y).sum(1) * r + (y * z).sum(1) * p + (z * x).sum(1) * q
        out[i] = abs(np.arctan2(det, div).sum()) > np.pi
    return out


def build():
    bones = samples(parts(lambda i, n, s: s == "skeletal" and re.search(
        r" rib |ostal|ternum|horacic vertebra|umbar vertebra", n + " ")))
    chest = samples(parts(lambda i, n, s: s == "cardiac" or s == "respiratory" and re.search(
        r"ronchopulmonary segment|ilum", n)))
    belly = samples(
        ["HRAF0474", "HRAF0475", "HRAF0809", "HRAF0810", "FIT:stomach"]
        + parts(lambda i, n, s: "cortex of kidney" in n))
    sphere = trimesh.creation.icosphere(subdivisions=5)
    u, f = np.asarray(sphere.vertices), np.asarray(sphere.faces)
    tree, n = cKDTree(u), len(u)

    def bound(points, outer):
        q = points - CENTER
        r = np.linalg.norm(q, axis=1)
        out = np.full(n, np.inf if outer else -np.inf)
        (np.minimum if outer else np.maximum).at(out, tree.query(q / r[:, None])[1], r)
        return out

    wall = bound(bones, True) - GAP
    high = np.minimum(wall, bound(chest, True) - GAP)
    low = bound(belly, False) + GAP
    # In front, the liver hangs below the ribs and out of the dome.
    low[u[:, 1] < -0.62] = -np.inf
    both = np.isfinite(high) & np.isfinite(low)
    room = np.full(n, 20.0)
    room[both] = high[both] - low[both] + 2 * GAP
    clash = both & (high < low)
    high[clash] = low[clash] = (high[clash] + low[clash]) / 2
    # Hug the ribs. Elsewhere aim for the middle of the gap.
    target, pull = np.full(n, 110.0), np.full(n, 1e-4)
    only = np.isfinite(high) & ~both
    target[only], pull[only] = high[only] - 4, 1e-3
    only = np.isfinite(low) & ~both
    target[only], pull[only] = low[only] + 3, 1e-3
    ribs = both & (wall <= high)
    target[both] = (high[both] + low[both]) / 2
    target[ribs] = np.maximum(high[ribs] - 1.5, low[ribs])
    pull[both] = 0.02
    under = u[:, 1] < -0.86
    pull[under], high[under] = 1e-4, np.inf

    e = pairs(f)
    link = coo_matrix((np.ones(2 * len(e)), (e.T.ravel(), e[:, ::-1].T.ravel())), shape=(n, n)).tocsr()
    degree = np.asarray(link.sum(1)).ravel()
    bend = diags(degree) - link
    bend = STIFFNESS * bend.T @ bend
    r = target.copy()
    for _ in range(60):
        above, below = r > high, r < low
        hold = (above | below).astype(float)
        goal = np.where(above, high, np.where(below, low, 0))
        r = splu((bend + diags(hold + pull)).tocsc()).solve(hold * goal + pull * target)
    v = CENTER + u * r[:, None]
    # Thin the sheet where the heart and liver of this reference touch.
    half = np.clip(room / 2 - 0.5, 0.35, 1.15)
    average = diags(1 / degree) @ link
    for _ in range(3):
        half = np.minimum(half, half / 2 + average @ half / 2)
    whole = cKDTree(v)

    edge = PchipInterpolator(ANGLE, EDGE)(np.degrees(np.arctan2(v[:, 0], v[:, 2] - CENTER[2])))
    # An arch in front of the aorta and spine at the twelfth thoracic vertebra.
    arch = (np.hypot((v[:, 0] - 20) / 24, (v[:, 2] + 112) / 22) - 1) * 22
    v, f = clip(v, f, np.minimum(v[:, 1] - edge, np.maximum(v[:, 1] - 1154, arch)))
    for ids, gap, lower in (
        (["HRAF0715", "HRAF0716"], 1.5, 0.4),
        (["FIT:esophagus"], 1.5, 0.4),
        (["HRAF0732"], 2.0, 2.0),
    ):
        d = cKDTree(samples(ids)).query(v)[0]
        d[np.any([inside(v, pid) for pid in ids], axis=0)] *= -1
        v, f = clip(v, f, d - np.where(v[:, 1] > 1172, gap, lower))

    # Even out the cut edges, then give the sheet its thickness.
    edges = np.vstack([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    _, idx, counts = np.unique(np.sort(edges, 1), axis=0, return_index=True, return_counts=True)
    i, j = edges[idx[counts == 1]].T
    for _ in range(12):
        old = v.copy()
        v[i] = old[i] / 2 + old[j] / 4
        v[j] += old[i] / 4
    normal = np.zeros_like(v)
    face = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    for k in range(3):
        np.add.at(normal, f[:, k], face)
    normal *= half[whole.query(v)[1]][:, None] / np.linalg.norm(normal, axis=1)[:, None]
    n = len(v)
    f = np.vstack([f, f[:, ::-1] + n, np.stack([j, i, i + n], 1), np.stack([j, i + n, j + n], 1)])
    v, f, stats = helpers["clean_and_orient_mesh"](np.vstack([v + normal, v - normal]) / 1000, f)
    print("longest edge (mm)", np.linalg.norm(v[f] - v[f[:, [1, 2, 0]]], axis=2).max() * 1000)
    print(stats)
    assert not any(stats[k] for k in ["bnd", "nm", "flip", "deg"]) and stats["vol"] > 0
    query = helpers["build_skin_sdf"](
        *reader.mesh_mm("HRAF0003"), [-180, 1000, -250], [180, 1300, 120], 2
    )
    assert query(v * 1000).max() < 0
    return v, f


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--out", type=Path, default=Path("/tmp/dome-output"))
    args = parser.parse_args()
    out = models if args.apply else args.out
    out.mkdir(parents=True, exist_ok=True)
    v, f = build()
    buffer = bytearray()

    def pack(arr):
        buffer.extend(bytes(-len(buffer) % 4))
        offset = len(buffer)
        buffer.extend(arr.tobytes())
        return offset

    atlas = reader.data
    part = reader.parts.get(ID)
    old = atlas["chunks"][part["chunk"]] if part else None
    if not part:
        slot = len(atlas["chunks"])
        part = {"id": ID, "name": "Diaphragm", "conceptId": ID, "system": "muscular"}
        atlas["parts"].append(part)
        atlas["concepts"].append({"id": ID, "name": "Diaphragm", "elements": [ID]})
    elif old["url"].endswith(FILE):
        slot = part["chunk"]
    else:
        slot = len(atlas["chunks"])
        assert old["url"].endswith("/organs-female.bin")
        assert part["indices"] + part["indexCount"] * 4 == old["bytes"]
        if args.apply:
            path = models / "organs-female.bin"
            trimmed = read_chunk(path)[: part["positions"]]
            packed = gzip.compress(trimmed, mtime=0)
            old.update(bytes=len(trimmed), gzipBytes=len(packed))
            path.write_bytes(trimmed)
            (models / "organs-female.bin.gz").write_bytes(packed)
    part.update(
        chunk=slot,
        positions=pack(v),
        normals=pack(helpers["compute_normals_i16"](v, f)),
        indices=pack(f),
        vertexCount=len(v),
        indexCount=f.size,
        bounds=[v.min(0).tolist(), v.max(0).tolist()],
        fittedSource="Derived from female organ interfaces and ribs (CC BY 4.0)",
    )
    zipped = gzip.compress(bytes(buffer), mtime=0)
    chunk = {
        "url": "/models/" + FILE,
        "bytes": len(buffer),
        "gzip": "/models/" + FILE + ".gz",
        "gzipBytes": len(zipped),
    }
    (out / FILE).write_bytes(buffer)
    (out / (FILE + ".gz")).write_bytes(zipped)
    if args.apply:
        atlas["chunks"][slot : slot + 1] = [chunk]
        atlas["triangles"] = sum(p["indexCount"] // 3 for p in atlas["parts"])
        reader.path.write_text(
            json.dumps(atlas, ensure_ascii=False, separators=(",", ":"))
        )
    else:
        (out / "diaphragm-female.json").write_text(
            json.dumps({"part": part, "chunk": chunk}, indent=2)
        )
    print(len(v), len(f), part["bounds"])


if __name__ == "__main__":
    main()
