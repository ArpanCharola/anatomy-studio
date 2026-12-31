# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["numpy"]
# ///
"""Ease the front of the female abdomen back.
uv run scripts/flatten-female-belly.py

The omentum of the female reference is a thick slab that stands far in front of
the bowel, and the skin bulges over it. One smooth field moves the front of the
transverse colon, small bowel and omentum back, and a gentler one the skin.
Points only move front to back. It changes the meshes in place, once.
Lengths in meters.
"""

import gzip
import hashlib
import json
from pathlib import Path

import numpy as np

models = Path(__file__).parents[1] / "public/models"
atlas = json.loads((models / "atlas-female.json").read_text())
SKIN = ["HRAF0003", "HRAF0000", "HRAF0001", "HRAF0002"]  # and three samples of its fat
SOURCE = "51f0c1495cc0d749"  # the omentum before this change
HEIGHTS = [0.80, 0.86, 0.92, 0.98, 1.04, 1.10, 1.16]
ORGANS = [0.0, 0.25, 0.45, 0.50, 0.45, 0.20, 0.0]
SURFACE = [0.0, 0.12, 0.27, 0.32, 0.29, 0.13, 0.0]


def curve(y, values):
    """Cubic through the listed heights, flat outside them."""
    k = np.clip(np.searchsorted(HEIGHTS, y) - 1, 0, len(HEIGHTS) - 2)
    h, v = np.array(HEIGHTS), np.array(values)
    slope = np.gradient(v, h)
    slope[[0, -1]] = 0
    w = h[k + 1] - h[k]
    t = np.clip((y - h[k]) / w, 0, 1)
    return (
        (2 * t**3 - 3 * t**2 + 1) * v[k] + (t**3 - 2 * t**2 + t) * w * slope[k]
        + (3 * t**2 - 2 * t**3) * v[k + 1] + (t**3 - t**2) * w * slope[k + 1]
    )


def shift(v, values):
    """How far each point moves back. Nothing behind the front plane moves."""
    front = np.maximum(v[:, 2], 0)
    side = np.clip((0.185 - np.abs(v[:, 0])) / 0.03, 0, 1)  # not the arms
    return curve(v[:, 1], values) * front**2 / (front + 0.015) * side * side * (3 - 2 * side)


def shade(v, f):
    _, link = np.unique(np.rint(v * 1e6), axis=0, return_inverse=True)
    link = link.reshape(-1)
    face = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    total = np.zeros((link.max() + 1, 3))
    for k in range(3):
        np.add.at(total, link[f[:, k]], face)
    n = total[link]
    return n / np.linalg.norm(n, axis=1, keepdims=True).clip(1e-12)


files = {}
for part in atlas["parts"]:
    lo, hi = part["bounds"]
    skin = part["id"] in SKIN
    if not skin and part["system"] not in ("digestive", "arterial", "venous", "lymphatic", "nervous", "connective"):
        continue
    if part["id"].startswith(("FIT:", "ZA:", "BH:")) or hi[2] < 0.004 or hi[1] < 0.80 or lo[1] > 1.16:
        continue
    chunk = atlas["chunks"][part["chunk"]]
    path = models / (Path(chunk["url"]).name.removesuffix(".gz") + ".gz")
    data = files.setdefault(path, [bytearray(gzip.open(path).read()), chunk])[0]
    n = part["vertexCount"]
    v = np.frombuffer(data, "<f4", n * 3, part["positions"]).reshape(-1, 3).astype(float)
    if part["id"] == "HRAF0444":
        tag = hashlib.sha256(v.astype("<f4").tobytes()).hexdigest()[:16]
        if tag != SOURCE:
            raise SystemExit(f"The omentum is not the source mesh ({tag}). Restore the female files first.")
    back = shift(v, SURFACE if skin else ORGANS)
    if back.max() < 2e-4:
        continue
    f = np.frombuffer(data, "<u4", part["indexCount"], part["indices"]).reshape(-1, 3).astype(int)
    old = np.frombuffer(data, "<i2", n * 3, part["normals"]).reshape(-1, 3)
    out = v.copy()
    out[:, 2] -= back
    # Turn the source shading by the change in the surface. Unmoved points keep theirs.
    a, b = shade(v, f), shade(out, f)
    n2 = old / 32767 + b - a
    n2 = np.rint(n2 / np.linalg.norm(n2, axis=1, keepdims=True).clip(1e-9) * 32767).clip(-32767, 32767)
    n2 = np.where((np.abs(b - a).max(1) < 1e-4)[:, None], old, n2).astype("<i2")
    out = out.astype("<f4")
    data[part["positions"] : part["positions"] + n * 12] = out.tobytes()
    data[part["normals"] : part["normals"] + n * 6] = n2.tobytes()
    part["bounds"] = [out.min(0).tolist(), out.max(0).tolist()]
    print(f"{part['id']} {part['name']}: up to {1000 * back.max():.1f} mm")
for path, (data, chunk) in files.items():
    packed = gzip.compress(bytes(data), 9, mtime=0)
    path.write_bytes(packed)
    chunk["gzipBytes"] = len(packed)
(models / "atlas-female.json").write_text(json.dumps(atlas, ensure_ascii=False, separators=(",", ":")))
