// Write the mesh packs that app/model-unpack.ts reads. Every triangle, vertex,
// normal and vertex number is kept. Only the order of the triangles within a
// part changes, so that neighbors follow each other. That packs better, and
// graphics chips can reuse the points two neighbors share.
import assert from 'node:assert/strict';
import { MeshoptEncoder } from 'meshoptimizer';
import {
  EDGES, FAR, GRID, HEADER_WORDS, MESH_TAG, NEW_TRIANGLE, PART_WORDS, predictNormals,
} from '../../app/model-unpack.ts';

await MeshoptEncoder.ready;
const unsigned = (value) => ((value << 1) ^ (value >> 31)) >>> 0;

// Rotate each triangle to start at its lowest vertex, to compare them in any order.
function triangleKeys(indices) {
  const keys = [];
  for (let t = 0; t < indices.length; t += 3) {
    const [a, b, c] = indices.subarray(t, t + 3);
    keys.push(a <= b && a <= c ? [a, b, c].join() : b <= c ? [b, c, a].join() : [c, a, b].join());
  }
  return keys.sort();
}

/** Neighboring triangles together. Vertices keep their numbers. */
export function orderTriangles(raw, parts, keep = () => false) {
  const result = Uint8Array.from(raw);
  for (const part of parts) {
    if (keep(part)) continue;
    const indices = new Uint32Array(result.buffer, part.indices, part.indexCount);
    const before = triangleKeys(indices);
    const [renamed] = MeshoptEncoder.reorderMesh(indices, true, true);
    const original = new Uint32Array(part.vertexCount);
    renamed.forEach((now, was) => { if (now < part.vertexCount) original[now] = was; });
    for (let i = 0; i < indices.length; i++) indices[i] = original[indices[i]];
    assert.deepEqual(triangleKeys(indices), before, part.id + ' lost a triangle');
  }
  return result;
}

function planes(values, bytes) {
  const result = Buffer.alloc(values.length * bytes);
  values.forEach((value, i) => {
    for (let b = 0; b < bytes; b++) result[b * values.length + i] = value >>> (8 * b);
  });
  return result;
}

export function packMesh(raw, parts) {
  const table = [], exact = [], ops = [], refs = [], far = [];
  const xyz = [[], [], []], turn = [[], [], []];
  for (const part of parts) {
    const { vertexCount, indexCount } = part;
    table.push(part.positions, part.normals, part.indices, vertexCount, indexCount);
    const positions = new Float32Array(raw.buffer, part.positions, vertexCount * 3);
    const normals = new Int16Array(raw.buffer, part.normals, vertexCount * 3);
    const indices = new Uint32Array(raw.buffer, part.indices, indexCount);
    const bits = new Uint32Array(raw.buffer, part.positions, vertexCount * 3);
    assert(normals.every((n) => n % 64 === 0), part.id + ' was not rounded');
    const grid = Int32Array.from(positions, (x) => Math.round(x * GRID));
    grid.forEach((n, i) => {
      if (!Object.is(positions[i], n / GRID)) exact.push(part.positions / 4 + i, bits[i]);
    });

    const seen = new Uint8Array(vertexCount), order = new Uint32Array(vertexCount);
    const recent = [];
    let count = 0, next = 0, last = 0;
    function vertex(v, a, b, c) {
      while (seen[next]) next++;
      const back = count - order[v];
      if (v === next) refs.push(0);
      else if (seen[v] && back < FAR) refs.push(back);
      else {
        refs.push(FAR);
        far.push(unsigned(v - last));
      }
      last = v;
      if (seen[v]) return;
      seen[v] = 1;
      order[v] = count++;
      for (let k = 0; k < 3; k++) {
        const guess = a < 0 ? 0 : b < 0 ? grid[a * 3 + k] : grid[a * 3 + k] + grid[b * 3 + k] - grid[c * 3 + k];
        xyz[k].push(unsigned(grid[v * 3 + k] - guess));
      }
    }
    for (let t = 0; t < indexCount; t += 3) {
      const face = indices.subarray(t, t + 3);
      let match;
      for (let back = 0; back < Math.min(EDGES, recent.length) && !match; back++) {
        const edge = recent[recent.length - 1 - back];
        for (let first = 0; first < 3; first++) {
          if (face[first] !== edge[1] || face[(first + 1) % 3] !== edge[0]) continue;
          match = { edge, first, code: back * 3 + first };
          break;
        }
      }
      const first = match?.first ?? 0;
      const a = face[first], b = face[(first + 1) % 3], c = face[(first + 2) % 3];
      ops.push(match?.code ?? NEW_TRIANGLE);
      if (match) vertex(c, a, b, match.edge[2]);
      else {
        vertex(a, t ? last : -1, -1, -1);
        vertex(b, a, -1, -1);
        vertex(c, b, -1, -1);
        recent.push([a, b, c]);
      }
      recent.push([b, c, a], [c, a, b]);
    }
    seen.forEach((done, v) => { if (!done) vertex(v, last, -1, -1); });
    const guess = predictNormals(grid, indices);
    normals.forEach((n, i) => turn[i % 3].push(unsigned(n / 64 - guess[i])));
  }
  const head = new Uint32Array([
    MESH_TAG, parts.length, ops.length, refs.length, far.length, xyz[0].length, exact.length / 2, ...table,
  ]);
  assert.equal(head.length, HEADER_WORDS + parts.length * PART_WORDS);
  return Buffer.concat([
    Buffer.from(head.buffer), Buffer.from(Uint32Array.from(exact).buffer), Buffer.from(ops), Buffer.from(refs), planes(far, 4),
    ...xyz.map((values) => planes(values, 4)), ...turn.map((values) => planes(values, 2)),
  ]);
}
