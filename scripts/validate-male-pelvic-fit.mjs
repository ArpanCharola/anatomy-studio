// Compare the fitted terminal veins with the current registered muscle,
// unchanged neighboring tissue and original venous junctions.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { Box3, Ray, Triangle, Vector3 } from 'three';
import { fitLeftGluteus, leftGluteusId } from '../app/male-gluteal-fit.ts';
import { fitPelvicVein, pelvicVeinBounds, sacralFitEnabled } from '../app/male-pelvic-fit.ts';
import { prepareAtlas } from '../app/discovery.ts';
import { fitMaleSurface } from '../app/male-surface-fit.ts';
import { newlyCrossingVertices, triangleSweep } from './lib/preserve-mesh-clearance.mjs';
import { readChunk } from './lib/read-chunk.mjs';
import { validateGeometry } from './thorax-contact-tools.mjs';

const built = process.argv.includes('--built');
const root = new URL(built ? '../dist/models/' : '../public/models/', import.meta.url);
const read = file => JSON.parse(readFileSync(new URL(file, root)));
const atlas = read('atlas.json'), parts = new Map(atlas.parts.map(p => [p.id, p]));
const buffers = new Map();
function streams(p, manifest = atlas) {
  const url = manifest.chunks[p.chunk].url;
  if (!buffers.has(url)) buffers.set(url, readChunk(root, url));
  const b = buffers.get(url);
  const positions = new Float32Array(b.buffer, b.byteOffset + p.positions, p.vertexCount * 3);
  const normals = new Int16Array(b.buffer, b.byteOffset + p.normals, p.vertexCount * 3);
  const indices = new Uint32Array(b.buffer, b.byteOffset + p.indices, p.indexCount);
  if (p.id === leftGluteusId)
    return { id: p.id, indices, ...fitLeftGluteus(positions, normals, indices) };
  return { id: p.id, indices, positions, normals };
}
const fit = m => ({ ...m, ...fitPelvicVein(m.id, m.positions, m.normals, m.indices) });
const box = p => new Box3(...p.bounds.map(v => new Vector3(...v).multiplyScalar(1000)));
const vertices = m => Array.from({ length: m.positions.length / 3 },
  (_, i) => new Vector3().fromArray(m.positions, i * 3).multiplyScalar(1000));
const targets = ['FJ3470', 'FJ3471', 'FJ3526'];
const assembled = prepareAtlas(atlas);
const raw = new Map(targets.map(id => [id, streams(parts.get(id))]));
const fitted = new Map([...raw].map(([id, m]) => [id, fit(m)]));

function crossings(mesh, state) {
  const region = box(pelvicVeinBounds(parts.get(mesh.id))).expandByScalar(1);
  const pairs = new Map();
  const visit = triangleSweep({
    width: 6,
    inRegion: b => b.intersectsBox(region),
    testPair: (a, b) => a.id !== b.id,
    onCross: (a, b) => pairs.set([a.id, a.offset, b.offset].join('/'), [a.id, b.offset]),
  });
  visit(mesh, true);
  for (const p of atlas.parts) {
    if (p.id === mesh.id || !box(pelvicVeinBounds(p)).intersectsBox(region)) continue;
    visit(state.get(p.id) ?? streams(p), false);
  }
  return pairs;
}

// Posterior rays, 0.25 mm apart, span the terminal sites and lower sacrum.
const width = 132, height = 248;
function posterior(meshes) {
  const field = new Float64Array(width * height).fill(Infinity);
  for (const mesh of meshes) {
    const v = vertices(mesh);
    for (let i = 0; i < mesh.indices.length; i += 3) {
      const [a, b, c] = [0, 1, 2].map(k => v[mesh.indices[i + k]]);
      const { min, max } = new Box3().setFromPoints([a, b, c]);
      const u = b.clone().sub(a), w = c.clone().sub(a), det = u.x * w.y - u.y * w.x;
      if (!det) continue;
      for (let j = Math.max(0, Math.floor(4 * (min.y - 860))); j < height && 860 + j / 4 <= max.y; j++) {
        const dy = 860 + (j + 0.5) / 4 - a.y;
        for (let k = Math.max(0, Math.floor(4 * (min.x + 5))); k < width && -5 + k / 4 <= max.x; k++) {
          const dx = -5 + (k + 0.5) / 4 - a.x;
          const s = (dx * w.y - dy * w.x) / det, t = (dy * u.x - dx * u.y) / det;
          const index = width * j + k;
          if (s >= 0 && t >= 0 && s + t <= 1)
            field[index] = Math.min(field[index], a.z + u.z * s + w.z * t);
        }
      }
    }
  }
  return field;
}
const tissue = posterior([leftGluteusId, 'FJ1527M', 'FJ3393'].map(id => streams(parts.get(id))));
const exposed = m => posterior([m]).filter((z, i) => z < tissue[i] && Number.isFinite(tissue[i])).length;

// Require every sacral-vein vertex to lie in front of the bone and behind
// the rectum. Disappearance from a posterior projection alone is insufficient.
function clearance(vessel, tissueId, sign) {
  const mesh = streams(parts.get(tissueId)), points = vertices(mesh);
  const ray = new Ray(new Vector3(), new Vector3(0, 0, -sign)), hit = new Vector3();
  let margin = Infinity;
  for (const p of vessel) {
    ray.origin.set(p.x, p.y, sign * 1000);
    let gap = Infinity;
    for (let i = 0; i < mesh.indices.length; i += 3) {
      const a = points[mesh.indices[i]], b = points[mesh.indices[i + 1]], c = points[mesh.indices[i + 2]];
      if (ray.intersectTriangle(a, b, c, false, hit)) gap = Math.min(gap, sign * (p.z - hit.z));
    }
    assert.ok(Number.isFinite(gap), 'missing reference surface ' + tissueId);
    margin = Math.min(margin, gap);
  }
  return margin;
}

for (const [id, before] of raw) {
  const part = parts.get(id), after = fitted.get(id);
  const lower = id === 'FJ3471', sacral = id === 'FJ3526';
  assert.equal(part.conceptId, sacral ? 'FMA18907' : 'FMA18888');
  assert.deepEqual(assembled.parts.find(p => p.id === id), pelvicVeinBounds(part));
  const drawn = fitMaleSurface(id, before.positions, before.normals, before.indices);
  assert.deepEqual(drawn.positions, after.positions);
  assert.deepEqual(drawn.normals, after.normals);
  if (sacral && !sacralFitEnabled) {
    assert.equal(after.positions, before.positions);
    assert.equal(after.normals, before.normals);
    assert.equal(pelvicVeinBounds(part), part);
    continue;
  }
  const saved = structuredClone(before);
  assert.deepEqual(fit(before), after);
  assert.deepEqual(before, saved);
  assert.notEqual(after.positions.buffer, before.positions.buffer);
  assert.notEqual(after.normals.buffer, before.normals.buffer);
  assert.equal(fit(after).positions, after.positions);
  const other = before.positions.slice();
  other[lower ? 0 : 12] += 0.001;
  assert.equal(fit({ ...before, positions: other }).positions, other);
  const reversed = before.indices.slice().reverse();
  assert.equal(fit({ ...before, indices: reversed }).positions, before.positions);
  if (built) {
    const study = read('study-male.json'), entry = study.parts.find(p => p.id === id);
    if (entry) assert.deepEqual(fit(streams(entry, study)), after);
  }
  validateGeometry({ pos: after.positions, idx: after.indices }, id);
  assert.equal(newlyCrossingVertices(before.positions, after.positions, before.indices).size, 0);
  const src = vertices(before), dst = vertices(after), bounds = box(pelvicVeinBounds(part));
  const duplicates = new Map();
  let moved = 0, max = 0;
  for (const [i, a] of src.entries()) {
    const b = dst[i], key = a.toArray().join(',');
    if (duplicates.has(key)) assert.ok(duplicates.get(key).equals(b), 'split seam');
    duplicates.set(key, b);
    assert.ok(bounds.containsPoint(a) && bounds.containsPoint(b));
    if (a.equals(b)) continue;
    if (!sacral) assert.ok(a.y < (lower ? 887 : 911.22), id + ' outside fitted interval');
    moved++;
    max = Math.max(max, a.distanceTo(b));
  }
  assert.equal(moved, sacral ? 280 : lower ? 62 : 49);
  assert.ok(max <= (sacral ? 14.44 : lower ? 8.71 : 1.07));
  if (sacral) {
    assert.ok(dst.every(p => p.x > 0.1), 'left sacral vein crosses the midline');
    const sacrum = clearance(dst, 'FJ3393', 1), rectum = clearance(dst, 'FJ2571', -1);
    assert.ok(sacrum > 0.05 && rectum > 0.05);
    console.log('Minimum axial gaps in mm', { sacrum, rectum });
  }
  let originalVolume = 0, fittedVolume = 0;
  for (let i = 0; i < before.indices.length; i += 3) {
    const triangle = points => new Triangle(...[0, 1, 2].map(k => points[before.indices[i + k]]));
    const a = triangle(src), b = triangle(dst);
    const normal = a.getNormal(new Vector3()), updated = b.getNormal(new Vector3());
    assert.ok(normal.dot(updated) > (sacral || lower ? 0.72 : 0.9));
    const ratio = b.getArea() / a.getArea();
    assert.ok(ratio > (sacral ? 0.76 : 0.84) && ratio < 1.2);
    originalVolume += a.a.dot(normal) * a.getArea() / 3;
    fittedVolume += b.a.dot(updated) * b.getArea() / 3;
  }
  assert.ok(Math.abs(fittedVolume / originalVolume - 1) < (sacral ? 0.001 : 0.008));

  const old = crossings(before, raw), now = crossings(after, fitted);
  for (const key of now.keys()) assert.ok(old.has(key), 'new crossing ' + key);
  if (sacral) {
    for (const [neighbor, count] of [['FJ3469', 23], ['FJ3531', 65]])
      assert.equal([...now.values()].filter(([partId]) => partId === neighbor).length, count);
  }
  const surface = sacral ? 'FJ3393' : leftGluteusId;
  let removed = 0;
  for (const [key, [neighbor, i]] of old) {
    if (!now.has(key)) {
      assert.equal(neighbor, surface);
      removed++;
    }
    if (neighbor !== surface)
      for (const k of before.indices.slice(i, i + 3)) assert.ok(src[k].equals(dst[k]), neighbor);
  }
  assert.equal(removed, sacral ? 70 : lower ? 18 : 0);
  const first = exposed(before), last = exposed(after);
  assert.ok(first > (sacral ? 30 : 100) && (sacral || lower ? last === 0 : last < first * 0.9));
  console.log(built ? 'Build' : 'Source', id, moved, 'vertices, max', max.toFixed(3),
    'mm, posterior samples', first, 'to', last, 'crossings removed', removed, 'added 0');
}
