/** A mesh pack holds the same numbers as the plain file, stored as differences
 * from what the triangles already decoded predict. scripts/lib/pack-mesh.mjs
 * writes it and checks that every file comes back byte for byte.
 *
 * Words: tag, part count, triangle count, reference count, far count, vertex
 * count, exact count, then five words per part. The byte streams follow. */
export const MESH_TAG = 0x334d5341;
export const HEADER_WORDS = 7;
export const PART_WORDS = 5;
/** Steps per meter in scripts/round-geometry.mjs. */
export const GRID = 65536;
/** Edges kept for the next triangles to share. */
export const EDGES = 16;
export const NEW_TRIANGLE = 255;
export const FAR = 255;

const signed = (code: number) => (code >>> 1) ^ -(code & 1);

/** Unit normal of the surface around each vertex, in 1/511 steps. The packer
 * runs this too. Only exactly specified operations are used, so every browser
 * reaches the same integers. */
export function predictNormals(grid: Int32Array, indices: Uint32Array): Int32Array {
  const sum = new Float64Array(grid.length);
  for (let t = 0; t < indices.length; t += 3) {
    const a = indices[t] * 3, b = indices[t + 1] * 3, c = indices[t + 2] * 3;
    const ux = grid[b] - grid[a], uy = grid[b + 1] - grid[a + 1], uz = grid[b + 2] - grid[a + 2];
    const vx = grid[c] - grid[a], vy = grid[c + 1] - grid[a + 1], vz = grid[c + 2] - grid[a + 2];
    const x = uy * vz - uz * vy, y = uz * vx - ux * vz, z = ux * vy - uy * vx;
    sum[a] += x; sum[a + 1] += y; sum[a + 2] += z;
    sum[b] += x; sum[b + 1] += y; sum[b + 2] += z;
    sum[c] += x; sum[c + 1] += y; sum[c + 2] += z;
  }
  const result = new Int32Array(grid.length);
  for (let i = 0; i < sum.length; i += 3) {
    const x = sum[i], y = sum[i + 1], z = sum[i + 2];
    const scale = 511 / (Math.sqrt(x * x + y * y + z * z) || 1);
    result[i] = Math.round(x * scale);
    result[i + 1] = Math.round(y * scale);
    result[i + 2] = Math.round(z * scale);
  }
  return result;
}

export function unpackGeometry(payload: ArrayBuffer, bytes: number): ArrayBuffer {
  if (payload.byteLength < HEADER_WORDS * 4) throw new Error('Invalid anatomy pack');
  const [tag, partCount, triangles, references, farCount, vertices, exactCount] = new Uint32Array(payload, 0, HEADER_WORDS);
  let at = (HEADER_WORDS + partCount * PART_WORDS) * 4;
  const size = at + exactCount * 8 + triangles + references + farCount * 4 + vertices * 18;
  if (tag !== MESH_TAG || size !== payload.byteLength) throw new Error('Invalid anatomy pack');
  const table = new Uint32Array(payload, HEADER_WORDS * 4, partCount * PART_WORDS);
  const exact = new Uint32Array(payload, at, exactCount * 2);
  at += exactCount * 8;
  const take = (length: number) => new Uint8Array(payload, (at += length) - length, length);
  const ops = take(triangles), refs = take(references), far = take(farCount * 4);
  const xyz = [take(vertices * 4), take(vertices * 4), take(vertices * 4)];
  const turn = [take(vertices * 2), take(vertices * 2), take(vertices * 2)];

  const result = new ArrayBuffer(bytes);
  const edgeA = new Int32Array(EDGES), edgeB = new Int32Array(EDGES), edgeC = new Int32Array(EDGES);
  let op = 0, ref = 0, farAt = 0, point = 0, normalAt = 0;
  for (let p = 0; p < table.length; p += PART_WORDS) {
    const vertexCount = table[p + 3], indexCount = table[p + 4];
    const grid = new Int32Array(vertexCount * 3);
    const indices = new Uint32Array(result, table[p + 2], indexCount);
    const seen = new Uint8Array(vertexCount);
    const order = new Uint32Array(vertexCount);
    let count = 0, next = 0, last = 0, edges = 0;

    // Read one vertex number. The first time it appears, its position follows,
    // predicted from the triangle across edge a-b, or from the vertex a.
    const vertex = (a: number, b: number, c: number) => {
      while (seen[next]) next++;
      const code = refs[ref++];
      let v;
      if (!code) v = next;
      else if (code !== FAR) v = order[count - code];
      else {
        const f = farAt++;
        v = last + signed(far[f] | (far[f + farCount] << 8) | (far[f + 2 * farCount] << 16) | (far[f + 3 * farCount] << 24));
      }
      if (!(v >= 0 && v < vertexCount)) throw new Error('Invalid anatomy pack');
      last = v;
      if (!seen[v]) {
        seen[v] = 1;
        order[count++] = v;
        for (let k = 0; k < 3; k++) {
          const s = xyz[k];
          const code = s[point] | (s[point + vertices] << 8) | (s[point + 2 * vertices] << 16) | (s[point + 3 * vertices] << 24);
          const guess = a < 0 ? 0 : b < 0 ? grid[a * 3 + k] : grid[a * 3 + k] + grid[b * 3 + k] - grid[c * 3 + k];
          grid[v * 3 + k] = guess + signed(code);
        }
        point++;
      }
      return v;
    };

    for (let t = 0; t < indexCount; t += 3) {
      const code = ops[op++];
      let a, b, c, first = 0;
      if (code === NEW_TRIANGLE) {
        a = vertex(t ? last : -1, -1, -1);
        b = vertex(a, -1, -1);
        c = vertex(b, -1, -1);
        const e = edges++ % EDGES;
        edgeA[e] = a; edgeB[e] = b; edgeC[e] = c;
      } else {
        // Shares an edge with a recent triangle, in the opposite direction.
        const e = (edges - 1 - ((code / 3) | 0)) % EDGES;
        first = code % 3;
        a = edgeB[e]; b = edgeA[e];
        c = vertex(a, b, edgeC[e]);
      }
      indices[t + first] = a;
      indices[t + (first + 1) % 3] = b;
      indices[t + (first + 2) % 3] = c;
      let e = edges++ % EDGES;
      edgeA[e] = b; edgeB[e] = c; edgeC[e] = a;
      e = edges++ % EDGES;
      edgeA[e] = c; edgeB[e] = a; edgeC[e] = b;
    }
    // A few parts keep points that no triangle uses.
    while (count < vertexCount) vertex(last, -1, -1);

    const positions = new Float32Array(result, table[p], vertexCount * 3);
    for (let i = 0; i < positions.length; i++) positions[i] = grid[i] / GRID;
    const normals = new Int16Array(result, table[p + 1], vertexCount * 3);
    const guess = predictNormals(grid, indices);
    for (let v = 0; v < vertexCount; v++, normalAt++) {
      for (let k = 0; k < 3; k++) {
        const s = turn[k];
        normals[v * 3 + k] = (guess[v * 3 + k] + signed(s[normalAt] | (s[normalAt + vertices] << 8))) * 64;
      }
    }
  }
  // Points that rounding would have damaged keep their full precision.
  const words = new Uint32Array(result, 0, bytes >>> 2);
  for (let i = 0; i < exact.length; i += 2) words[exact[i]] = exact[i + 1];
  return result;
}
