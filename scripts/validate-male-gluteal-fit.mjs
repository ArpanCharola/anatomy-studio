// Check the local fit against untouched muscle, vein and neighboring surfaces.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { Box3, Triangle, Vector3 } from 'three';
import { fitLeftGluteus, leftGluteusId } from '../app/male-gluteal-fit.ts';
import { newlyCrossingVertices, triangleSweep } from './lib/preserve-mesh-clearance.mjs';
import { readChunk } from './lib/read-chunk.mjs';

const built = process.argv.includes('--built');
const root = new URL(built ? '../dist/models/' : '../public/models/', import.meta.url);
const read = file => JSON.parse(readFileSync(new URL(file, root)));
const atlas = read('atlas.json');
const buffers = new Map();
function streams(p, data = atlas) {
  const url = data.chunks[p.chunk].url;
  if (!buffers.has(url)) buffers.set(url, readChunk(root, url));
  const b = buffers.get(url);
  return {
    id: p.id,
    positions: new Float32Array(b.buffer, b.byteOffset + p.positions, p.vertexCount * 3),
    normals: new Int16Array(b.buffer, b.byteOffset + p.normals, p.vertexCount * 3),
    indices: new Uint32Array(b.buffer, b.byteOffset + p.indices, p.indexCount),
  };
}
const part = atlas.parts.find(p => p.id === leftGluteusId);
const before = streams(part), { positions, normals, indices } = before;
const saved = [positions.slice(), normals.slice(), indices.slice()];
const fitted = fitLeftGluteus(positions, normals, indices);
const after = { ...before, ...fitted };
assert.deepEqual([positions, normals, indices], saved, 'the original bytes must not change');
assert.deepEqual(fitLeftGluteus(positions, normals, indices), fitted);
const unknown = positions.slice();
unknown[944 * 3] += 0.001;
assert.equal(fitLeftGluteus(unknown, normals, indices).positions, unknown);
assert.equal(fitLeftGluteus(fitted.positions, fitted.normals, indices).positions, fitted.positions);
if (built) {
  const study = read('study-male.json');
  const pack = study.parts.find(p => p.id === leftGluteusId);
  if (pack) {
    const m = streams(pack, study);
    assert.deepEqual(fitLeftGluteus(m.positions, m.normals, m.indices), fitted);
  }
}
const point = (m, i) => new Vector3().fromArray(m.positions, i * 3).multiplyScalar(1000);
const vertices = m => Array.from({ length: part.vertexCount }, (_, i) => point(m, i));
const src = vertices(before), dst = vertices(after), region = new Box3();
assert.deepEqual(new Box3().setFromPoints(dst), new Box3().setFromPoints(src));
let moved = 0, max = 0;
const seen = new Map();
for (let i = 0; i < src.length; i++) {
  const key = src[i].toArray().join(',');
  if (seen.has(key)) assert.ok(seen.get(key).equals(dst[i]), 'opened seam');
  seen.set(key, dst[i]);
  if (src[i].equals(dst[i])) continue;
  moved++;
  assert.equal(dst[i].x, src[i].x);
  assert.equal(dst[i].y, src[i].y);
  assert.ok(dst[i].z < src[i].z);
  max = Math.max(max, dst[i].distanceTo(src[i]));
}
assert.equal(moved, 24);
assert.ok(max < 3);
assert.equal(newlyCrossingVertices(positions, after.positions, indices).size, 0);
let v0 = 0, v1 = 0;
const changed = new Set();
for (let i = 0; i < indices.length; i += 3) {
  const ids = indices.slice(i, i + 3);
  const face = points => new Triangle(...Array.from(ids, k => points[k]));
  const a = face(src), b = face(dst);
  const u = a.getNormal(new Vector3()), v = b.getNormal(new Vector3());
  v0 += a.a.dot(u) * a.getArea() / 3;
  v1 += b.a.dot(v) * b.getArea() / 3;
  if (a.equals(b)) continue;
  changed.add(i);
  assert.ok(u.dot(v) > 0.98, 'excessive face rotation');
  assert.ok(b.getArea() / a.getArea() > 0.95 && b.getArea() / a.getArea() < 1.15, 'area change');
  for (const k of ids) region.expandByPoint(src[k]).expandByPoint(dst[k]);
}
assert.ok(Math.abs(v1 / v0 - 1) < 0.02);

// A posterior view looks along +Z. Compare the nearest muscle triangle with
// the unchanged venous surface. Deep intramuscular contacts are expected.
const vein = streams(atlas.parts.find(p => p.id === 'FJ3513'));
function projectedGap(points) {
  let maximum = -Infinity;
  const origins = [];
  for (let i = 0; i < vein.positions.length / 3; i++) origins.push(point(vein, i));
  for (const p of origins) {
    let nearest = Infinity;
    for (let i = 0; i < indices.length; i += 3) {
      const a = points[indices[i]], b = points[indices[i + 1]], c = points[indices[i + 2]];
      if (p.x < Math.min(a.x, b.x, c.x) || p.x > Math.max(a.x, b.x, c.x) ||
          p.y < Math.min(a.y, b.y, c.y) || p.y > Math.max(a.y, b.y, c.y)) continue;
      const ux = b.x - a.x, uy = b.y - a.y, vx = c.x - a.x, vy = c.y - a.y;
      const det = ux * vy - uy * vx;
      if (Math.abs(det) < 1e-8) continue;
      const u = ((p.x - a.x) * vy - (p.y - a.y) * vx) / det;
      const v = (ux * (p.y - a.y) - uy * (p.x - a.x)) / det;
      if (u < 0 || v < 0 || u + v > 1) continue;
      nearest = Math.min(nearest, a.z + u * (b.z - a.z) + v * (c.z - a.z));
    }
    if (Number.isFinite(nearest)) maximum = Math.max(maximum, nearest - p.z);
  }
  return maximum;
}
const from = projectedGap(src), to = projectedGap(dst);
assert.ok(from > 2.2 && from < 2.4 && to < -0.4 && to > -0.6, 'posterior muscle registration');
const neighbors = atlas.parts.filter(p => p.id !== part.id &&
  region.intersectsBox(new Box3(...p.bounds.map(b => new Vector3(...b).multiplyScalar(1000)))));
function contacts(surface) {
  const hits = new Map();
  const visit = triangleSweep({
    width: 10,
    inRegion: box => box.intersectsBox(region),
    testPair: (a, b) => a.id !== b.id && changed.has(b.offset),
    onCross: (a, b) => hits.set(a.id + '/' + a.offset + '/' + b.offset, a.id),
  });
  visit(surface, true);
  for (const item of neighbors) visit(streams(item), false);
  return hits;
}
const original = contacts(before), current = contacts(after);
for (const key of current.keys()) assert.ok(original.has(key), 'new contact ' + key);
const lost = [...original].filter(([key]) => !current.has(key));
assert.ok(lost.length > 0);
assert.ok(lost.every(([, id]) => id === 'FJ3513'), 'other anatomical contacts changed');
console.log(built ? 'Build' : 'Source', 'left gluteus maximus:', moved, 'vertices, max', max.toFixed(3),
  'mm adjustment,', lost.length, 'surface crossings removed, zero added.');
