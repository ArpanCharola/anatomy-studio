import { fitMaleMidline, lineaAlbaId } from './male-abdomen-fit.ts';
import { fitLeftGluteus, leftGluteusId } from './male-gluteal-fit.ts';
import { fitPelvicVein } from './male-pelvic-fit.ts';

// Apply a fit once, before picking, neighbor lookup and render batching.
export function fitMaleSurface(id: string, positions: Float32Array, normals: Int16Array, indices: Uint32Array) {
  if (id === lineaAlbaId) return fitMaleMidline(id, positions, normals);
  if (id === leftGluteusId) return fitLeftGluteus(positions, normals, indices);
  return fitPelvicVein(id, positions, normals, indices);
}
