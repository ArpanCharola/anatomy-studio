import { initial } from '../../app/studio.ts';
import { readChunk } from './read-chunk.mjs';

/** How much of the body's visible surface each model file draws, in thousandths.
 * Looks at the opening view from the front, back and both sides. The skin is
 * see-through there. It counts, but does not hide what is under it. */
export function surfaceCover(atlas, dir, sex) {
  const shown = initial(sex).visible, skin = shown.filter((system) => system === 'integumentary');
  const under = visiblePixels(atlas, dir, new Set(shown.filter((system) => system !== 'integumentary')));
  const over = visiblePixels(atlas, dir, new Set(skin));
  const total = under.reduce((sum, n) => sum + n, 0);
  return under.map((n, i) => Math.round((1000 * (n + over[i])) / total));
}

function visiblePixels(atlas, dir, shown) {
  const width = 260, height = 760, scale = 400;
  const counts = atlas.chunks.map(() => 0);
  const groups = atlas.chunks.map((chunk, index) => {
    const parts = atlas.parts.filter((p) => p.chunk === index && shown.has(p.system));
    if (!parts.length) return [];
    const { buffer, byteOffset } = Uint8Array.from(readChunk(dir, chunk.url));
    return parts.map((p) => ({
      index,
      points: new Float32Array(buffer, byteOffset + p.positions, p.vertexCount * 3),
      faces: new Uint32Array(buffer, byteOffset + p.indices, p.indexCount),
    }));
  });
  for (const [side, sign] of [[false, 1], [false, -1], [true, 1], [true, -1]]) {
    const depth = new Float32Array(width * height).fill(-Infinity);
    const owner = new Int16Array(width * height).fill(-1);
    for (const { index, points, faces } of groups.flat()) {
      const at = (n) => {
        const x = points[n * 3], y = points[n * 3 + 1], z = points[n * 3 + 2];
        return [sign * (side ? z : x) * scale + width / 2, height - 20 - y * scale, sign * (side ? -x : z)];
      };
      for (let k = 0; k < faces.length; k += 3) {
        const a = at(faces[k]), b = at(faces[k + 1]), c = at(faces[k + 2]);
        const x0 = Math.max(0, Math.ceil(Math.min(a[0], b[0], c[0]))), x1 = Math.min(width - 1, Math.floor(Math.max(a[0], b[0], c[0])));
        const y0 = Math.max(0, Math.ceil(Math.min(a[1], b[1], c[1]))), y1 = Math.min(height - 1, Math.floor(Math.max(a[1], b[1], c[1])));
        if (x0 > x1 || y0 > y1) continue;
        const area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
        if (Math.abs(area) < 1e-9) continue;
        for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) {
          const u = ((x - a[0]) * (c[1] - a[1]) - (y - a[1]) * (c[0] - a[0])) / area;
          const v = ((b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])) / area;
          if (u < 0 || v < 0 || u + v > 1) continue;
          const z = a[2] + u * (b[2] - a[2]) + v * (c[2] - a[2]), pixel = y * width + x;
          if (z > depth[pixel]) {
            depth[pixel] = z;
            owner[pixel] = index;
          }
        }
      }
    }
    for (const index of owner) if (index >= 0) counts[index]++;
  }
  return counts;
}
