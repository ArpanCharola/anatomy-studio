import { fittedNormals } from './fitted-normals.ts';
import shifts from './male-gluteal-fit.json' with { type: 'json' };

// BodyParts3D FJ1418M is a mirror of the right muscle. The left venous tree
// is native. Fit the free posterior surface only, preserving the deep contacts.
// Each row gives the vertex, expected source x/y/z and posterior shift in mm.
export const leftGluteusId = 'FJ1418M';

export function fitLeftGluteus(positions: Float32Array, normals: Int16Array, indices: Uint32Array) {
  // Only apply to the measured revision, including its compressed build.
  if (positions.length !== 1336 * 3 || normals.length !== positions.length || indices.length !== 3720 ||
      shifts.some(([i, x, y, z]) => Math.abs(1000 * positions[3 * i] - x) > 0.01 ||
        Math.abs(1000 * positions[3 * i + 1] - y) > 0.01 || Math.abs(1000 * positions[3 * i + 2] - z) > 0.01)) {
    return { positions, normals };
  }
  const fitted = positions.slice();
  for (const [i, , , , distance] of shifts) fitted[i * 3 + 2] -= distance / 1000;
  return { positions: fitted, normals: fittedNormals(positions, fitted, normals, indices) };
}
