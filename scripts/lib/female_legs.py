"""Mesh and voxel helpers shared by the female thigh fits, in millimeters."""

import gzip
import json
from pathlib import Path

import numpy as np
from scipy import ndimage as nd
from scipy.sparse import coo_matrix, diags
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / "public" / "models"
# Donor muscles placed by fit-female-thighs.py. The rest belong to the lower leg.
HIP = [
    "Gluteus maximus", "Gluteus medius", "Gluteus minimus", "Iliacus", "Inferior gemellus",
    "Obturator externus", "Obturator internus", "Pectineus", "Piriformis", "Psoas major",
    "Quadratus femoris", "Superior gemellus", "Tensor fasciae latae",
]
THIGH = [
    "Adductor brevis", "Adductor longus", "Adductor magnus", "Biceps femoris long",
    "Biceps femoris long head", "Biceps femoris short", "Biceps femoris short head", "Gracilis",
    "Rectus femoris", "Sartorius", "Semimembranosus", "Semitendinosus", "Vastus intermedius",
    "Vastus lateralis", "Vastus medialis",
]


class Atlas:
    """Read parts as the viewer places them and write changed vertices back."""

    def __init__(self):
        self.path = MODELS / "atlas-female.json"
        self.data = json.loads(self.path.read_text())
        self.parts = {p["id"]: p for p in self.data["parts"]}
        self.fits = json.loads((ROOT / "app" / "female-fit.json").read_text())
        self.chunks, self.changed = {}, set()

    def file(self, part):
        return Path(self.data["chunks"][part["chunk"]]["gzip"]).name

    def raw(self, pid):
        p = self.parts[pid]
        name = self.file(p)
        if name not in self.chunks:
            self.chunks[name] = bytearray(gzip.decompress((MODELS / name).read_bytes()))
        return self.chunks[name]

    def mesh(self, pid):
        p, b = self.parts[pid], self.raw(pid)
        v = np.frombuffer(b, "<f4", p["vertexCount"] * 3, p["positions"]).reshape(-1, 3) * 1000.0
        if pid in self.fits:
            m = np.array(self.fits[pid]["matrix"]).reshape(3, 4)
            v = v @ m[:, :3].T + m[:, 3] * 1000
        f = np.frombuffer(b, "<u4", p["indexCount"], p["indices"]).reshape(-1, 3).astype(int)
        return v, f

    def named(self, *names):
        return [p["id"] for p in self.data["parts"] if p["name"] in names]

    def put(self, pid, v):
        """Store final vertices. A display transform for the part is retired."""
        p, b = self.parts[pid], self.raw(pid)
        f = self.mesh(pid)[1]
        out = (v / 1000).astype("<f4")
        b[p["positions"] : p["positions"] + out.nbytes] = out.tobytes()
        n = np.rint(normals(v, f) * 32767).astype("<i2")
        b[p["normals"] : p["normals"] + n.nbytes] = n.tobytes()
        p["bounds"] = [out.min(0).tolist(), out.max(0).tolist()]
        self.fits.pop(pid, None)
        self.changed.add(self.file(p))

    def save(self):
        for c in self.data["chunks"]:
            name = Path(c["gzip"]).name
            if name in self.changed:
                zipped = gzip.compress(bytes(self.chunks[name]), 9, mtime=0)
                c["gzipBytes"] = len(zipped)
                (MODELS / name).write_bytes(zipped)
        self.path.write_text(json.dumps(self.data, ensure_ascii=False, separators=(",", ":")))
        (ROOT / "app" / "female-fit.json").write_text(
            json.dumps(self.fits, sort_keys=True, separators=(",", ":")) + "\n"
        )


def weld(v):
    """Merge seam copies. Returns the points and each vertex's point."""
    points, same = np.unique(np.round(v, 3), axis=0, return_inverse=True)
    return points, same.reshape(-1)


def normals(v, f):
    _, same = weld(v)
    n = np.zeros((same.max() + 1, 3))
    face = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    for k in range(3):
        np.add.at(n, same[f[:, k]], face)
    return (n / (np.linalg.norm(n, axis=1)[:, None] + 1e-12))[same]


def samples(v, f, step, seed=1):
    """Points spread over triangles, with their unit normals."""
    rng = np.random.default_rng(seed)
    a, b, c = v[f].transpose(1, 0, 2)
    n = np.cross(b - a, c - a)
    size = np.linalg.norm(n, axis=1)
    i = np.repeat(np.arange(len(f)), np.maximum(1, (size / 2 / step**2).astype(int)))
    s, t = rng.random((2, len(i)))
    over = s + t > 1
    s[over], t[over] = 1 - s[over], 1 - t[over]
    return a[i] + s[:, None] * (b - a)[i] + t[:, None] * (c - a)[i], (n / (size[:, None] + 1e-12))[i]


class Grid:
    """One millimeter voxels. A voxel is solid where a surface winds around it."""

    def __init__(self, low, high):
        self.low = np.asarray(low, float)
        self.shape = np.ceil(np.asarray(high) - self.low).astype(int)

    def solid(self, meshes):
        out = np.zeros(self.shape, bool)
        for v, f in meshes:
            t = v[f] - self.low - [0.5 + 1.7e-5, 0.5 + 2.3e-5, 0]
            lo = np.ceil(t[:, :, :2].min(1)).astype(int).clip(min=0)
            hi = np.floor(t[:, :, :2].max(1)).astype(int).clip(max=self.shape[:2] - 1)
            dims = np.maximum(0, hi - lo + 1)
            size = dims.prod(1)
            k = np.repeat(np.arange(len(f)), size)
            n = np.arange(len(k)) - np.repeat(np.cumsum(size) - size, size)
            i, j = lo[k, 0] + n // dims[k, 1], lo[k, 1] + n % dims[k, 1]
            a, b, c = t[k].transpose(1, 2, 0)
            u, w = b - a, c - a
            det = u[0] * w[1] - w[0] * u[1]
            det[abs(det) < 1e-12] = np.nan
            r = ((i - a[0]) * w[1] - (j - a[1]) * w[0]) / det
            s = ((j - a[1]) * u[0] - (i - a[0]) * u[1]) / det
            ok = (r >= 0) & (s >= 0) & (r + s <= 1)
            column = (i * self.shape[1] + j)[ok]
            z = (a[2] + r * u[2] + s * w[2])[ok]
            if not len(z):
                continue  # outside this grid
            order = np.lexsort((z, column))
            column, z, turn = column[order], z[order], np.sign(det[ok])[order].astype(int)
            wind = np.cumsum(turn)
            start = np.r_[True, column[1:] != column[:-1]]
            wind -= np.repeat(
                wind[start] - turn[start], np.diff(np.r_[np.nonzero(start)[0], len(wind)]))
            run = np.nonzero((wind[:-1] != 0) & (column[1:] == column[:-1]))[0]
            first = np.ceil(z[run] - 0.5).astype(int).clip(0, self.shape[2])
            last = np.ceil(z[run + 1] - 0.5).astype(int).clip(0, self.shape[2])
            length = np.maximum(0, last - first)
            m = np.repeat(np.arange(len(run)), length)
            depth = np.arange(len(m)) - np.repeat(np.cumsum(length) - length, length) + first[m]
            flat = column[run][m]
            out[flat // self.shape[1], flat % self.shape[1], depth] = True
        return out


class Distance:
    """Signed distance to a voxel solid, negative inside, with its direction."""

    def __init__(self, grid, solid, blur=1.0):
        d = nd.distance_transform_edt(~solid) - nd.distance_transform_edt(solid)
        self.low, self.d = grid.low, nd.gaussian_filter(d.astype("f4"), blur)
        self.g = np.stack(np.gradient(self.d), -1)

    def __call__(self, x):
        u = (x - self.low - 0.5).T
        pick = lambda a: nd.map_coordinates(a, u, order=1, mode="nearest")
        g = np.stack([pick(self.g[..., k]) for k in range(3)], 1)
        return pick(self.d), g / (np.linalg.norm(g, axis=1)[:, None] + 1e-6)


def neighbor_mean(f, n):
    e = np.vstack([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    a = coo_matrix((np.ones(len(e)), e.T), shape=(n, n)).tocsr()
    a = ((a + a.T) > 0).astype(float)
    return diags(1 / np.asarray(a.sum(1)).ravel()) @ a


class Skin:
    def __init__(self, atlas, step):
        self.p, self.n = samples(*atlas.mesh("HRAF0003"), step)
        self.tree = cKDTree(self.p)

    def depth(self, x):
        """Height above the skin (negative inside), its direction and distance."""
        r, j = self.tree.query(x)
        return ((x - self.p[j]) * self.n[j]).sum(1), self.n[j], r


def yield_to(points, f, push, rounds, spread, hold=1.0):
    """Repeat small pushes, spreading each one over the neighboring surface."""
    mean, move = neighbor_mean(f, len(points)), np.zeros_like(points)
    for i in range(rounds):
        move += push(points + move)
        for _ in range(spread if i < rounds - 1 else 1):
            move = (move + mean @ move) / 2
        move *= hold
    return points + move
