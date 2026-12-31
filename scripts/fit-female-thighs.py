# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["numpy==2.4.6","scipy==1.17.1"]
# ///
"""Put the donor's hip and thigh muscles back on the same donor's bones.

Run uv run scripts/fit-female-thighs.py --apply once, then fit-female-rectus.py.
The first import matched bounding boxes, which left the hip and thigh groups
up to 30 mm apart at the hip and partly inside bone. The donor's own BoneHub
femur and pelvis match this body's to about 1.5 mm, so each group can move as
one rigid piece at the matching scale. ALIGNMENT holds the best position found
from ten random starts per group, which agreed. It describes this body's bone
inside the group as imported, and the muscles move by the inverse.

One smooth field per leg then clears most contact with bone and skin. Last,
each surface yields where it still touches. The lower leg keeps its own fit, and muscles
that cross the knee return to their earlier place there.
"""

import argparse
import hashlib
import runpy
from pathlib import Path

import numpy as np
from scipy import ndimage as nd
from scipy.sparse import csr_matrix, eye, vstack
from scipy.sparse.linalg import splu
from scipy.spatial.transform import Rotation

lib = runpy.run_path(str(Path(__file__).with_name("lib") / "female_legs.py"))
SOURCE = "7bf5c937aa519924"
# Rotation vector in radians, center after, center before, scale. Millimeters.
ALIGNMENT = {
    ("left", "hip"): ([-0.0024, -0.054, 0.035], [98.803, 855.905, -86.952], [83.93, 862.026, -85.976], 0.96289),
    ("left", "thigh"): ([0.0333, 0.1076, -0.1437], [143.343, 640.624, -67.605], [126.976, 654.894, -72.898], 0.96365),
    ("right", "hip"): ([0.005, -0.0211, -0.0451], [-98.712, 856.054, -82.388], [-88.92, 861.509, -87.239], 0.96547),
    ("right", "thigh"): ([0.0404, -0.2336, 0.0942], [-143.484, 646.168, -63.132], [-135.488, 655.958, -69.143], 0.98498),
}
SPACING, BEND = 34.0, 0.04
# These end below the knee, on bones that do not move. They ease back to their
# earlier place between these heights.
CROSS_KNEE = ("Biceps femoris", "Semimembranosus", "Semitendinosus", "Gracilis", "Sartorius")
KNEE = (450.0, 560.0)


def group(name):
    return "hip" if name in lib["HIP"] else "thigh"


def ease(v, new, name):
    if not name.startswith(CROSS_KNEE):
        return new
    t = ((v[:, 1] - KNEE[0]) / (KNEE[1] - KNEE[0])).clip(0, 1)
    return v + (t * t * (3 - 2 * t))[:, None] * (new - v)


def aligned(v, name, side):
    turn, after, before, scale = ALIGNMENT[side, group(name)]
    out = (v - after) / scale @ Rotation.from_rotvec(turn).as_matrix() + before
    return ease(v, out, name)


def spline(x, low, shape):
    """Uniform cubic B-spline weights of each point on the control grid."""
    u = (x - low) / SPACING
    i = np.floor(u).astype(int)
    t = u - i
    b = np.stack([(1 - t) ** 3, 3 * t**3 - 6 * t**2 + 4, -3 * t**3 + 3 * t**2 + 3 * t + 1, t**3], -1) / 6
    column, weight = [], []
    for p, q, r in np.ndindex(4, 4, 4):
        column.append(((i[:, 0] + p) * shape[1] + i[:, 1] + q) * shape[2] + i[:, 2] + r)
        weight.append(b[:, 0, p] * b[:, 1, q] * b[:, 2, r])
    rows = np.arange(len(x) + 1) * 64
    return csr_matrix((np.stack(weight, 1).ravel(), np.stack(column, 1).ravel(), rows),
                      shape=(len(x), np.prod(shape)))


def bending(shape):
    n, index, out = np.prod(shape), np.arange(np.prod(shape)).reshape(shape), []

    def row(*terms):
        m = terms[0][0].size
        out.append(csr_matrix((np.repeat([w for _, w in terms], m),
                               (np.tile(np.arange(m), len(terms)), np.concatenate([i.ravel() for i, _ in terms]))),
                              shape=(m, n)))

    for a in range(3):
        k = np.moveaxis(index, a, 0)
        row((k[2:], 1.0), (k[1:-1], -2.0), (k[:-2], 1.0))
    for a, b in ((0, 1), (0, 2), (1, 2)):
        k = np.moveaxis(index, (a, b), (0, 1))
        row((k[1:, 1:], 1.4), (k[1:, :-1], -1.4), (k[:-1, 1:], -1.4), (k[:-1, :-1], 1.4))
    r = vstack(out)
    return r.T @ r


def shared_field(x0, bone, skin):
    """Move all muscles of a leg together, so neighbors stay neighbors."""
    low = x0.min(0) - SPACING
    shape = np.ceil((x0.max(0) + SPACING - low) / SPACING).astype(int) + 3
    low -= SPACING
    some = x0[::2]
    b = spline(some, low, shape)
    n = np.prod(shape)
    stiff = bending(shape) * BEND * len(some) / 400 + 1e-3 * eye(n) + 0.02 * (b.T @ b)
    control, x = np.zeros((n, 3)), some.copy()
    for _ in range(22):
        d, away = bone(x)
        weight = np.where(d < 0.3, 1.0, 0.0)
        goal = x + np.where(d < 0.3, 0.4 - d, 0)[:, None] * away
        height, normal, reach = skin.depth(x)
        out = (height > -2) & (reach < 40)
        goal[out] = x[out] - (height[out] + 2)[:, None] * normal[out]
        weight[out] = 1.5
        on = weight > 0
        w = b[on].multiply(weight[on][:, None]).tocsr()
        step = splu((b[on].T @ w + stiff).tocsc()).solve(w.T @ (goal - some)[on])
        control = 0.35 * control + 0.65 * step
        x = some + b @ control
    return x0 + spline(x0, low, shape) @ control


def leg(atlas, side):
    ids = [p["id"] for p in atlas.data["parts"]
           if p["id"].startswith("VHF") and p["name"].endswith(f"({side})")
           and p["name"].split(" (")[0] in lib["HIP"] + lib["THIGH"]]
    first = {i: atlas.mesh(i) for i in ids}
    moved = {i: aligned(first[i][0], atlas.parts[i]["name"].split(" (")[0], side) for i in ids}
    every = np.vstack([v for v, _ in first.values()] + list(moved.values()))
    grid = lib["Grid"](every.min(0) - 10, every.max(0) + 10)

    def is_bone(p):
        name, (low, high) = p["name"], p["bounds"]
        near = name.endswith(f"({side})") or side in name.lower() or name in ("Sacrum", "Coccyx") or "umbar" in name
        hand = low[1] > 0.7 and p["id"].startswith("BH")
        return p["system"] == "skeletal" and near and high[1] < 1.13 and not hand

    solid = grid.solid([atlas.mesh(p["id"]) for p in atlas.data["parts"] if is_bone(p)])
    # Compact and spongy bone are separate shells. Close the seams between them.
    solid = nd.binary_fill_holes(nd.binary_closing(np.pad(solid, 5), iterations=2))[5:-5, 5:-5, 5:-5]

    def in_bone(meshes):
        return sum((grid.solid([m]) & solid).sum() for m in meshes) / 1000

    skin = lib["Skin"](atlas, 4)
    whole = shared_field(np.vstack([moved[i] for i in ids]), lib["Distance"](grid, solid, 0.8), skin)
    near, skin, at = lib["Distance"](grid, solid, 0.7), lib["Skin"](atlas, 3), 0

    def push(q):
        d, away = near(q)
        out = (0.5 - d).clip(0, 6)[:, None] * away
        height, normal, reach = skin.depth(q)
        high = (height > -1.5) & (reach < 25)
        out[high] -= (height[high] + 1.5)[:, None] * normal[high]
        return out

    new = {}
    for i in ids:
        v, f = first[i]
        _, same = lib["weld"](v)
        points = np.zeros((same.max() + 1, 3))
        points[same] = whole[at : at + len(v)]
        at += len(v)
        name = atlas.parts[i]["name"].split(" (")[0]
        new[i] = ease(v, lib["yield_to"](points, same[f], push, 14, 5)[same], name)
    print(side, "muscle inside bone %.1f to %.1f mL" % (
        in_bone(first.values()), in_bone([(new[i], first[i][1]) for i in ids])))
    return new


def clear_short_head(atlas, pid, side):
    """Leave a small gap around the short head of biceps above the knee."""
    v, f = atlas.mesh(pid)
    grid = lib["Grid"](v.min(0) - 12, v.max(0) + 12)
    others = [p["id"] for p in atlas.data["parts"]
              if p["name"] == f"Femur ({side})" or p["id"] != pid and p["id"].startswith("VHF")
              and p["name"].endswith(f"({side})")]
    near = lib["Distance"](grid, grid.solid([atlas.mesh(i) for i in others]), 0.6)

    def push(q):
        d, away = near(q)
        return (1.5 - d).clip(0, 3)[:, None] * away

    _, same = lib["weld"](v)
    points = np.zeros((same.max() + 1, 3))
    points[same] = v
    hold = ((points[:, 1] - KNEE[0]) / 40).clip(0, 1)[:, None]
    atlas.put(pid, lib["yield_to"](points, same[f], push, 24, 3, hold)[same])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    atlas = lib["Atlas"]()
    digest = hashlib.sha256(atlas.raw("VHF0000") + atlas.raw("VHF0075")).hexdigest()[:16]
    assert digest == SOURCE, "The leg muscles are not the imported source: " + digest
    fitted = {}
    for side in ("left", "right"):
        fitted.update(leg(atlas, side))
    for pid, v in fitted.items():
        atlas.put(pid, v)
    clear_short_head(atlas, "VHF0004", "left")
    clear_short_head(atlas, "VHF0042", "right")
    if args.apply:
        atlas.save()


if __name__ == "__main__":
    main()
