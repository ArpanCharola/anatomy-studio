# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["numpy","scipy","trimesh","rtree"]
# ///
"""Ease the male skin outward over the thighs.
uv run scripts/fit-male-thigh-skin.py

The skin is tight over the inner and outer thigh. The great saphenous veins,
gracilis, iliotibial tracts and vastus lateralis came through it. Only the skin
moves, and only sideways. This writes the thigh grids that
app/male-skin-fit.ts applies. Lengths in millimeters.
"""

import gzip
import json
from pathlib import Path

import numpy as np
import trimesh
from scipy.optimize import minimize
from trimesh.ray.ray_triangle import RayMeshIntersector

root = Path(__file__).parents[1]
models = root / "public/models"
target = root / "app/male-skin-fit.json"
atlas = json.loads((models / "atlas.json").read_text())
SKIN = "FJ2810"
MARGIN = 0.7
ROWS, COLS = 12, 10  # y from 484 by 26, z from -100 by 22
files = {}


def load(part):
    url = atlas["chunks"][part["chunk"]]["url"]
    if url not in files:
        files[url] = gzip.open(models / (Path(url).name.removesuffix(".gz") + ".gz")).read()
    b = files[url]
    v = np.frombuffer(b, "<f4", part["vertexCount"] * 3, part["positions"]).reshape(-1, 3)
    return v.astype(float) * 1000, np.frombuffer(b, "<u4", part["indexCount"], part["indices"]).reshape(-1, 3)


def fade(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def cubic(d):
    t = np.abs(d)
    return np.where(t < 1, 2 / 3 - t * t + 0.5 * t**3, np.where(t < 2, (2 - t) ** 3 / 6, 0))


def basis(y, z, inner):
    r = cubic((y[:, None] - 484) / 26 - np.arange(ROWS))
    c = cubic((z[:, None] + 100) / 22 - np.arange(COLS))
    if inner:  # Stay clear of the fold at the groin.
        ends = fade(476, 512, y) * fade(706, 668, y) * fade(8, -14, z) * fade(-104, -48, z)
    else:
        ends = fade(480, 524, y) * fade(790, 712, y)
    return (r[:, :, None] * c[:, None, :]).reshape(len(y), -1) * ends[:, None]


def moved(v, grids):
    """Signed sideways shift for skin points. Mirrors thigh() in male-skin-fit.ts."""
    x, y, z = np.abs(v[:, 0]), v[:, 1], v[:, 2]
    a, b, dx = basis(y, z, True), basis(y, z, False), np.zeros(len(v))
    for side, name in ((-1, "thighRight"), (1, "thighLeft")):
        on = (v[:, 0] * side > 0) & (x < 190) & (y > 476) & (y < 790)
        inner, outer = grids[name][: ROWS * COLS], grids[name][ROWS * COLS :]
        shift = (b @ outer) * fade(88, 136, x) - (a @ inner) * fade(90, 36, x)
        dx = np.where(on, side * shift, dx)
    return dx


parts = [p for p in atlas["parts"] if p["bounds"][1][1] > 0.48 and p["bounds"][0][1] < 0.76]
skin_part = next(p for p in parts if p["id"] == SKIN)
skin, faces = load(skin_part)
near = faces[np.abs(skin[faces, 1].mean(1) - 630) < 180]
body = np.concatenate([load(p)[0] for p in parts if p["id"] != SKIN and p["bounds"][1][0] - p["bounds"][0][0] < 0.4])
body = np.unique(body[(body[:, 1] > 494) & (body[:, 1] < 740) & (np.abs(body[:, 0]) < 180)], axis=0)


def poke(grids):
    """How far each body point stands outside the skin, for the four faces."""
    v = skin.copy()
    v[:, 0] += moved(skin, grids)
    ray = RayMeshIntersector(trimesh.Trimesh(v, near, process=False))
    for side, name in ((-1, "thighRight"), (1, "thighLeft")):
        p = body[body[:, 0] * side > 0]
        for inner in (True, False):
            q = p[np.abs(p[:, 0]) < 60] if inner else p[np.abs(p[:, 0]) > 115]
            start = np.column_stack([np.full(len(q), side * (0.01 if inner else 195.0)), q[:, 1], q[:, 2]])
            way = np.tile([side * (1.0 if inner else -1.0), 0, 0], (len(q), 1))
            spot, index, _ = ray.intersects_location(start, way, multiple_hits=False)
            wall = np.abs(spot[:, 0])
            x = np.abs(q[index, 0])
            yield name, inner, q[index], (wall - x) if inner else (x - wall)


def solve(need, points, inner, start):
    """The smoothest nonnegative grid that covers every need."""
    a = basis(points[:, 1], points[:, 2], inner)
    eye = np.eye(ROWS * COLS).reshape(-1, ROWS, COLS)
    bend = np.concatenate([np.diff(eye, 2, 1).reshape(ROWS * COLS, -1), np.diff(eye, 2, 2).reshape(ROWS * COLS, -1)], 1)
    slope = np.concatenate([np.diff(eye, 1, 1).reshape(ROWS * COLS, -1), np.diff(eye, 1, 2).reshape(ROWS * COLS, -1)], 1)
    h = 4 * bend @ bend.T + 4 * slope @ slope.T + 0.5 * np.eye(ROWS * COLS)
    result = minimize(
        lambda g: g @ h @ g / 100, start, jac=lambda g: h @ g / 50, method="SLSQP", bounds=[(0, 8.5)] * len(h),
        constraints={"type": "ineq", "fun": lambda g: a @ g - need, "jac": lambda g: a}, options={"maxiter": 300},
    )
    assert (a @ result.x - need).min() > -0.05, result.message
    return result.x


grids = {n: np.zeros(2 * ROWS * COLS) for n in ("thighRight", "thighLeft")}
wanted = {}
for step in range(6):
    worst = 0
    for name, inner, points, out in poke(grids):
        part = slice(0, ROWS * COLS) if inner else slice(ROWS * COLS, None)
        inside = (points[:, 1] > 500) & (points[:, 1] < (690 if inner else 722)) & ((points[:, 2] < 0) | (not inner))
        print(step, name, "inner" if inner else "outer", "outside", int((out > 0).sum()), "deepest", round(float(out.max()), 2))
        now = basis(points[:, 1], points[:, 2], inner) @ grids[name][part]
        # Only points at the surface matter. Deep ones never bind.
        near_wall = inside & (out > -MARGIN)
        old = wanted.get((name, inner), (np.empty((0, 3)), np.empty(0)))
        want = (np.vstack([old[0], points[near_wall]]), np.concatenate([old[1], (now + out + MARGIN)[near_wall]]))
        # Keep the strongest need in each 4 mm cell.
        cell = np.unique(np.rint(want[0][:, 1:] / 4), axis=0, return_inverse=True)[1].reshape(-1)
        order = np.lexsort((-want[1], cell))
        keep = order[np.unique(cell[order], return_index=True)[1]]
        wanted[name, inner] = want[0][keep], want[1][keep]
        worst = max(worst, float(out[inside].max()))
    if step and worst < -0.25:
        break
    for (name, inner), (points, need) in wanted.items():
        part = slice(0, ROWS * COLS) if inner else slice(ROWS * COLS, None)
        if len(need):
            grids[name][part] = solve(need, points, inner, grids[name][part])

field = json.loads(target.read_text())
for name, g in grids.items():
    field[name] = np.round(g, 3).tolist()
target.write_text(json.dumps(field, separators=(",", ":")) + "\n")
print("largest move", round(float(np.abs(moved(skin, grids)).max()), 2))
