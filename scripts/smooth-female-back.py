# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["numpy==2.4.6","scipy==1.17.1"]
# ///
"""Remove CT slice steps from the back of the female deep back muscles.

Run uv run scripts/smooth-female-back.py --apply once after import-back.py.
Only the surface facing backward changes, by at most 3 mm. It stays as
segmented within 2 mm of bone and changes fully from 6 mm.
"""

import argparse
import gzip
import json
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix, diags
from scipy.spatial import cKDTree

MODELS = Path(__file__).resolve().parent.parent / "public" / "models"
IDS = ["FIT:deep-back-left", "FIT:deep-back-right"]
LIMIT = 3.0


def vertex_normals(v, f):
    n = np.zeros_like(v)
    face = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    for k in range(3):
        np.add.at(n, f[:, k], face)
    return n / (np.linalg.norm(n, axis=1)[:, None] + 1e-12)


def step_angle(v, f):
    """Mean angle between neighboring faces, in degrees."""
    n = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    n /= np.linalg.norm(n, axis=1)[:, None]
    e = np.sort(np.vstack([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1)
    pair = np.tile(np.arange(len(f)), 3)[np.lexsort(e.T)].reshape(-1, 2)
    return np.degrees(np.arccos((n[pair[:, 0]] * n[pair[:, 1]]).sum(1).clip(-1, 1))).mean()


def bone_points(atlas):
    """Vertices and face centers of the skeleton, in millimeters."""
    chunks, out = {}, []
    for p in atlas["parts"]:
        if p["system"] != "skeletal" or p["bounds"][1][1] < 0.85:
            continue
        name = Path(atlas["chunks"][p["chunk"]]["gzip"]).name
        if name not in chunks:
            chunks[name] = gzip.decompress((MODELS / name).read_bytes())
        v = np.frombuffer(chunks[name], "<f4", p["vertexCount"] * 3, p["positions"]).reshape(-1, 3)
        f = np.frombuffer(chunks[name], "<u4", p["indexCount"], p["indices"]).reshape(-1, 3)
        out += [v, v[f].mean(1)]
    return np.vstack(out) * 1000.0


def smooth(v, f, bone):
    e = np.vstack([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    link = coo_matrix((np.ones(len(e)), e.T), shape=(len(v),) * 2).tocsr()
    link = ((link + link.T) > 0).astype(float)
    mean = diags(1 / np.asarray(link.sum(1)).ravel()) @ link
    out = v.copy()
    for _ in range(80):  # Taubin steps keep the volume
        out += 0.6 * (mean @ out - out)
        out -= 0.62 * (mean @ out - out)
    back = np.clip(-vertex_normals(out, f)[:, 2] * 1.6, 0, 1)
    for _ in range(12):
        back = mean @ back
    back *= np.clip((bone.query(v)[0] - 2) / 4, 0, 1)
    move = (out - v) * back[:, None]
    size = np.linalg.norm(move, axis=1)
    return v + move * (LIMIT * np.tanh(size / LIMIT) / (size + 1e-9))[:, None]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    manifest = MODELS / "atlas-female.json"
    atlas = json.loads(manifest.read_text())
    parts = [next(p for p in atlas["parts"] if p["id"] == i) for i in IDS]
    chunk = atlas["chunks"][parts[0]["chunk"]]
    packed = MODELS / Path(chunk["gzip"]).name
    data = bytearray(gzip.decompress(packed.read_bytes()))
    bone = cKDTree(bone_points(atlas))
    for part in parts:
        n = part["vertexCount"]
        v = np.frombuffer(data, "<f4", n * 3, part["positions"]).reshape(-1, 3).astype(float) * 1000
        f = np.frombuffer(data, "<u4", part["indexCount"], part["indices"]).reshape(-1, 3).copy()
        point, same = np.unique(np.round(v, 3), axis=0, return_inverse=True)
        same = same.reshape(-1)
        new = smooth(point, same[f], bone)
        assert step_angle(point, same[f]) > 10.5, "These surfaces are already smooth"
        print(part["id"], "step angle %.1f to %.1f degrees, largest move %.1f mm" % (
            step_angle(point, same[f]), step_angle(new, same[f]),
            np.linalg.norm(new - point, axis=1).max()))
        out = (new[same] / 1000).astype("<f4")
        data[part["positions"] : part["positions"] + n * 12] = out.tobytes()
        shade = np.rint(vertex_normals(new, same[f])[same] * 32767).astype("<i2")
        data[part["normals"] : part["normals"] + n * 6] = shade.tobytes()
        part["bounds"] = [out.min(0).tolist(), out.max(0).tolist()]
    if args.apply:
        zipped = gzip.compress(bytes(data), 9, mtime=0)
        chunk["gzipBytes"] = len(zipped)
        packed.write_bytes(zipped)
        manifest.write_text(json.dumps(atlas, ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
