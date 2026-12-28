# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["numpy==2.4.6","scipy==1.17.1"]
# ///
"""Seat the two HRA rectus femoris bellies on the female quadriceps.

Run uv run scripts/fit-female-rectus.py --source female-5.bin.gz --apply, where
the source is the HRA buffer as first imported, for example
git show 85eb395:public/models/female-5.bin.gz > /tmp/female-5.bin.gz
The source belly floats about 1 cm in front of the other thigh muscles. Both
ends stay on the pelvis and the quadriceps tendon. Between them the belly
moves back at its own width until it rests on the vasti, along one smooth
curve, and its underside then yields to their shape.
"""

import argparse
import gzip
import hashlib
import runpy
from pathlib import Path

import numpy as np
from scipy.interpolate import PchipInterpolator

lib = runpy.run_path(str(Path(__file__).with_name("lib") / "female_legs.py"))
SIDES = {
    "HRAF0394": ("left", "VHF0009", "f5e125708c845c03"),
    "HRAF0396": ("right", "VHF0047", "16dfb6f2594a27a7"),
}
HEIGHT = np.array([505, 560, 590, 620, 650, 680, 710, 740, 770, 800, 855.0])
# How freely each height may move. The ends are attachments.
FREE = np.array([0, 0.6, 0.9, 1, 1, 1, 1, 0.95, 0.75, 0.3, 0])
SEAT = np.array([0, 0.45, 0.8, 1, 1, 1, 1, 1, 1, 0.8, 0])
THICKNESS = 1.05
TOWARD_DONOR = 0.5  # share of the sideways step to the donor's own muscle
CONTACT = 0.2  # share of the underside that may first touch the vasti


def middle(v, axis):
    out = np.full(len(HEIGHT), np.nan)
    for i, h in enumerate(HEIGHT):
        s = v[abs(v[:, 1] - h) < 9][:, axis]
        if len(s) > 3:
            out[i] = (s.min() + s.max()) / 2
    return out


def blur(values, weights):
    n = len(weights) // 2
    return np.convolve(np.pad(values, n, "edge"), weights, "valid")


def fit(atlas, v, f, side, donor):
    y = v[:, 1].clip(HEIGHT[0], HEIGHT[-1])
    curve = lambda values: PchipInterpolator(HEIGHT, values)(y)
    x0, z0 = middle(v, 0), middle(v, 2)
    for i, end in ((0, v[:, 1] < 512), (-1, v[:, 1] > 845)):
        x0[i], z0[i] = v[end].mean(0)[[0, 2]]
    step = middle(atlas.mesh(donor)[0], 0) - x0
    step = np.where(np.isfinite(step), step, 0) * FREE * TOWARD_DONOR
    step = blur(step, [0.1, 0.25, 0.3, 0.25, 0.1]) * np.minimum(1, FREE * 2)
    out = v.copy()
    out[:, 0] += curve(step)
    out[:, 2] = curve(z0) + curve(1 + (THICKNESS - 1) * FREE) * (v[:, 2] - curve(z0))

    vasti = atlas.named(*[f"Vastus {k} ({side})" for k in ("lateralis", "medialis", "intermedius")])
    low = np.array([-10 if side == "left" else -250, 440, -140])
    grid = lib["Grid"](low, low + [260, 460, 190])
    solid = grid.solid([atlas.mesh(p) for p in vasti])
    front = np.where(solid.any(2), low[2] + grid.shape[2] - np.argmax(solid[:, :, ::-1], 2), np.nan)
    back = np.full(len(HEIGHT), np.nan)
    for i, h in enumerate(HEIGHT):
        s = out[abs(v[:, 1] - h) < 12]
        s = s[s[:, 2] < np.quantile(s[:, 2], 0.5)]
        cell = (s[:, :2] - low[:2]).astype(int).clip(0, grid.shape[:2] - 1)
        gap = s[:, 2] - front[cell[:, 0], cell[:, 1]]
        if np.isfinite(gap).sum() > 4 and FREE[i] > 0.5:
            back[i] = -np.nanquantile(gap, CONTACT)
    known = np.isfinite(back)
    back = np.where(known, back, np.interp(HEIGHT, HEIGHT[known], back[known]))
    back *= np.where(FREE > 0.5, 1, FREE / 0.75)
    back = blur(back, [0.25, 0.5, 0.25]).clip(-32, 4) * SEAT
    out[:, 2] += curve(back)

    _, same = lib["weld"](v)
    points = np.zeros((same.max() + 1, 3))
    points[same] = out
    near = lib["Distance"](grid, solid)

    def push(q):
        d, away = near(q)
        return (0.3 - d).clip(0, 5)[:, None] * away

    hold = (np.minimum(points[:, 1] - 507, 853 - points[:, 1]) / 25).clip(0, 1)[:, None]
    return lib["yield_to"](points, same[f], push, 20, 4, hold)[same]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    atlas = lib["Atlas"]()
    source = gzip.decompress(args.source.read_bytes())
    for pid, (side, donor, digest) in SIDES.items():
        p = atlas.parts[pid]
        raw = source[p["positions"] : p["positions"] + p["vertexCount"] * 12]
        assert hashlib.sha256(raw).hexdigest()[:16] == digest, pid + " is not the source mesh"
        v = np.frombuffer(raw, "<f4").reshape(-1, 3) * 1000.0
        f = atlas.mesh(pid)[1]
        new = fit(atlas, v, f, side, donor)
        a, b, c = new[f].transpose(1, 0, 2)
        volume = abs((a * np.cross(b, c)).sum() / 6000)
        print(pid, "volume %.0f mL, largest move %.1f mm" % (
            volume, np.linalg.norm(new - v, axis=1).max()))
        atlas.put(pid, new)
    if args.apply:
        atlas.save()


if __name__ == "__main__":
    main()
