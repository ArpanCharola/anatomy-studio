import { Quaternion, Vector3 } from 'three';

export function fittedNormals(positions: Float32Array, fitted: Float32Array, normals: Int16Array, indices: Uint32Array) {
  // Rotate the existing shading normals with their incident faces. Preserve
  // split normals and leave vertices outside the affected triangles alone.
  const adjusted = normals.slice();
  const before = new Float64Array(positions.length), after = new Float64Array(positions.length);
  const a = new Vector3(), b = new Vector3(), c = new Vector3();
  const accumulate = (xyz: Float32Array, sums: Float64Array, i: number, j: number, k: number) => {
    a.fromArray(xyz, i);
    b.fromArray(xyz, j).sub(a);
    c.fromArray(xyz, k).sub(a);
    b.cross(c);
    for (const offset of [i, j, k]) {
      sums[offset] += b.x;
      sums[offset + 1] += b.y;
      sums[offset + 2] += b.z;
    }
  };
  for (let t = 0; t < indices.length; t += 3) {
    const i = indices[t] * 3, j = indices[t + 1] * 3, k = indices[t + 2] * 3;
    accumulate(positions, before, i, j, k);
    accumulate(fitted, after, i, j, k);
  }
  const rotation = new Quaternion();
  for (let i = 0; i < before.length; i += 3) {
    a.fromArray(before, i);
    b.fromArray(after, i);
    if (a.equals(b) || !a.lengthSq() || !b.lengthSq()) continue;
    rotation.setFromUnitVectors(a.normalize(), b.normalize());
    c.fromArray(normals, i).applyQuaternion(rotation).normalize().multiplyScalar(32767).round().toArray(adjusted, i);
  }
  return adjusted;
}
