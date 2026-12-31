# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["numpy", "scipy", "trimesh", "rtree", "networkx", "fast-simplification"]
# ///
"""Fit Z-Anatomy ligaments (CC BY-SA 4.0) to the male skeleton, bone by bone.

The two skeletons have nearly the same bones in slightly different poses: the
source foot, for example, is turned about 13 degrees. So each source bone is
aligned to its own counterpart, again more closely around each ligament. Every
point of a ligament then follows the bones nearest to it, which puts both ends
on the right bone. A last step lifts any point that ended up inside bone.

Usage: python scripts/fit-male-ligaments.py /tmp/za-ligaments.npz
"""
import gzip
import json
import re
import runpy
import sys
from pathlib import Path

import numpy as np
import trimesh
from scipy.sparse import coo_matrix
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
MODELS = HERE.parent / "public" / "models"
read_chunk = runpy.run_path(str(HERE / "lib" / "read_chunk.py"))["read_chunk"]
table = runpy.run_path(str(HERE / "ligament_parts.py"))
PREFIX, URL = table["PREFIX"], "/models/zanatomy-ligaments-male.bin"
# Points spread over a triangle, to test whole faces and not only their corners.
CORNERS = np.array([[i, j, 4 - i - j] for i in range(5) for j in range(5 - i)]) / 4
ORDER = "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth".split()

source = np.load(sys.argv[1])
atlas = json.loads((MODELS / "atlas.json").read_text())
atlas["parts"] = [p for p in atlas["parts"] if not p["id"].startswith(PREFIX)]
atlas["concepts"] = [c for c in atlas["concepts"] if not c["id"].startswith(PREFIX)]
buffers = {}
skeletal = {p["name"].lower(): p for p in atlas["parts"] if p["system"] == "skeletal"}


def male_name(name):
    if m := re.fullmatch(r"Vertebra ([CTL])(\d+)", name):
        region = {"C": "cervical", "T": "thoracic", "L": "lumbar"}[m[1]]
        return f"{ORDER[int(m[2]) - 1]} {region} vertebra"
    if m := re.fullmatch(r"Navicular bone\.([lr])", name):
        return f"navicular bone of {'left' if m[1] == 'l' else 'right'} foot"
    if m := re.fullmatch(r"(.+)\.([lr])", name):
        return f"{'left' if m[2] == 'l' else 'right'} {m[1]}".lower()
    return re.sub(r" \(C\d\)", "", name).lower()


def male_mesh(part, url=None):
    url = Path(url or atlas["chunks"][part["chunk"]]["url"]).name
    if url not in buffers:
        buffers[url] = read_chunk(MODELS / url)
    b = buffers[url]
    v = np.frombuffer(b, "<f4", part["vertexCount"] * 3, part["positions"]).reshape(-1, 3) * 1000.0
    return trimesh.Trimesh(v, np.frombuffer(b, "<u4", part["indexCount"], part["indices"]).reshape(-1, 3))


def similarity(x, y):
    mx, my = x.mean(0), y.mean(0)
    u, d, vt = np.linalg.svd((y - my).T @ (x - mx))
    e = np.diag([1, 1, np.sign(np.linalg.det(u @ vt))])
    r = u @ e @ vt
    s = (d * np.diag(e)).sum() / ((x - mx) ** 2).sum()
    return s, r, my - s * r @ mx


class Bone:
    def __init__(self, name):
        self.src = trimesh.Trimesh(source["v|" + name], source["f|" + name], process=False)
        self.dst = male_mesh(skeletal[male_name(name)])
        self.a = trimesh.sample.sample_surface(self.src, 60000, seed=1)[0]
        self.b = trimesh.sample.sample_surface(self.dst, 60000, seed=1)[0]
        self.near, self.tree = cKDTree(self.a), cKDTree(self.b)
        a, b = self.a[::15], self.b[::15]
        s = np.linalg.norm(np.ptp(b, 0)) / np.linalg.norm(np.ptp(a, 0))
        fit = s, np.eye(3), b.mean(0) - s * a.mean(0)
        for _ in range(60):
            x = fit[0] * a @ fit[1].T + fit[2]
            d, i = self.tree.query(x)
            d2, j = cKDTree(x).query(b)
            k, k2 = d < np.percentile(d, 90), d2 < np.percentile(d2, 90)
            fit = similarity(np.r_[a[k], a[j[k2]]], np.r_[self.b[i[k]], b[k2]])
        self.fit = fit

    def around(self, center, radius):
        """The fit for the part of this bone near a ligament."""
        a = self.a[np.linalg.norm(self.a - center, axis=1) < radius]
        if len(a) < 300:
            return self.fit
        a = a[np.random.default_rng(2).permutation(len(a))[:3000]]
        s, r, t = self.fit
        for _ in range(40):
            d, i = self.tree.query(s * a @ r.T + t)
            k = d < np.percentile(d, 85)
            s, r, t = similarity(a[k], self.b[i[k]])
            s = np.clip(s, self.fit[0] * .96, self.fit[0] * 1.04)
            t = self.b[i[k]].mean(0) - s * r @ a[k].mean(0)
        return s, r, t


def smooth(faces, x, rounds):
    e = np.unique(np.sort(np.r_[faces[:, :2], faces[:, 1:], faces[:, [2, 0]]], 1), axis=0)
    a = coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (len(x), len(x))).tocsr()
    n = np.maximum(1, np.asarray(a.sum(1)))
    for _ in range(rounds):
        x = .5 * x + .5 * (a @ x) / n
    return x


def nearby(mesh, x, pad=15):
    """Only the faces around these points, which makes closest-point searches quick."""
    v, lo, hi = mesh.vertices, x.min(0) - pad, x.max(0) + pad
    t = v[mesh.faces]
    return trimesh.Trimesh(v, mesh.faces[((t.max(1) > lo) & (t.min(1) < hi)).all(1)], process=False)


def fit(name, bones, spine):
    mesh = trimesh.Trimesh(source["v|" + name], source["f|" + name])
    if len(mesh.faces) < 5000:  # finer strips can lie on the bone
        mesh = trimesh.Trimesh(*trimesh.remesh.subdivide_to_size(mesh.vertices, mesh.faces, 5.5 if spine else 4.5))
    v, side = np.array(mesh.vertices), name[-2:] if name[-2:] in (".l", ".r") else ""
    center, radius = v.mean(0), max(45, np.linalg.norm(np.ptp(v, 0)) * .75)
    used, weight, x = [], 0, 0
    for n, bone in bones.items():
        if side and n[-2:] in (".l", ".r") and n[-2:] != side:
            continue
        d = bone.near.query(v)[0]
        if d.min() > 5:
            continue
        s, r, t = bone.fit if spine else bone.around(center, radius)
        w = 1 / (d[:, None] + .6) ** 2
        used.append(n)
        weight, x = weight + w, x + w * (s * v @ r.T + t)
    x = x / weight
    limit, gap = (.6, .8) if spine else (.35, .5)
    around = {n: nearby(bones[n].dst, x) for n in used}
    shallow = skin_near.query(x)[0] < 15  # deep ligaments never reach the skin
    cover = nearby(skin, x, 30) if shallow.any() else None
    for step in range(8):  # keep it on the bone, under the skin
        move = np.zeros_like(x)
        for n in used:
            bone = around[n]
            if not len(bone.faces):
                continue
            q = np.where(((x > bones[n].dst.bounds[0] - 1) & (x < bones[n].dst.bounds[1] + 1)).all(1))[0]
            if not len(q):
                continue
            c, d, t = trimesh.proximity.closest_point(bone, x[q])
            normal = bone.face_normals[t]
            k = (np.einsum("ij,ij->i", x[q] - c, normal) < limit) & (d < 9)
            move[q[k]] = c[k] + gap * normal[k] - x[q[k]]
        if cover:
            q = np.where(shallow & ~move.any(1))[0]
            if len(q):
                c, d, t = trimesh.proximity.closest_point(cover, x[q])
                inward = -skin_side * cover.face_normals[t]
                k = np.einsum("ij,ij->i", x[q] - c, inward) < 1.2
                move[q[k]] = c[k] + 1.3 * inward[k] - x[q[k]]
        for tube in tubes if spine else ():  # leave room for the thoracic duct
            q = np.where(cKDTree(tube.vertices).query(x)[0] < 10)[0]
            if len(q):
                c, d, t = trimesh.proximity.closest_point(tube, x[q])
                move[q[np.einsum("ij,ij->i", x[q] - c, tube.face_normals[t]) < .8]] = [0, 0, -.6]
        if step < 7:
            still = ~move.any(1)
            move[still] = smooth(mesh.faces, move, 6)[still]
        x = x + move
    faces, limit = np.asarray(mesh.faces), 4000 if spine else 1600
    if len(faces) > limit:
        light = trimesh.Trimesh(x, faces, process=False).simplify_quadric_decimation(face_count=limit)
        x, faces = np.array(light.vertices), np.asarray(light.faces)
    for _ in range(40 if spine else 0):  # simplifying can bring a face back to the duct
        hit = np.zeros(len(faces), bool)
        for tube in tubes:
            close = np.where(cKDTree(tube.vertices).query(x[faces].mean(1))[0] < 10)[0]
            if not len(close):
                continue
            points = np.einsum("kj,ijl->ikl", CORNERS, x[faces[close]]).reshape(-1, 3)
            c, d, t = trimesh.proximity.closest_point(tube, points)
            inside = np.einsum("ij,ij->i", points - c, tube.face_normals[t]) < 0
            hit[close] |= ((d < .5) | inside).reshape(len(close), -1).any(1)
        if not hit.any():
            break
        x[np.unique(faces[hit])] += [0, 0, -.4]
    if trimesh.Trimesh(x, faces, process=False).volume < 0:  # mirrored in the source
        faces = faces[:, ::-1]
    return x, faces, used


by_id = {p["id"]: p for p in atlas["parts"]}
skin = male_mesh(by_id["FJ2810"])
skin_near = cKDTree(trimesh.sample.sample_surface(skin, 200000, seed=1)[0])
# The skin's faces may point either way. The pelvis is certainly inside it.
probe = male_mesh(by_id["FJ3393"]).vertices[:50]
c, _, t = trimesh.proximity.closest_point(skin, probe)
skin_side = -np.sign(np.einsum("ij,ij->i", probe - c, skin.face_normals[t]).mean())
thorax = json.loads((HERE.parent / "app" / "thorax-fit.json").read_text())
tubes = [male_mesh(p, thorax["chunk"]["url"]) for p in thorax["parts"] if p["id"] in ("FIT:thoracic-duct", "FIT:cisterna-chyli")]
names = sorted(k[2:] for k in source.files if re.fullmatch(table["BONES"], k[2:]) and k.startswith("v|"))
bones = {n: Bone(n) for n in names}
raw, parts, concepts, groups = bytearray(), [], [], {}


def put(array):
    raw.extend(b"\0" * (-len(raw) % 4))
    raw.extend(array.tobytes())
    return len(raw) - array.nbytes


for pid, label, sources in table["parts"]():
    spine = bool(re.search(r"longitudinal|flava|supraspinous|nuchal", pid))
    pieces = [fit(s, bones, spine) for s in sources]
    x = np.concatenate([p[0] for p in pieces]) / 1000
    start = np.cumsum([0] + [len(p[0]) for p in pieces[:-1]])
    f = np.concatenate([p[1] + o for p, o in zip(pieces, start)])
    normals = trimesh.Trimesh(x, f, process=False).vertex_normals
    parts.append({
        "id": pid, "name": label, "system": "connective", "conceptId": pid, "chunk": -1,
        "positions": put(x.astype("<f4")), "normals": put(np.rint(normals * 32767).astype("<i2")), "indices": put(f.astype("<u4")),
        "vertexCount": len(x), "indexCount": int(f.size), "bounds": [x.min(0).tolist(), x.max(0).tolist()],
    })
    concepts.append({"id": pid, "name": label, "elements": [pid]})
    if m := re.fullmatch(r"(?:Left|Right) (.)(.*)", label):
        groups.setdefault((pid[:-2], m[1].upper() + m[2]), []).append(pid)
    print(f"{label}: {len(f)} triangles, on {', '.join(sorted({b for p in pieces for b in p[2]}))}")
concepts += [{"id": k, "name": n, "elements": e} for (k, n), e in groups.items()]

packed = gzip.compress(bytes(raw), 9, mtime=0)
(MODELS / (Path(URL).name + ".gz")).write_bytes(packed)
chunk = {"url": URL, "bytes": len(raw), "gzip": URL + ".gz", "gzipBytes": len(packed)}
index = next((i for i, c in enumerate(atlas["chunks"]) if c["url"] == URL), len(atlas["chunks"]))
atlas["chunks"][index:index + 1] = [chunk]
for p in parts:
    p["chunk"] = index
atlas["parts"] += parts
atlas["concepts"] += concepts
atlas["triangles"] = sum(p["indexCount"] // 3 for p in atlas["parts"])
(MODELS / "atlas.json").write_text(json.dumps(atlas, ensure_ascii=False, separators=(",", ":")))
print(f"{len(parts)} parts, {len(concepts)} concepts, {len(packed) / 1024:.0f} KB")
