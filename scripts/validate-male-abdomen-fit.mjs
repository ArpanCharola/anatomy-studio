// Test the actual picker/render streams, in mm, against both donor surfaces.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { Box3, Triangle, Vector3 } from 'three';
import { provenanceOf } from '../app/anatomy.ts';
import { prepareAtlas } from '../app/discovery.ts';
import { fitMaleMidline, lineaAlbaBounds, lineaAlbaId as id } from '../app/male-abdomen-fit.ts';
import { newlyCrossingVertices, triangleSweep } from './lib/preserve-mesh-clearance.mjs';
import { readChunk } from './lib/read-chunk.mjs';
import { validateGeometry } from './thorax-contact-tools.mjs';

const built = process.argv.includes('--built');
const root = new URL(built ? '../dist/models/' : '../public/models/', import.meta.url);
const read = file => JSON.parse(readFileSync(new URL(file, root)));
const atlas = read('atlas.json');
const parts = new Map(atlas.parts.map(p => [p.id, p]));
const chunks = new Map();
function streams(p, data = atlas) {
  const url = data.chunks[p.chunk].url;
  if (!chunks.has(url)) chunks.set(url, readChunk(root, url));
  const b = chunks.get(url);
  return {
    positions: new Float32Array(b.buffer, b.byteOffset + p.positions, p.vertexCount * 3),
    normals: new Int16Array(b.buffer, b.byteOffset + p.normals, p.vertexCount * 3),
    indices: new Uint32Array(b.buffer, b.byteOffset + p.indices, p.indexCount),
  };
}
const part = parts.get(id);
const before = streams(part);
const saved = structuredClone(before);
const fitted = fitMaleMidline(id, before.positions, before.normals);
const after = { ...fitted, indices: before.indices };
assert.deepEqual(before, saved);
const repeated = fitMaleMidline(id, fitted.positions, fitted.normals);
assert.equal(repeated.positions, fitted.positions);
assert.equal(repeated.normals, fitted.normals);
const other = before.positions.slice();
other[2] += 0.001;
assert.equal(fitMaleMidline(id, other, before.normals).positions, other);
assert.deepEqual(fitMaleMidline(id, before.positions, before.normals), fitted);
assert.notEqual(before.positions.buffer, after.positions.buffer);
assert.notEqual(before.normals.buffer, after.normals.buffer);
assert.equal(fitMaleMidline('FJ1448', before.positions, before.normals).positions, before.positions);
assert.equal(provenanceOf('male', id), 'registered');
const prepared = prepareAtlas(atlas).parts.find(p => p.id === id);
assert.deepEqual(prepared, lineaAlbaBounds(part));
assert.equal(prepared.conceptId, id);
assert.equal(before.indices.length, 338 * 3);
validateGeometry({ pos: after.positions, idx: after.indices }, id);
assert.equal(newlyCrossingVertices(before.positions, after.positions, after.indices).size, 0);

const hd = read('hd/index.json')[id];
const buf = readChunk(new URL('hd/', root), hd.file);
const isolated = fitMaleMidline(id,
  new Float32Array(buf.buffer, buf.byteOffset + hd.positions, hd.verts * 3),
  new Int16Array(buf.buffer, buf.byteOffset + hd.normals, hd.verts * 3));
assert.deepEqual(Array.from(new Uint16Array(buf.buffer, buf.byteOffset + hd.indices, hd.tris * 3)), Array.from(before.indices));
if (built) {
  const study = read('study-male.json');
  const lesson = streams(study.parts.find(p => p.id === id), study);
  assert.deepEqual(fitMaleMidline(id, lesson.positions, lesson.normals), fitted);
} else assert.deepEqual(isolated, fitted);

const point = (m, i) => new Vector3().fromArray(m.positions, 3 * i).multiplyScalar(1000);
const bounds = new Box3(...prepared.bounds.map(v => new Vector3(...v).multiplyScalar(1000)));
let moved = 0;
for (let i = 0; i < part.vertexCount; i++) {
  const a = point(before, i), b = point(after, i);
  assert.ok(bounds.containsPoint(b));
  assert.ok(b.distanceTo(point(isolated, i)) < 0.03, 'HD registration drift');
  assert.equal(a.y, b.y);
  if (a.equals(b)) continue;
  moved++;
  assert.ok(a.y > 890 && a.y < 1150 && Math.abs(a.x - b.x) < 2 && b.z >= a.z && b.z - a.z < 10);
  assert.ok(Math.abs(new Vector3().fromArray(after.normals, i * 3).length() - 32767) < 1);
}
assert.equal(moved, 71);
function shape(mesh) {
  const normals = [];
  let volume = 0;
  for (let i = 0; i < mesh.indices.length; i += 3) {
    const [a, b, c] = [0, 1, 2].map(k => point(mesh, mesh.indices[i + k]));
    normals.push(new Triangle(a, b, c).getNormal(new Vector3()));
    volume += a.dot(b.cross(c)) / 6;
  }
  return { normals, volume };
}
const oldShape = shape(before), newShape = shape(after);
assert.ok(Math.abs(newShape.volume / oldShape.volume - 1) < 0.0002);
assert.ok(newShape.normals.every((n, i) => n.dot(oldShape.normals[i]) > 0));

// Count all noncoplanar crossings, including neighboring muscles. FJ1448 is
// the registration reference, an alias absent from the assembled atlas.
const box = bounds.clone().expandByScalar(2);
function crossings(mesh) {
  const counts = new Map();
  const visit = triangleSweep({
    width: 10,
    inRegion: b => b.intersectsBox(box),
    testPair: (a, b) => a.id !== b.id,
    onCross: a => counts.set(a.id, (counts.get(a.id) ?? 0) + 1),
  });
  visit({ id, ...mesh }, true);
  for (const p of atlas.parts) {
    if (p.id === id || p.id === 'FJ1448') continue;
    if (!box.intersectsBox(new Box3(...p.bounds.map(v => new Vector3(...v).multiplyScalar(1000))))) continue;
    visit({ id: p.id, ...streams(p) }, false);
  }
  return counts;
}
const oldContacts = crossings(before), newContacts = crossings(after);
const right = 'ZA:abd-internal-oblique-r', left = 'ZA:abd-internal-oblique-l';
const added = [...newContacts.keys()].filter(key => !oldContacts.has(key));
assert.ok(added.every(key => key === right), 'Unexpected new contact: ' + added.join(', '));
assert.ok(!newContacts.has('FJ2810'), 'Midline intersects skin');
for (const key of ['FJ1452', 'FJ1452M']) assert.equal(newContacts.get(key), oldContacts.get(key));
for (const key of ['FJ2572', 'FJ2612', 'FJ2613', 'FJ2601', 'FJ2602', 'FJ2578', 'FJ2579'])
  assert.ok((newContacts.get(key) ?? 0) < oldContacts.get(key), key + ' bowel crossings');

// Sample anterior rays at half-millimeter spacing across the fitted region.
// Include adjacent wall muscles in each ray to distinguish midline gaps from surface crossings.
const cols = 40, rows = 520, step = 0.5;
function depths(mesh) {
  const grid = Array.from({ length: cols * rows }, () => []);
  for (let i = 0; i < mesh.indices.length; i += 3) {
    const [a, b, c] = [0, 1, 2].map(k => point(mesh, mesh.indices[i + k]));
    const { min, max } = new Box3().setFromPoints([a, b, c]);
    const u = b.sub(a), v = c.sub(a), det = u.x * v.y - u.y * v.x;
    if (!det) continue;
    for (let y = Math.max(0, Math.floor((min.y - 890) / step)); y < rows && 890 + y * step <= max.y; y++) {
      const dy = 890 + (y + 0.5) * step - a.y;
      for (let x = Math.max(0, Math.floor((min.x + 10) / step)); x < cols && x * step - 10 <= max.x; x++) {
        const dx = (x + 0.5) * step - 10 - a.x;
        const s = (dx * v.y - dy * v.x) / det, t = (dy * u.x - dx * u.y) / det;
        if (s >= 0 && t >= 0 && s + t <= 1) grid[y * cols + x].push(a.z + s * u.z + t * v.z);
      }
    }
  }
  return grid.map(hits => hits.sort((a, b) => b - a));
}
const field = key => depths(streams(parts.get(key)));
const old = depths(before), current = depths(after), native = field('FJ1448');
const l = field(left), r = field(right);
const margins = ['FJ1452', 'FJ1452M', 'ZA:abd-rectus-abdominis-l',
  'ZA:abd-rectus-abdominis-r', 'ZA:abd-transversus-abdominis-l',
  'ZA:abd-transversus-abdominis-r', 'ZA:abd-pyramidalis-l', 'ZA:abd-pyramidalis-r'].map(field);
margins.push(l, r);
const bowel = new Float64Array(cols * rows).fill(-Infinity);
for (const p of prepareAtlas(atlas).parts) {
  if (p.system !== 'digestive' || p.bounds[1][1] < 0.89 || p.bounds[0][1] > 1.15 ||
      p.bounds[1][0] < -0.01 || p.bounds[0][0] > 0.01) continue;
  field(p.id).forEach((hits, i) => { if (hits.length) bowel[i] = Math.max(bowel[i], hits[0]); });
}
const exposed = grid => grid.filter((hits, i) =>
  bowel[i] > Math.max(hits[0] ?? -Infinity, ...margins.map(m => m[i][0] ?? -Infinity))).length;
const errors = grid => grid.reduce((sum, hits, i) =>
  sum + (i % cols === 20 && native[i].length ? Math.abs(hits[0] - native[i][0]) : 0), 0) / rows;
function overlap(grid, muscle) {
  return grid.reduce((sum, hits, i) => {
    if (hits.length !== 2) return sum;
    for (let j = 0; j + 1 < muscle[i].length; j += 2) {
      const high = Math.min(hits[0], muscle[i][j]), low = Math.max(hits[1], muscle[i][j + 1]);
      sum += Math.max(0, high - low) * step ** 2;
    }
    return sum;
  }, 0);
}
const paired = grid => overlap(grid, l) + overlap(grid, r);
console.log('Male linea alba', built ? 'built' : 'source', {
  moved, bounds: prepared.bounds, provenance: provenanceOf('male', id),
  volumeMm3: [oldShape.volume, newShape.volume],
  addedContacts: added, rightInternalObliqueMm3: overlap(current, r),
  pairedInternalObliqueMm3: [paired(old), paired(current)],
  nativeSurfaceErrorMm: [errors(old), errors(current)], exposedRays: [exposed(old), exposed(current)],
});
assert.ok(overlap(current, r) < 15 && paired(current) < paired(old));
assert.ok(errors(current) < 3 && errors(current) < errors(old) / 2);
assert.ok(exposed(old) > 1000);
assert.equal(exposed(current), 0);
