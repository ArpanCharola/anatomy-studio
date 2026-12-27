"""Place the donor photographs on the cut in the female model.

The photographs, the CT and most of the model's skeleton come from the same
donor, so the photographs keep their true size. Each one is anchored by its
vertebral body. This writes the position and the outline of the trunk for every
photograph, and reports how far other labeled structures land from the model.

Usage: python scripts/fit-section-photos.py [--sheet out.png]
Needs numpy, scipy and Pillow.
"""
import json, re, runpy, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from scipy.signal import fftconvolve

ROOT = Path(__file__).resolve().parents[1]
read_chunk = runpy.run_path(str(ROOT / 'scripts/lib/read_chunk.py'))['read_chunk']
atlas = json.loads((ROOT / 'public/models/atlas-female.json').read_text())
manifest = json.loads((ROOT / 'public/sections/female.json').read_text())
BACKGROUND = np.array([19, 20, 22])
ENDS = {int(k): v for k, v in json.loads((ROOT / 'scripts/section-ends.json').read_text())['slices'].items()}
W, H, MM = manifest['width'], manifest['height'], manifest['mmPerPixel']


def photo_mask(name, y):
    """The trunk in one photograph. Arms join it only at the shoulders."""
    im = np.array(Image.open(ROOT / 'public' / name).convert('RGB')).astype(int)
    dark = np.abs(im - BACKGROUND).max(2) < 14
    # Blue freezing medium sticks the hands to the belly. Inside the bowel it is
    # enclosed by the body, and the holes are filled again below.
    dark |= im[..., 2] > im[..., 0] + 20
    # Dark lung and vessels lie inside the body, so keep only large areas that
    # reach the frame. The body itself can touch any side of the frame.
    labels, n = ndi.label(ndi.binary_opening(dark, iterations=1))
    edge = np.unique(np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]]))
    body = ndi.binary_fill_holes(ndi.binary_opening(~np.isin(labels, edge[edge > 0]), iterations=2))
    labels, _ = ndi.label(ndi.binary_opening(body, iterations=5))
    body = ndi.binary_fill_holes(labels == labels[int(H * 0.6), W // 2])
    if y > 1.296:
        return body
    if y < 1.15:
        # A hand or forearm rests on the belly or hip. Shrink the body until it
        # comes loose, then give each point to the nearer core.
        depth = ndi.distance_transform_edt(np.pad(body, 80, mode='edge'))[80:-80, 80:-80]
        for core in range(3, 34, 3):
            seeds, n = ndi.label(depth > core)
            trunk = seeds == seeds[int(H * 0.6), W // 2]
            limb = (seeds > 0) & ~trunk
            if limb.sum() > 120:
                body = body & (ndi.distance_transform_edt(~trunk) < ndi.distance_transform_edt(~limb))
                labels, _ = ndi.label(ndi.binary_opening(body, iterations=5))
                body = ndi.binary_fill_holes(labels == labels[int(H * 0.6), W // 2])
                depth = ndi.distance_transform_edt(np.pad(body, 80, mode='edge'))[80:-80, 80:-80]
        return body
    # Arms are cut off by the frame. Where one rests against the trunk, cut from
    # the crease in front to the crease behind.
    rows = np.indices(body.shape)[0]
    for mirror in (False, True):
        half = body[:, ::-1] if mirror else body
        reach = np.where(half.any(0))[0]
        cols = np.arange(int(W * 0.76), min(W - 6, reach.max() - 5))
        if not len(cols) or reach.max() < W - 4:
            continue
        front = half[:, cols].argmax(0)
        back = H - 1 - half[::-1, cols].argmax(0)
        i, j = int(front.argmax()), int(back.argmin())
        fold = front[i] - front[i:].min() > 4
        under = back[j:].max() - back[j] > 4
        if not (fold or under):
            continue  # The hip reaches the frame.
        i, j = (i if fold else j), (j if under else i)
        line = cols[i] + (rows - front[i]) * (cols[j] - cols[i]) / max(1, back[j] - front[i])
        across = np.indices(body.shape)[1]
        cut = across > line
        body = body & ~(cut[:, ::-1] if mirror else cut)
    labels, _ = ndi.label(ndi.binary_opening(body, iterations=5))
    return ndi.binary_fill_holes(labels == labels[int(H * 0.6), W // 2])


def vertebrae():
    chunks, out = {}, []
    for p in atlas['parts']:
        if p['system'] != 'skeletal' or 'disk' in p['name'] or not re.search(r'vertebra \d|^Sacrum', p['name']):
            continue
        c = p['chunk']
        if c not in chunks:
            chunks[c] = read_chunk(ROOT / 'public/models' / Path(atlas['chunks'][c]['url']).name)
        v = np.frombuffer(chunks[c], '<f4', p['vertexCount'] * 3, p['positions']).reshape(-1, 3)
        out.append((v, np.frombuffer(chunks[c], '<u4', p['indexCount'], p['indices']).reshape(-1, 3)))
    return out


def ct_shift(entry, x, z, bones, n=140, reach=20):
    """How far the CT must move so that its spine meets the model's, in mm.

    The body shifted between the scan and freezing. The model's vertebrae come
    from the same donor, so their outline at this height is the template.
    """
    y, depth = entry['y'], -0.1
    img = Image.new('L', (n, n))
    draw = ImageDraw.Draw(img)
    for v, f in bones:
        h = v[:, 1] - y
        for q in f[(h[f].min(1) < 0) & (h[f].max(1) > 0)]:
            pts = []
            for a, b in ((0, 1), (1, 2), (2, 0)):
                i, j = q[a], q[b]
                if (h[i] < 0) != (h[j] < 0):
                    w = v[i] + h[i] / (h[i] - h[j]) * (v[j] - v[i])
                    pts.append((n / 2 + w[0] * 1000, n / 2 - (w[2] - depth) * 1000))
            if len(pts) == 2:
                draw.line(pts, fill=1, width=2)
    template = ndi.gaussian_filter(np.array(img).astype(float), 1.5)
    im = np.array(Image.open(ROOT / 'public' / entry['bone']).convert('L')).astype(float)
    mm = W * MM / im.shape[1]
    size = n + 2 * reach
    row, col = np.indices((size, size)) - size / 2
    ct = ndi.map_coordinates(im, [im.shape[0] / 2 + (row - depth * 1000 + z * 1000) / mm, im.shape[1] / 2 + (col - x * 1000) / mm], order=1)
    ct = ndi.gaussian_filter(np.clip(ct - 110, 0, 120), 1.2)
    score = fftconvolve(ct - ct.mean(), (template - template.mean())[::-1, ::-1], mode='valid')
    down, across = np.unravel_index(score.argmax(), score.shape)
    return reach - across, down - reach


def outline(mask):
    """One simplified ring, in photograph pixels."""
    smooth = ndi.gaussian_filter(np.pad(mask, 2).astype(float), 1.2) > 0.5
    labels, n = ndi.label(smooth)
    if n > 1:
        smooth = labels == np.argmax(np.bincount(labels.ravel())[1:]) + 1
    # Moore neighborhood walk around the boundary.
    around = [(0, -1), (-1, -1), (-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1)]
    start = tuple(np.argwhere(smooth)[0])
    ring, at, back = [start], start, 0
    while True:
        for k in range(1, 9):
            d = (back + k) % 8
            to = (at[0] + around[d][0], at[1] + around[d][1])
            if smooth[to]:
                back = (d + 4) % 8
                at = to
                break
        if at == start:
            break
        ring.append(at)
    pts = np.array([(c - 1.5, r - 1.5) for r, c in ring])

    def thin(p):
        if len(p) < 3:
            return p
        a, b = p[0], p[-1]
        n = np.array([-(b - a)[1], (b - a)[0]])
        size = np.hypot(*n)
        d = np.abs((p - a) @ n) / size if size else np.hypot(*(p - a).T)
        i = int(d.argmax())
        return np.vstack([thin(p[:i + 1])[:-1], thin(p[i:])]) if d[i] > 1.4 else np.array([a, b])

    half = int(np.hypot(*(pts - pts[0]).T).argmax())
    ring = np.vstack([thin(pts[:half + 1])[:-1], thin(np.vstack([pts[half:], pts[:1]]))[:-1]])
    # Half a millimeter inward, so that no background shows at the edge.
    return np.clip(ring, 1, [W - 2, H - 2])


if __name__ == '__main__':
    parts = {p['id']: p for p in atlas['parts']}
    heights = {s['slice']: s['y'] for s in manifest['slices']}
    labels = {}
    number = None
    for line in (ROOT / 'app/section-labels.ts').read_text().splitlines():
        if m := re.match(r"\s*(\d+): \[", line):
            number = int(m[1])
        elif number and (m := re.search(r"name: '([^']+)', x: ([\d.]+), y: ([\d.]+)(?:, ids: \[([^\]]*)\])?", line)):
            labels.setdefault(number, []).append((m[1], float(m[2]) * W, float(m[3]) * H, re.findall(r"'([^']+)'", m[4] or '')))
    # The disk marks the vertebral body. Vertebra bounds include the processes.
    disks = sorted((np.mean([p['bounds'][0], p['bounds'][1]], 0) for p in atlas['parts']
                    if p['name'].startswith('Intervertebral disk of')), key=lambda c: c[1])
    disks = np.array(disks)
    spine = lambda y: np.array([np.interp(y, disks[:, 1], disks[:, 0]), np.interp(y, disks[:, 1], disks[:, 2])])
    MM_ = MM / 1000
    anchors = sorted((heights[n], x, y) for n, rows in labels.items() for name, x, y, _ in rows if name.endswith('vertebral body'))
    anchors = np.array(anchors)
    level = np.array([a[0] for a in anchors])
    offset = np.array([spine(y) - [(px - W / 2) * MM_, (H / 2 - py) * MM_] for y, px, py in anchors])
    # A smooth curve down the body. One label cannot shift a single photograph.
    curve = [np.polynomial.Chebyshev.fit(level, offset[:, k], 4) for k in (0, 1)]
    place = lambda y: np.array([c(np.clip(y, level[0], level[-1])) for c in curve])
    # Above and below the labeled vertebrae, follow the spine itself.
    print('spine residual mm', np.round(np.hypot(*(np.array([place(y) for y in level]) - offset).T) * 1000, 1))

    errors = []
    for n, rows in labels.items():
        y = heights[n]
        for name, px, py, ids in rows:
            box = [parts[i]['bounds'] for i in ids if i in parts and parts[i]['bounds'][0][1] <= y <= parts[i]['bounds'][1][1]]
            if not box or name.endswith('vertebral body'):
                continue
            x, z = place(y) + [(px - W / 2) * MM_, (H / 2 - py) * MM_]
            lo, hi = np.min([b[0] for b in box], 0), np.max([b[1] for b in box], 0)
            gap = np.hypot(max(lo[0] - x, 0, x - hi[0]), max(lo[2] - z, 0, z - hi[2])) * 1000
            errors.append((round(gap, 1), name, n))
    gaps = np.array([e[0] for e in errors])
    print(f'{len(gaps)} other labels: {np.mean(gaps == 0):.0%} inside the bounds of the model part, '
          f'median {np.median(gaps):.1f} mm, 90th percentile {np.percentile(gaps, 90):.1f} mm outside')
    print('furthest', sorted(errors, reverse=True)[:8])

    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(6) as pool:
        masks = np.array(list(pool.map(lambda s: photo_mask(s['photo'], s['y']), manifest['slices'])))
    # The trunk changes slowly along the body, and a resting hand does not. Drop
    # what stands out from the seven nearest slices, below the shoulders.
    torso = int(np.array([s['y'] <= 1.296 for s in manifest['slices']]).sum())
    steady = [np.median(masks[max(0, i - 3):min(torso, i + 4)], axis=0) > 0.5 for i in range(torso)]
    for i in range(torso):
        kept = ndi.binary_opening(masks[i] & ndi.binary_dilation(steady[i], iterations=6), iterations=5)
        labels, _ = ndi.label(kept)
        masks[i] = ndi.binary_fill_holes(labels == labels[int(H * 0.6), W // 2])

    def one(pair):
        s, mask = pair
        ring = outline(mask)
        end = ENDS.get(s['slice'])
        x, z = (end['x'], end['z']) if end else place(s['y'])
        touches = bool(mask[:, :3].any() or mask[:, -3:].any())
        return {'x': round(float(x), 4), 'z': round(float(z), 4), 'ring': np.round(ring).astype(int).ravel().tolist()}, touches

    done = [one(pair) for pair in zip(manifest['slices'], masks)]
    print('frame cuts the outline at', [s['level'] + ':' + str(s['index']) for s, d in zip(manifest['slices'], done) if d[1]])
    bones = vertebrae()
    # The head and pelvis are placed by the skull and hip bones instead.
    trunk = [s for s in manifest['slices'] if s['slice'] not in ENDS]
    spined = [d for d, s in zip(done, manifest['slices']) if s['slice'] not in ENDS]
    with ThreadPoolExecutor(6) as pool:
        moves = np.array(list(pool.map(lambda s: ct_shift(s, *place(s['y']), bones), trunk)), float)
    ys = np.array([s['y'] for s in trunk])
    steady = ndi.median_filter(moves, size=(9, 1), mode='nearest')
    trend = np.array([np.polynomial.Chebyshev.fit(ys, steady[:, k], 6)(ys) for k in (0, 1)]).T
    print('CT moves mm, side %.1f to %.1f, front %.1f to %.1f; median distance of one slice from the curve %.1f' % (
        *np.quantile(trend[:, 0], (0, 1)), *np.quantile(trend[:, 1], (0, 1)), np.median(np.hypot(*(moves - trend).T))))
    for d, (dx, dz) in zip(spined, trend):
        d[0]['ct'] = [round(d[0]['x'] + dx / 1000, 4), round(d[0]['z'] + dz / 1000, 4)]
    for d, s in zip(done, manifest['slices']):
        if s['slice'] in ENDS:
            d[0]['ct'] = ENDS[s['slice']]['ct']
    out = ROOT / 'public/sections/female-place.json'
    out.write_text(json.dumps({'version': 1, 'slices': [d[0] for d in done]}, separators=(',', ':')) + '\n')
    print(out.name, out.stat().st_size, 'bytes', 'points', sum(len(d[0]['ring']) // 2 for d in done))
    if '--sheet' in sys.argv:
        sheet = Image.new('RGB', (W * 4, H * 4), 'white')
        for k, i in enumerate((2, 12, 20, 34, 41, 52, 61, 66, 72, 78, 82, 86, 88, 90, 94, 99)):
            im = Image.open(ROOT / 'public' / manifest['slices'][i]['photo']).convert('RGB')
            ring = done[i][0]['ring']
            ImageDraw.Draw(im).line([*zip(ring[::2], ring[1::2]), tuple(ring[:2])], fill=(0, 255, 160), width=3)
            sheet.paste(im, (k % 4 * W, k // 4 * H))
        sheet.resize((W * 2, H * 2)).save(sys.argv[sys.argv.index('--sheet') + 1])
