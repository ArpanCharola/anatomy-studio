# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["numpy","scipy","trimesh","rtree"]
# ///
"""Set each levator palpebrae superioris apart from its tendon.
uv run scripts/refit-male-eyelid.py

BodyParts3D has the tendon on the right only, and it shares one surface with the
muscle, so each showed through the other above the right eye. The left tendon is
a mirror of the right. The muscles mirror each other within 0.1 mm. The meshes
keep their IDs, and the originals stay in body-0.bin.gz, so every run starts
from the same points. Lengths in millimeters.
"""

import gzip
import json
from pathlib import Path

import numpy as np
import trimesh
from trimesh.ray.ray_triangle import RayMeshIntersector

models = Path(__file__).parents[1] / "public/models"
FILE = "male-eyelid-refits.bin"
# file, positions, normals, indices, vertices, index count
ORIGINAL = {
    "FJ1343": ("body-0", 3081620, 3095696, 3102736, 1173, 5022),
    "FJ1357": ("body-0", 3346460, 3355568, 3360124, 759, 3618),
    "FJ1306": ("body-0", 1627008, 1634676, 1638512, 639, 3288),
}
LEFT, LEFT_NAME = "FJ1343M", "Tendon of left levator palpebrae superioris"
MIDDLE = -0.6625  # Halfway between the two muscles.


def smoothstep(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


class Part:
    """A mesh with its points joined, and the way back to the source points."""

    def __init__(self, key, mirror=False):
        name, p, n, i, count, size = ORIGINAL[key]
        b = gzip.open(models / f"{name}.bin.gz").read()
        self.raw = np.frombuffer(b, "<f4", count * 3, p).reshape(-1, 3)
        self.shade = np.frombuffer(b, "<i2", count * 3, n).reshape(-1, 3)
        corners = np.frombuffer(b, "<u4", size, i).reshape(-1, 3).astype(int)
        if mirror:
            self.raw = (self.raw * [-1, 1, 1] + [MIDDLE / 500, 0, 0]).astype("<f4")
            self.shade = (self.shade * [-1, 1, 1]).astype("<i2")
            corners = corners[:, ::-1]
        _, self.first, link = np.unique(self.raw, axis=0, return_index=True, return_inverse=True)
        faces = link.reshape(-1)[corners]
        good = (faces != np.roll(faces, 1, 1)).all(1)
        _, twin, times = np.unique(np.sort(faces, 1), axis=0, return_inverse=True, return_counts=True)
        good &= times[twin.reshape(-1)] == 1  # Two stray faces back to back.
        self.v = self.raw[self.first].astype(float) * 1000
        self.f, self.corners = faces[good], corners[good]
        self.old = len(self.v)
        self.start = self.v.copy()

    def mesh(self):
        return trimesh.Trimesh(self.v, self.f, process=False)

    def pack(self):
        """Unmoved points keep their exact source position and shading."""
        m = self.mesh()
        assert m.is_volume and m.area_faces.min() > 1e-7
        smooth = np.rint(m.vertex_normals.clip(-1, 1) * 32767).astype("<i2")
        position = (self.v / 1000).astype("<f4")
        same = np.zeros(len(self.v), bool)
        same[: self.old] = (self.v[: self.old] == self.start).all(1)
        position[: self.old][same[: self.old]] = self.raw[self.first][same[: self.old]]
        smooth[: self.old][same[: self.old]] = self.shade[self.first][same[: self.old]]
        at, normal = position[self.f], smooth[self.f]
        source = same[self.f] & (self.corners >= 0)
        normal[source] = self.shade[self.corners[source]]
        rows = np.concatenate([at.reshape(-1, 3).view("<u4"), normal.reshape(-1, 3).astype("<u4")], 1)
        _, first, link = np.unique(rows, axis=0, return_index=True, return_inverse=True)
        return at.reshape(-1, 3)[first], normal.reshape(-1, 3)[first], link.reshape(-1).astype("<u4"), same


def thickness(m, v, n):
    hit, ray, _ = RayMeshIntersector(m).intersects_location(v - n * 0.01, -n, multiple_hits=False)
    out = np.full(len(v), 9.0)
    out[ray] = np.linalg.norm(hit - v[ray], axis=1)
    return out


def separate(tendon, muscle, out_by=0.05, in_by=0.25):
    """The tendon copies the front of the muscle. Set them 0.3 apart, mostly by
    thinning the muscle, so the tendon stays behind the eyelid."""
    out, inn = Part("FJ1343", mirror=tendon == LEFT), Part(muscle)
    a, b = out.mesh(), inn.mesh()
    n, k = a.vertex_normals, b.vertex_normals
    near = trimesh.proximity.closest_point(a, b.vertices)[1]
    share = 1 - smoothstep((near - 0.3) / 0.6)
    inn.v = b.vertices - k * (share * np.minimum(in_by, 0.35 * thickness(b, b.vertices, k)))[:, None]
    out.v = a.vertices + n * out_by
    return {tendon: out, muscle: inn}


def ship(parts):
    """Point the entries in atlas.json at one small file with the refits."""
    path = models / "atlas.json"
    atlas = json.loads(path.read_text())
    if not any(p["id"] == LEFT for p in atlas["parts"]):
        at = next(i for i, p in enumerate(atlas["parts"]) if p["id"] == "FJ1343")
        blank = {"id": LEFT, "name": LEFT_NAME, "conceptId": LEFT, "system": "connective", "indexCount": 0}
        atlas["parts"].insert(at + 1, blank)
        for c in atlas["concepts"]:
            if "FJ1343" in c["elements"] and "right" not in c["name"]:
                c["elements"].insert(c["elements"].index("FJ1343") + 1, LEFT)
        atlas["concepts"].append({"id": LEFT, "name": LEFT_NAME[0].lower() + LEFT_NAME[1:], "elements": [LEFT]})
    url = "/models/" + FILE
    index = next((i for i, c in enumerate(atlas["chunks"]) if c["url"] == url), len(atlas["chunks"]))
    data = bytearray()

    def append(array):
        data.extend(bytes(-len(data) % 4))
        data.extend(array.tobytes())
        return len(data) - array.nbytes

    for key, part in parts.items():
        v, n, f, same = part.pack()
        p = next(p for p in atlas["parts"] if p["id"] == key)
        atlas["triangles"] += len(f) // 3 - p["indexCount"] // 3
        p |= {"chunk": index, "positions": append(v), "normals": append(n), "indices": append(f)}
        p |= {"vertexCount": len(v), "indexCount": len(f)}
        p["bounds"] = [v.min(0).astype(float).tolist(), v.max(0).astype(float).tolist()]
        moved = np.linalg.norm(part.v[: part.old] - part.start, axis=1)
        print(f"{p['name']}: {len(f) // 3} triangles, {part.mesh().volume / 1000:.2f} mL, "
              f"{same.sum()} of {part.old} source points exact, moved up to {moved.max():.2f} mm")
    packed = gzip.compress(bytes(data), mtime=0)
    (models / (FILE + ".gz")).write_bytes(packed)
    chunk = {"url": url, "bytes": len(data), "gzip": url + ".gz", "gzipBytes": len(packed)}
    atlas["chunks"][index : index + 1] = [chunk]
    path.write_text(json.dumps(atlas, ensure_ascii=False, separators=(",", ":")))
    print(FILE, len(data), "bytes,", len(packed), "gzipped")


ship(separate("FJ1343", "FJ1357") | separate(LEFT, "FJ1306"))
