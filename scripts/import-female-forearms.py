# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["numpy==2.4.6","scipy==1.17.1"]
# ///
"""Carry the male arm and hand muscles onto the female arm bones.

Run uv run scripts/import-female-forearms.py --apply, after
register-female-skeleton.py --forearms.

Shapes are BodyParts3D 4.0 (CC BY 4.0). Every arm and hand bone of the male model is
laid on the matching female bone, section by section along its length, and the space
between the bones carries the muscles. The source surfaces keep their triangles
and their fiber relief. Where a muscle would touch bone or come too close to the
skin, a smooth field moves it together with its neighbors, so the relief stays.
Nothing here is traced from the female donor. The fit is approximate.
"""

import argparse
import gzip
import json
import runpy
from pathlib import Path

import numpy as np
from scipy import ndimage as nd
from scipy.interpolate import RBFInterpolator
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

HERE = Path(__file__).resolve().parent
legs = runpy.run_path(str(HERE / "lib" / "female_legs.py"))
MODELS = legs["MODELS"]
FILE = "forearm-female.bin"
SOURCE = "BodyParts3D male model, fitted to the female bones"
SIDES = {"left": 1, "right": -1}

# Female bone and the left male bone that matches it.
BONES = {
    "SCAPULA": "FJ3279", "HUMERUS": "FJ3262", "ULNA": "FJ3286", "RADIUS": "FJ3277", "SCAPHOID": "FJ3278", "LUNATE": "FJ3268", "CAPITATE": "FJ3257",
    "HAMATE": "FJ3261", "TRIQUETRUM": "FJ3285", "PISIFORM": "FJ3276", "TRAPEZIUM": "FJ3283", "METACARPAL_1": "FJ3240",
    "METACARPAL_2": "FJ3243", "METACARPAL_3": "FJ3246", "METACARPAL_4": "FJ3249", "METACARPAL_5": "FJ3252"}
FINGERS = {1: ("FJ3318", "FJ3188"), 2: ("FJ3313", "FJ3296", "FJ3183"), 3: ("FJ3316", "FJ3299", "FJ3186"),
           4: ("FJ3317", "FJ3291", "FJ3187"), 5: ("FJ3314", "FJ3297", "FJ3184")}
PADDED = ("SCAPHOID", "TRAPEZIUM", "METACARPAL_1", "HAMATE", "METACARPAL_5")
MUSCLES = {
    "pronator-teres": ("pronator teres", ("FJ1474M", "FJ1516M")),
    "flexor-carpi-radialis": ("flexor carpi radialis", ("FJ1496M",)),
    "flexor-carpi-ulnaris": ("flexor carpi ulnaris", ("FJ1473M", "FJ1518M")),
    "fds": ("flexor digitorum superficialis", ("FJ1475M", "FJ1499M")),
    "fdp": ("flexor digitorum profundus", ("FJ1497M",)),
    "fpl": ("flexor pollicis longus", ("FJ1498M",)),
    "pronator-quadratus": ("pronator quadratus", ("FJ1503M",)),
    "brachioradialis": ("brachioradialis", ("FJ1487M",)),
    "ecrl": ("extensor carpi radialis longus", ("FJ1490M",)),
    "ecrb": ("extensor carpi radialis brevis", ("FJ1489M",)),
    "extensor-digitorum": ("extensor digitorum", ("FJ1492M",)),
    "edm": ("extensor digiti minimi", ("FJ1491M",)),
    "ecu": ("extensor carpi ulnaris", ("FJ1472M", "FJ1517M")),
    "anconeus": ("anconeus", ("FJ1485M",)),
    "supinator": ("supinator", ("FJ1505M",)),
    "apl": ("abductor pollicis longus", ("FJ1484M",)),
    "epb": ("extensor pollicis brevis", ("FJ1494M",)),
    "epl": ("extensor pollicis longus", ("FJ1495M",)),
    "extensor-indicis": ("extensor indicis", ("FJ1493M",)),
    "apb": ("abductor pollicis brevis", ("FJ1483M",)),
    "fpb": ("flexor pollicis brevis", ("FJ1514M", "FJ1469M")),
    "opponens-pollicis": ("opponens pollicis", ("FJ1501M",)),
    "adductor-pollicis": ("adductor pollicis", ("FJ1481M", "FJ1515M")),
    "adm": ("abductor digiti minimi of SIDE hand", ("FJ1466M",)),
    "fdmb": ("flexor digiti minimi brevis of SIDE hand", ("FJ1470M",)),
    "odm": ("opponens digiti minimi of SIDE hand", ("FJ1482M",)),
    "lumbricals": ("set of lumbricals of SIDE hand", ("FJ1510M",)),
    "dorsal-interossei": ("set of dorsal interossei of SIDE hand", ("FJ1509M",)),
    "palmar-interossei": ("set of palmar interossei of SIDE hand", ("FJ1511M",))}

# Carried with the forearm, so that they cross the elbow together.
UPPER_ARM = {
    "biceps-brachii": ("biceps brachii", ("FJ1478M", "FJ1512M")),
    "brachialis": ("brachialis", ("FJ1486M",)),
    "triceps-brachii": ("triceps brachii", ("FJ1477M", "FJ1479M", "FJ1480M"))}


class Male:
    def __init__(self):
        self.data, self.chunks = json.loads((MODELS / "atlas.json").read_text()), {}
        self.parts = {p["id"]: p for p in self.data["parts"]}

    def mesh(self, pid):
        """Points in mm, faces and the normals the source came with."""
        p = self.parts[pid]
        name = Path(self.data["chunks"][p["chunk"]]["gzip"]).name
        if name not in self.chunks:
            self.chunks[name] = gzip.decompress((MODELS / name).read_bytes())
        b, n = self.chunks[name], p["vertexCount"]
        return (np.frombuffer(b, "<f4", 3 * n, p["positions"]).reshape(-1, 3) * 1000.0,
                np.frombuffer(b, "<u4", p["indexCount"], p["indices"]).reshape(-1, 3).astype(int),
                np.frombuffer(b, "<i2", 3 * n, p["normals"]).reshape(-1, 3) / 32767.0)


def sample(v, t, n, seed):
    r = np.random.default_rng(seed)
    a = v[t]
    area = np.linalg.norm(np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]), axis=1)
    i, u = r.choice(len(t), n, p=area / area.sum()), r.random((n, 2))
    u = np.where(u.sum(1, keepdims=True) > 1, 1 - u, u)
    return a[i, 0] + u[:, :1] * (a[i, 1] - a[i, 0]) + u[:, 1:] * (a[i, 2] - a[i, 0])


def axis(p):
    v = np.linalg.svd(p - p.mean(0), full_matrices=False)[2][0]
    return v if v[1] > 0 else -v


def lay(a, b, starts, rounds=50):
    """Turn, move and scale one bone onto another. Best of many starts."""
    tree, best = cKDTree(b), None
    for m in (q.as_matrix() for q in starts):
        s, c, t = np.linalg.norm(b - b.mean(0)) / np.linalg.norm(a - a.mean(0)), a.mean(0), b.mean(0)
        for _ in range(rounds):
            x = s * (a - c) @ m.T + t
            d, i = tree.query(x)
            e, j = cKDTree(x).query(b)
            p, q = np.r_[a, a[j]], np.r_[b[i], b]
            mp, mq = p.mean(0), q.mean(0)
            u, w, k = np.linalg.svd((p - mp).T @ (q - mq))
            sign = np.array([1, 1, np.sign(np.linalg.det(u @ k))])
            m = (u @ np.diag(sign) @ k).T
            s = (w * sign).sum() / ((p - mp) ** 2).sum()
            t = mq - s * (mp - c) @ m.T
        error = np.sqrt((np.r_[d, e] ** 2).mean())
        if best is None or error < best[0]:
            best = error, m, s, c, t
    return best


def angle(way, up, ref):
    way, ref = (x - up * (x @ up) for x in (way, ref))
    ref = ref / np.linalg.norm(ref)
    return np.arctan2(way @ np.cross(up, ref), way @ ref)


def share(p, up):
    """Place along a bone, 0 at its lower and 1 at its upper end."""
    t = p @ up
    return (t - t.min()) / np.ptp(t)


def elbow_line(h):
    u = axis(h)
    d = h[(h - h.mean(0)) @ u < ((h - h.mean(0)) @ u).min() + 28]
    d = d - d.mean(0)
    w = np.linalg.svd(d - np.outer(d @ u, u), full_matrices=False)[2][0]
    return w * np.sign(w[0])


def middle_line(p, up, rows=15):
    t = share(p, up)
    grid = np.linspace(0, 1, rows)
    return grid, np.stack([np.average(p, axis=0, weights=np.exp(-0.5 * ((t - g) / 0.05) ** 2)) for g in grid])


def long_bone(a, b, turn_matrix, extra=None):
    """Sections of the male bone onto the same share of the female bone's length."""
    up, female_axis = axis(a), axis(b)
    t = share(a, up)
    g, ca = middle_line(a, up)
    _, cb = middle_line(b, female_axis)
    at = lambda c, t: np.stack([np.interp(t, g, x) for x in c.T], 1)
    ends = b[(b @ female_axis).argmin()] @ female_axis, b[(b @ female_axis).argmax()] @ female_axis
    off = (a - at(ca, t)) @ turn_matrix.T
    off -= np.outer(off @ female_axis, female_axis)
    if extra is not None:
        off = Rotation.from_rotvec(np.outer(extra(t), female_axis)).apply(off)
    wide = lambda p, c, up: np.median(np.linalg.norm((p - at(c, share(p, up))), axis=1))
    off *= wide(b, cb, female_axis) / wide(a, ca, up)
    x = at(cb, t) + off
    x += np.outer(ends[0] + t * (ends[1] - ends[0]) - x @ female_axis, female_axis)
    return x


def onto(x, a, tree):
    """Pull evenly onto the surface, so the skin of the bone does not fold."""
    pull = tree.data[tree.query(x)[1]] - x
    return x + pull[cKDTree(a).query(a, 20)[1]].mean(1)


def spread_out(a, x, n):
    first, far = [0], np.full(len(a), 1e9)
    for _ in range(min(n, len(a)) - 1):
        far = np.minimum(far, np.linalg.norm(a - a[first[-1]], axis=1))
        first.append(int(far.argmax()))
    return a[first], x[first]


def controls(male, target):
    """Matching points on the male and female bones. target(name) gives the female bone as a left one."""
    out = []
    small = ("SCAPHOID", "LUNATE", "CAPITATE", "HAMATE", "TRIQUETRUM", "PISIFORM", "TRAPEZIUM")
    male_points, female_points = (np.array([f(n).mean(0) for n in small]) for f in (lambda n: male.mesh(BONES[n])[0], lambda n: target(n)[0]))
    wrist = Rotation.align_vectors(female_points - female_points.mean(0), male_points - male_points.mean(0))[0]
    for k, (name, pid) in enumerate(BONES.items()):
        v, f, _ = male.mesh(pid)
        a, b = sample(v, f, 1500, k), sample(*target(name), 1500, 50 + k)
        tree = cKDTree(sample(*target(name), 14000, 90 + k))
        up, female_axis = axis(a), axis(b)
        base = Rotation.align_vectors([female_axis], [up])[0]
        if name == "RADIUS":
            line = elbow_line(male.mesh(BONES["HUMERUS"])[0]), elbow_line(target("HUMERUS")[0])
            tip = lambda p, u: p[share(p, u) < 0.012].mean(0) - p[share(p, u) < 0.06].mean(0)
            low = angle(tip(sample(*target(name), 9000, 1), female_axis), female_axis, line[1]) - angle(tip(sample(v, f, 9000, 1), up), up, line[0])
            low = (low + np.pi) % (2 * np.pi) - np.pi
            zero = angle(base.as_matrix() @ line[0], female_axis, line[1])
            # The round head turns inside the muscles. The rest of the turn grows toward the wrist.
            way = -1 if angle(np.cross(female_axis, line[1]), female_axis, line[1]) < 0 else 1
            x = long_bone(a, b, base.as_matrix(), lambda t: way * (np.interp(t, [0.05, 0.92], [low, 0.0]) - zero))
            print("  radius turned %.0f degrees against the male one" % np.degrees(low))
        elif name in ("SCAPULA", "ULNA", "HUMERUS") or name.startswith("META"):
            starts = [Rotation.from_rotvec(female_axis * np.radians(d)) * base for d in range(0, 360, 20)]
            error, m, s, c, z = lay(a, b, starts)
            x = s * (a - c) @ m.T + z if name == "SCAPULA" else long_bone(a, b, m)
        else:
            # A round wrist bone also fits back to front. Start from the turn of the whole wrist.
            starts = [Rotation.from_euler("yxz", (p, q, r), degrees=True) * wrist for p in (-20, 0, 20) for q in (-20, 0, 20) for r in (-20, 0, 20)]
            error, m, s, c, z = lay(a, b, starts)
            x = s * (a - c) @ m.T + z
        x = onto(x, a, tree)
        if name in PADDED:
            # The pads of thumb and little finger stand on these bones. Carry the depth above them as well.
            c = v[f]
            n = np.cross(c[:, 1] - c[:, 0], c[:, 2] - c[:, 0])
            n = (n / (np.linalg.norm(n, axis=1)[:, None] + 1e-9))[cKDTree(c.mean(1)).query(a)[1]]
            front = np.nonzero(n[:, 2] > 0.35)[0]
            for high in (6.0, 12.0):
                out.append(spread_out(a[front] + n[front] * high, x[front] + n[front] @ m.T * high * 0.95, 24))
        out.append(spread_out(a, x, {"SCAPULA": 260, "HUMERUS": 380, "ULNA": 320, "RADIUS": 320}.get(name, 60)))
    for k, ids in FINGERS.items():
        # The female finger is one mesh, the male ones are two or three. Match shares of the whole length.
        b = sample(*target(f"PHALANGE_HAND_{k}"), 2500, 200 + k)
        root = target(f"METACARPAL_{k}")[0].mean(0)
        female_axis = np.linalg.svd(b - b.mean(0), full_matrices=False)[2][0]
        female_axis *= np.sign(female_axis @ (b.mean(0) - root))
        g, cb = middle_line(b, female_axis)
        tree, start, parts = cKDTree(b), male.mesh(BONES[f"METACARPAL_{k}"])[0].mean(0), []
        for pid in ids:
            v, f, _ = male.mesh(pid)
            p = sample(v, f, 700, k)
            u = np.linalg.svd(p - p.mean(0), full_matrices=False)[2][0]
            parts.append((p, u * np.sign(u @ (p.mean(0) - start))))
            start = p.mean(0)
        size = np.array([np.ptp(p @ u) for p, u in parts])
        done = np.r_[0, np.cumsum(size)] / size.sum()
        for i, (p, u) in enumerate(parts):
            t = done[i] + share(p, u) * (done[i + 1] - done[i])
            c = np.stack([np.interp(t, g, x) for x in cb.T], 1)
            along = np.stack([np.interp(np.clip(t + 0.03, 0, 1), g, x) - np.interp(np.clip(t - 0.03, 0, 1), g, x) for x in cb.T], 1)
            along /= np.linalg.norm(along, axis=1)[:, None]
            _, ca = middle_line(p, u)
            off = p - np.stack([np.interp(share(p, u), g, x) for x in ca.T], 1)
            palm = np.array([0, 0, 1.0]) - u * u[2]
            palm /= np.linalg.norm(palm)
            side = np.cross(u, palm)
            hp = np.array([0, 0, 1.0]) - along * along[:, 2:]
            hp /= np.linalg.norm(hp, axis=1)[:, None]
            x = c + (off @ palm)[:, None] * hp * 0.9 + (off @ side)[:, None] * np.cross(along, hp) * 0.9
            out.append(spread_out(p, onto(x, p, tree), 40))
            # Hold the tendons at their distance in front of and behind the finger.
            for high in (7.0, -6.0):
                rows = np.linspace(0.1, 0.9, 6)
                mid = lambda c, r: np.stack([np.interp(r, g, q) for q in c.T], 1)
                share_of_all = done[i] + rows * (done[i + 1] - done[i])
                near = np.abs(t[:, None] - share_of_all[None]).argmin(0)
                out.append((mid(ca, rows) + palm * high, mid(cb, share_of_all) + hp[near] * high * 0.9))
    return np.vstack([p for p, _ in out]), np.vstack([q for _, q in out])


def signed(solid):
    """Distance to a surface in mm, negative inside."""
    return (nd.distance_transform_edt(~solid) - nd.distance_transform_edt(solid)).astype("f4")


class Field:
    """Signed distance on a one millimeter grid, and the way out of the surface."""

    def __init__(self, meshes, low, high):
        self.low = np.asarray(low, float)
        self.d = signed(legs["Grid"](self.low, high).solid(meshes))
        self.way = np.stack(np.gradient(nd.gaussian_filter(np.clip(self.d, -20, 20), 1.2)))

    def at(self, g, p):
        return nd.map_coordinates(g, (p - self.low - 0.5).T, order=1, mode="nearest")

    def dist(self, p):
        return self.at(self.d, p)

    def out(self, p):
        w = np.stack([self.at(x, p) for x in self.way], 1)
        return w / (np.linalg.norm(w, axis=1)[:, None] + 1e-6)


def settle(points, weight, bone, skin, touch, cover=1.3):
    """Move everything together, by one smooth field, until it clears bone and skin.

    touch is how close each point already is to bone on him: attachments stay attached.
    The field varies over about a centimeter, much wider than a fiber, so the relief is kept.
    """
    p, cell, low = points.copy(), 3.0, points.min(0) - 25
    shape = tuple(np.ceil((points.max(0) + 25 - low) / cell).astype(int))
    for turn in range(60):
        need = np.clip(np.minimum(touch, 0.3) - bone.dist(p), 0, 3)[:, None] * bone.out(p)
        need -= np.clip(skin.dist(p) + cover, 0, 3)[:, None] * skin.out(p)
        size = np.linalg.norm(need, axis=1)
        if turn % 20 == 0 or turn == 59:
            print("    round %d: %d of %d points off by over 0.3 mm, at most %.1f" % (turn, (size > 0.3).sum(), len(p), size.max()))
        q, wide = (p - low) / cell, 3.0 if turn < 20 else 1.8 if turn < 40 else 1.0
        i = np.clip(np.round(q).astype(int), 0, np.array(shape) - 1)
        # Points in need count for more than the ones that are fine.
        w = weight * (0.15 + size)
        flat = np.ravel_multi_index(i.T, shape)
        mass = nd.gaussian_filter(np.bincount(flat, w, np.prod(shape)).reshape(shape), wide)
        move = [nd.gaussian_filter(np.bincount(flat, w * need[:, k], np.prod(shape)).reshape(shape), wide) / (mass + 1e-9) for k in range(3)]
        p += 0.9 * np.stack([nd.map_coordinates(m, q.T, order=1, mode="nearest") for m in move], 1)
    return p


def corner_normals(v, f):
    n, c = np.zeros_like(v), np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    for k in range(3):
        np.add.at(n, f[:, k], c)
    return n / (np.linalg.norm(n, axis=1)[:, None] + 1e-12)


def merged(male, ids):
    v, f, n, count = [], [], [], 0
    for i in ids:
        a, b, c = male.mesh(i)
        v.append(a), f.append(b + count), n.append(c)
        count += len(a)
    return np.vstack(v), np.vstack(f), np.vstack(n)


def build(atlas, male, side, muscles):
    """All muscles of one arm: key -> points, faces, normals."""
    s = SIDES[side]
    flip = np.array([s, 1.0, 1.0])
    female_bone = lambda n: (lambda v, f: (v * flip, f if s > 0 else f[:, ::-1]))(*atlas.mesh(f"BH:{n}_{side.upper()}"))
    p, q = controls(male, female_bone)
    warp = RBFInterpolator(p, q, kernel="linear", smoothing=2.0, degree=1)
    names = list(BONES) + ["TRAPEZOID"] + [f"PHALANGE_HAND_{k}" for k in FINGERS]
    his_bones = [male.mesh(i)[:2] for i in [*BONES.values(), *(x for ids in FINGERS.values() for x in ids)]]
    source = {k: merged(male, ids) for k, (_, ids) in muscles.items()}
    old = np.vstack([v for v, _, _ in source.values()])
    touch = Field(his_bones, old.min(0) - 12, old.max(0) + 12).dist(old)
    new = np.vstack([warp(v) for v, _, _ in source.values()])
    box = new.min(0) - 14, new.max(0) + 14
    skin = atlas.mesh("HRAF0003")
    bone, skin = Field([female_bone(n) for n in names], *box), Field([(skin[0] * flip, skin[1] if s > 0 else skin[1][:, ::-1])], *box)
    # Points sit closer together on small muscles. Give each the area it stands for.
    weight = np.concatenate([np.full(len(v), np.linalg.norm(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1).sum() / len(v))
                             for v, f, _ in source.values()])
    new = settle(new, weight / weight.mean(), bone, skin, touch)
    out, at = {}, 0
    for k, (v, f, n) in source.items():
        x, at = new[at:at + len(v)], at + len(v)
        n = n + corner_normals(x, f) - corner_normals(v, f)
        n /= np.linalg.norm(n, axis=1)[:, None] + 1e-9
        volume = lambda v: abs(np.einsum("ij,ij->", v[f[:, 0]], np.cross(v[f[:, 1]], v[f[:, 2]]))) / 6000
        print("%-20s %-5s %5.1f mL, male %5.1f. In bone %.1f mm at most (male %.1f), skin at least %.1f mm away" % (
            k, side, volume(x), volume(v), -bone.dist(x).min(), -touch[at - len(v):at].min(), -skin.dist(x).max()), flush=True)
        out[k] = x * flip, f if s > 0 else f[:, ::-1], n * flip
    return out


def save(atlas, made, muscles):
    data, buffer = atlas.data, bytearray()
    ids = {f"FIT:fbp-{k}-{s[0]}" for k in (*MUSCLES, *UPPER_ARM) for s in SIDES} | {f"FIT:fbp-{k}" for k in UPPER_ARM}
    data["parts"] = [p for p in data["parts"] if p["id"] not in ids]
    data["concepts"] = [c for c in data["concepts"] if c["id"] not in ids]
    slot = next((i for i, c in enumerate(data["chunks"]) if c["url"].endswith("/" + FILE)), len(data["chunks"]))

    def pack(values):
        buffer.extend(bytes(-len(buffer) % 4))
        buffer.extend(values.tobytes())
        return len(buffer) - values.nbytes

    for key, (name, _) in muscles.items():
        for side in SIDES:
            v, f, n = made[side][key]
            x = (v / 1000).astype("<f4")
            label = name.replace("SIDE", side) if "SIDE" in name else f"{side} {name}"
            label, i = label[0].upper() + label[1:], f"FIT:fbp-{key}-{side[0]}"
            data["parts"].append({
                "id": i, "name": label, "conceptId": i, "system": "muscular", "chunk": slot, "positions": pack(x),
                "normals": pack(np.rint(n * 32767).astype("<i2")), "indices": pack(f.astype("<u4")), "vertexCount": len(v),
                "indexCount": int(f.size), "bounds": [x.min(0).tolist(), x.max(0).tolist()], "fittedSource": SOURCE})
            data["concepts"].append({"id": i, "name": label, "elements": [i]})
    for key, (name, _) in UPPER_ARM.items():
        data["concepts"].append({"id": f"FIT:fbp-{key}", "name": name[0].upper() + name[1:], "elements": [f"FIT:fbp-{key}-l", f"FIT:fbp-{key}-r"]})
    zipped = gzip.compress(bytes(buffer), 9, mtime=0)
    data["chunks"][slot:slot + 1] = [{"url": f"/models/{FILE}", "bytes": len(buffer), "gzip": f"/models/{FILE}.gz", "gzipBytes": len(zipped)}]
    data["triangles"] = sum(p["indexCount"] // 3 for p in data["parts"])
    (MODELS / (FILE + ".gz")).write_bytes(zipped)
    atlas.path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    print(len(muscles) * 2, "parts,", len(zipped), "bytes")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--apply", action="store_true", help="write the model")
    args = parser.parse_args()
    muscles = MUSCLES | UPPER_ARM
    atlas, male = legs["Atlas"](), Male()
    made = {side: build(atlas, male, side, muscles) for side in SIDES}
    if args.apply:
        save(atlas, made, muscles)


if __name__ == "__main__":
    main()
