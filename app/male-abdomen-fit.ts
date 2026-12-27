import type { Part } from './anatomy';

export const lineaAlbaId = 'ZA:abd-linea-alba';

// Z-Anatomy, CC BY-SA 4.0. Register the anterior midline to BodyParts3D
// FJ1448 and the paired FJ1452/FJ1452M margins. Keep both ends in place.
// Rows give height, source anterior depth, advance and lateral offset in mm, then width ratio.
const sections = [
  [890, 47, 0, 0, 1],
  [920, 58.2, 8.5, -0.75, 1.12],
  [945, 65.5, 9.9, -1.25, 1.17],
  [980, 73.7, 8.5, -0.90, 1.05],
  [1010, 80.5, 6.8, -0.75, 1.03],
  [1040, 84.5, 6, -0.83, 1.025],
  [1060, 89.7, 5.1, -0.90, 1.025],
  [1090, 93.9, 6.5, -0.90, 1.05],
  [1110, 93.9, 6, -0.90, 1.05],
  [1130, 100.2, 4, -0.75, 1.02],
  [1150, 102.2, 0, 0, 1],
];

function registered(x: number, y: number, z: number) {
  if (y <= 890 || y >= 1150) return [x, z];
  const i = sections.findIndex(row => row[0] >= y);
  const a = sections[i - 1], b = sections[i];
  const t = (y - a[0]) / (b[0] - a[0]);
  const sample = (column: number) => a[column] + t * (b[column] - a[column]);
  // Taper toward the donor midline at depth. The coefficient preserves
  // the original enclosed volume while limiting internal oblique overlap.
  const depth = Math.max(0, Math.min(1, (sample(1) - z - 2.5) / 6.5));
  const blend = depth * Math.min(1, (y - 890) / 30, (1150 - y) / 30);
  const shift = sample(3);
  const lateral = x * sample(4) + shift;
  return [lateral - (0.1282 * lateral + shift) * blend, z + sample(2)];
}

// Widen the picker box only where the fitted surface extends beyond the source.
// The vertical and depth extrema are outside the fitted interval.
export function lineaAlbaBounds(p: Part): Part {
  if (p.id !== lineaAlbaId || p.vertexCount !== 171) return p;
  const [lo, hi] = p.bounds;
  return { ...p, bounds: [[Math.min(-0.00889, lo[0]), lo[1], lo[2]], hi] };
}

// Check three source landmarks before fitting. The 0.01 mm tolerance covers
// build rounding and rejects already registered positions.
const landmarks = [
  [0, -5.9765, 1112.1414, 95.116],
  [36, -7.7261, 1049.7473, 83.3878],
  [56, -3.5867, 944.7607, 65.4415],
];

// Keep the decoded buffer pristine for repeat loads, picking and comparison.
export function fitMaleMidline(id: string, positions: Float32Array, normals: Int16Array) {
  if (id !== lineaAlbaId || positions.length !== 171 * 3 || normals.length !== positions.length ||
      landmarks.some(([i, x, y, z]) => Math.abs(positions[i * 3] * 1000 - x) > 0.01 ||
        Math.abs(positions[i * 3 + 1] * 1000 - y) > 0.01 || Math.abs(positions[i * 3 + 2] * 1000 - z) > 0.01)) {
    return { positions, normals };
  }
  const xyz = positions.slice(), normal = normals.slice();
  for (let i = 0; i < xyz.length; i += 3) {
    const x = xyz[i] * 1000, y = xyz[i + 1] * 1000, z = xyz[i + 2] * 1000;
    if (y <= 890 || y >= 1150) continue;
    const [u, w] = registered(x, y, z);
    xyz[i] = u / 1000;
    xyz[i + 2] = w / 1000;
    // Inverse transpose of the local derivative. Y is fixed and Z only
    // translates as a function of height.
    const h = 0.001;
    const [ux] = registered(x + h, y, z);
    const [uy, wy] = registered(x, y + h, z);
    const [uz] = registered(x, y, z + h);
    const nx = normals[i] * h / (ux - u);
    const nz = normals[i + 2] - nx * (uz - u) / h;
    const ny = normals[i + 1] - (nx * (uy - u) + nz * (wy - w)) / h;
    const scale = 32767 / Math.hypot(nx, ny, nz);
    normal[i] = Math.round(nx * scale);
    normal[i + 1] = Math.round(ny * scale);
    normal[i + 2] = Math.round(nz * scale);
  }
  return { positions: xyz, normals: normal };
}
