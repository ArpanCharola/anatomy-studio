// The first files of a slow visit must draw the whole outside of the body. Check
// the files that were built, with the viewer's own choice of files, and from
// other directions than the ones used to sort them.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { prepareAtlas } from '../app/discovery.ts';
import { resolveGroup } from '../app/dissection.ts';
import { neededChunks, readSamples } from '../app/model-download.ts';
import { neighborVertices } from '../app/neighbor-surfaces.ts';
import { findNeighbors, registerNeighborSurface } from '../app/neighbors.ts';
import { visibleIds } from '../app/studio.ts';
import { readChunk } from './lib/read-chunk.mjs';
import { directions, lookAt, openingView } from './lib/surface-cover.mjs';

const dir = fileURLToPath(new URL('../dist/models/', import.meta.url));
const views = [...directions(14, 0.7), [0, 0.05, 1], [0, 0.05, -1], [1, 0.05, 0], [-1, 0.05, 0]].map((view) => {
  const length = Math.hypot(...view);
  return view.map((n) => n / length);
});

for (const name of process.argv.length > 2 ? process.argv.slice(2) : ['atlas', 'atlas-female']) {
  const atlas = JSON.parse(readFileSync(dir + name + '.json'));
  const { state, under, skin } = openingView(atlas, dir);
  const first = neededChunks(atlas, state, true);
  const all = neededChunks(atlas, state);
  assert.ok(first.size && first.size < all.size, name + ' has nothing to leave for later');
  const size = (chunks) => [...chunks].reduce((sum, i) => sum + atlas.chunks[i].mesh.gzipBytes, 0);
  assert.ok(size(first) < 0.65 * size(all), name + ' starts with too much');
  for (const { part } of skin) assert.ok(first.has(part.chunk), part.id + ' skin is missing');

  const looks = views.map((view) => lookAt(under, view));
  const gaps = (chunks) => looks.map((owners) => {
    let surface = 0, missing = 0;
    for (const index of owners) {
      if (index < 0) continue;
      surface++;
      if (!chunks.has(under[index].part.chunk)) missing++;
    }
    return missing / surface;
  });
  const missing = gaps(first), worst = Math.max(...missing), mean = missing.reduce((a, b) => a + b) / missing.length;
  assert.ok(mean < 0.002 && worst < 0.005, `${name}: the first files leave ${(100 * worst).toFixed(2)}% of one view empty`);
  // The check must notice when any large file is left out.
  for (const chunk of first) {
    if (atlas.chunks[chunk].cover < 10) continue;
    const fewer = new Set(first);
    fewer.delete(chunk);
    assert.ok(Math.max(...gaps(fewer)) >= 0.005, name + ' would not miss file ' + chunk);
  }

  // Without the hidden files, a selection must list the same nearby structures.
  const viewer = prepareAtlas(atlas), shown = new Set(visibleIds(viewer, state));
  const points = readSamples(Uint8Array.from(readChunk(dir, atlas.chunks.find((chunk) => chunk.samples).url)).buffer);
  for (const { part, points } of [...under, ...skin]) registerNeighborSurface(viewer.parts.find(({ id }) => id === part.id), points);
  const visible = under.filter(({ part }) => first.has(part.chunk));
  const picks = visible.filter((_, i) => i % Math.ceil(visible.length / 60) === 0)
    .map(({ part }) => resolveGroup(viewer, part.id, 'organ', shown).concept);
  const lists = () => picks.map((concept) => findNeighbors(viewer, concept, shown, 6).map((near) => near.concept.name));
  const expected = lists();
  for (const part of viewer.parts) if (!first.has(part.chunk)) neighborVertices.delete(part);
  assert.notDeepEqual(lists(), expected);
  for (const part of viewer.parts) if (points.has(part.id)) registerNeighborSurface(part, points.get(part.id));
  assert.deepEqual(lists(), expected, name + ' nearby structures');
  console.log(`${name}: ${(size(first) / 1e6).toFixed(1)} of ${(size(all) / 1e6).toFixed(1)} MB draws the outside. ` +
    `Missing from ${views.length} other views: ${(100 * mean).toFixed(2)}% on average, ${(100 * worst).toFixed(2)}% at most.`);
}
