// Run after correcting meshes and generating study packs. Never touch the
// source assets; keep the stable gzip URLs for cached manifests, recovery
// and post-build validators. Only the raw copies are redundant.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { existsSync, readdirSync, readFileSync, realpathSync, unlinkSync, writeFileSync } from 'node:fs';
import { basename, join } from 'node:path';
import { gzipSync } from 'node:zlib';
import { fitMaleSurface } from '../app/male-surface-fit.ts';
import { fitFemaleChunk } from '../app/female-fit.ts';
import { loadModelChunk } from '../app/model-download.ts';
import { GRID } from '../app/model-unpack.ts';
import { neighborVertices, registerNeighborSurface } from '../app/neighbor-surfaces.ts';
import { orderTriangles, packMesh } from './lib/pack-mesh.mjs';
import { readChunk } from './lib/read-chunk.mjs';
import { openingView, surfaceShares } from './lib/surface-cover.mjs';

const dir = realpathSync(process.argv[2] ?? new URL('../dist/models/', import.meta.url));
assert.notEqual(dir, realpathSync(new URL('../public/models/', import.meta.url)));
const file = (url) => join(dir, basename(url));

// Use the original meshes for the first interactive frame. The skull, axial
// skeleton and major limb bones give a recognizable view as other layers load.
const firstBones = /\b(?:frontal bone|parietal bone|occipital bone|cranium and maxilla|mandible|clavicle|sternum|manubrium|sacrum|hip bone|ilium compact bone|femur|tibia|humerus|radius|ulna|calcaneus)\b|^(?:(?:left|right) )?(?:\w+ )?rib\b|^(?:\w+ )?(?:cervical|thoracic|lumbar) vertebra\b/i;
const limbDetail = /condyle|groove|styloid|(?:proximal|distal) end/i;

// Sort the parts into the first skeleton, what shows from the outside and what
// the outside hides. A slow visit can then start with the first two. Computed
// here from the shapes themselves, so new or changed parts sort themselves.
function sortByVisibility(atlas, name) {
  const view = openingView(atlas, dir);
  const shares = surfaceShares(view);
  const surface = view.under.map(({ part }) => ({ id: part.id, share: shares.get(part.id) ?? 0 })).sort((a, b) => b.share - a.share);
  const outside = new Set(view.skin.map(({ part }) => part.id));
  let missing = surface.reduce((sum, { share }) => sum + share, 0);
  for (const { id, share } of surface) {
    // What is left would change one point in two thousand.
    if (missing <= 0.0005) break;
    outside.add(id);
    missing -= share;
  }

  const sources = atlas.chunks.map((chunk) => readChunk(dir, chunk.url));
  for (const { url } of atlas.chunks) superseded.add(basename(url));
  const rawBytes = (part) => part.vertexCount * 18 + part.indexCount * 4;
  const worth = (part) => (shares.get(part.id) ?? 0) / rawBytes(part);
  const isFirst = (part) => part.system === 'skeletal' && firstBones.test(part.name) && !limbDetail.test(part.name);
  const first = atlas.parts.filter(isFirst);
  assert.ok(first.length > 0, 'No first-view bones in ' + name);
  const others = atlas.parts.filter((part) => !isFirst(part));
  // The most surface for the least data comes first. Hidden parts stay with
  // their own system, so opening one layer needs few files.
  const shown = others.filter((part) => outside.has(part.id)).sort((a, b) => worth(b) - worth(a));
  const enclosed = others.filter((part) => !outside.has(part.id)).sort((a, b) => (a.system < b.system ? -1 : a.system > b.system ? 1 : 0));
  const batches = (parts) => {
    const result = [];
    let room = 0;
    for (const part of parts) {
      if (room <= 0) {
        result.push([]);
        room = 2.4e6;
      }
      result.at(-1).push(part);
      room -= rawBytes(part);
    }
    return result;
  };
  function writeGroup(parts, index, stem) {
    const buffers = [];
    let offset = 0;
    for (const part of parts) {
      const source = sources[part.chunk];
      for (const [field, length] of [
        ['positions', part.vertexCount * 12],
        ['normals', part.vertexCount * 6],
        ['indices', part.indexCount * 4],
      ]) {
        const start = part[field];
        const end = start + length;
        assert.ok(start >= 0 && end <= source.length, part.id + ' ' + field);
        const padding = (4 - offset % 4) % 4;
        if (padding) buffers.push(Buffer.alloc(padding));
        offset += padding;
        part[field] = offset;
        buffers.push(source.subarray(start, end));
        offset += length;
      }
      part.chunk = index;
    }
    const raw = Buffer.concat(buffers, offset);
    const compressed = gzipSync(raw);
    const digest = createHash('sha256').update(compressed).digest('hex').slice(0, 16);
    const url = '/models/' + stem + '-' + digest + '.bin';
    const gzip = url + '.gz';
    writeFileSync(file(gzip), compressed);
    // Lets the viewer fetch the outside of the body before what it hides.
    const cover = Math.round(1000 * parts.reduce((sum, part) => sum + (shares.get(part.id) ?? 0), 0));
    return { url, gzip, bytes: raw.length, gzipBytes: compressed.length, cover };
  }

  // Leave the original gzip files available for clients that still have an
  // older manifest.
  const groups = [
    { parts: first, stem: '-first-view', flags: { firstView: true, outside: true } },
    ...batches(shown).map((parts) => ({ parts, stem: '-outside', flags: { outside: true } })),
    ...batches(enclosed).map((parts) => ({ parts, stem: '-inside', flags: {} })),
  ];
  atlas.chunks = groups.map(({ parts, stem, flags }, index) => ({ ...writeGroup(parts, index, name + stem), ...flags }));
  atlas.outsideSystems = view.state.visible;

  // A visit that saves data may never fetch the hidden parts. This small file
  // lets it list the structures near a selection like any other visit.
  const samples = {};
  const buffers = atlas.chunks.map(({ url }, index) => {
    const { buffer } = Uint8Array.from(readChunk(dir, url));
    fitFemaleChunk(atlas, index, buffer);
    return buffer;
  });
  for (const part of enclosed) {
    const buffer = buffers[part.chunk], positions = new Float32Array(buffer, part.positions, part.vertexCount * 3);
    const fitted = atlas.sex === 'male' ? fitMaleSurface(part.id, positions, new Int16Array(buffer, part.normals, part.vertexCount * 3),
      new Uint32Array(buffer, part.indices, part.indexCount)).positions : positions;
    registerNeighborSurface(part, fitted);
    const points = neighborVertices.get(part);
    if (points) samples[part.id] = Array.from(points, (x) => Math.round(x * GRID));
  }
  const raw = Buffer.from(JSON.stringify(samples)), compressed = gzipSync(raw, { level: 9 });
  const url = '/models/' + name + '-samples-' + createHash('sha256').update(compressed).digest('hex').slice(0, 16) + '.bin';
  writeFileSync(file(url + '.gz'), compressed);
  atlas.chunks.push({ url, gzip: url + '.gz', bytes: raw.length, gzipBytes: compressed.length, samples: true });
}

// The viewer corrects a few male surfaces after download, and only when their
// points and triangles are exactly the ones it knows.
function corrected(raw, part) {
  const positions = new Float32Array(raw.buffer, part.positions, part.vertexCount * 3);
  const normals = new Int16Array(raw.buffer, part.normals, part.vertexCount * 3);
  const fit = fitMaleSurface(part.id, positions, normals, new Uint32Array(raw.buffer, part.indices, part.indexCount));
  return fit.positions !== positions && fit;
}

const firstViews = {};
const needed = new Set();
const superseded = new Set();

for (const name of ['atlas', 'atlas-female', 'study-male', 'study-female', 'bonehub']) {
  const manifest = file(name + '.json');
  const atlas = JSON.parse(readFileSync(manifest));
  if (name === 'atlas' || name === 'atlas-female') sortByVisibility(atlas, name);
  let original = 0;
  let transfer = 0;
  let correctedParts = 0;
  for (const [index, chunk] of atlas.chunks.entries()) {
    const raw = readChunk(dir, chunk.url);
    assert.equal(raw.length, chunk.bytes);
    if (chunk.samples) {
      needed.add(basename(chunk.gzip));
      continue;
    }
    delete chunk.mesh;
    original += chunk.gzipBytes;
    assert(chunk.gzip && existsSync(file(chunk.gzip)), 'Missing fallback for ' + chunk.url);
    needed.add(basename(chunk.gzip));
    superseded.add(basename(chunk.url));
    const parts = atlas.parts.filter((p) => p.chunk === index);
    // See-through surfaces blend in the order their triangles are drawn.
    const source = Uint8Array.from(raw);
    const fits = new Map(atlas.sex === 'male' ? parts.map((part) => [part.id, corrected(source, part)]) : []);
    const ordered = orderTriangles(raw, parts, (part) => part.system === 'integumentary' || !!fits.get(part.id));
    for (const [id, fit] of fits) {
      if (fit) assert.deepEqual(corrected(ordered, parts.find((part) => part.id === id)), fit, id + ' lost its correction');
      else assert.ok(!corrected(ordered, parts.find((part) => part.id === id)), id);
    }
    correctedParts += [...fits.values()].filter(Boolean).length;
    const packed = packMesh(ordered, parts);
    const compressed = gzipSync(packed, { level: 9 });
    assert.ok(compressed.length < chunk.gzipBytes, chunk.url + ' grew');
    const digest = createHash('sha256').update(compressed).digest('hex').slice(0, 16);
    const url = chunk.url.replace(/\.bin$/, '.' + digest + '.bin.gz');
    assert.notEqual(url, chunk.url);
    writeFileSync(file(url), compressed);
    chunk.mesh = { url, bytes: packed.length, gzipBytes: compressed.length };
    needed.add(basename(url));
    transfer += compressed.length;

    // Exercise the same decompression, decoder and relative paths as the
    // browser. A successful fallback must not mask a broken pack.
    const decoded = await loadModelChunk(chunk, new AbortController().signal, (path) => {
      assert.equal(path, url.replace(/^\/+/, ''));
      return new Response(readFileSync(file(path)));
    });
    // Bytes that no part refers to are left out.
    for (const part of parts) {
      for (const [start, length] of [
        [part.positions, part.vertexCount * 12], [part.normals, part.vertexCount * 6], [part.indices, part.indexCount * 4],
      ]) {
        const before = Buffer.from(ordered.buffer, start, length);
        assert.ok(before.equals(Buffer.from(decoded, start, length)), part.id + ' did not round-trip: ' + url);
      }
    }
  }
  writeFileSync(manifest, JSON.stringify(atlas));
  const start = atlas.chunks.find((chunk) => chunk.firstView);
  if (start) firstViews[name === 'atlas' ? 'male' : 'female'] = start.mesh.url;
  console.log(name, original, '→', transfer, 'bytes, lossless model downloads,', correctedParts, 'corrected parts kept in order');
}

// Tell the start script where each first skeleton, the course text and each lab
// are, so they need not wait for the app.
const boot = join(dir, '..', 'boot.js');
if (existsSync(boot)) {
  assert(firstViews.male && firstViews.female);
  const course = readdirSync(join(dir, '..', 'assets')).filter((name) => /^curriculum-.*\.js$/.test(name));
  assert.equal(course.length, 1, 'Expected one course file');
  const lessons = (sex) => JSON.parse(readFileSync(file('study-' + sex + '.json'))).lessonIds;
  let source = readFileSync(boot, 'utf8');
  for (const [slot, value] of [
    ['{/* first view */}', firstViews],
    ['{/* lab start */}', { course: './assets/' + course[0], labs: { male: lessons('male'), female: lessons('female') } }],
  ]) {
    assert.equal(source.split(slot).length, 2, 'Expected one slot in boot.js: ' + slot);
    source = source.replace(slot, JSON.stringify(value));
  }
  writeFileSync(boot, source);
}

let removedFiles = 0;
for (const name of superseded) {
  if (needed.has(name)) continue;
  const target = join(dir, name);
  if (existsSync(target)) {
    unlinkSync(target);
    removedFiles++;
  }
}
console.log('Pruned', removedFiles, 'superseded chunk files from', dir);
