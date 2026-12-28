import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createChunkQueue, neededChunks, quietChunks } from '../app/model-download.ts';
import { measuredSpeed } from '../app/model-start.ts';
import { createProgress, viewProgress } from '../app/view-progress.ts';
import { PRACTICALS } from '../app/practicals.ts';
import { begin, initial, lessonScene } from '../app/studio.ts';

const load = (file) => JSON.parse(readFileSync(new URL('../public/models/' + file, import.meta.url)));
const models = { male: load('atlas.json'), female: load('atlas-female.json') };

let waits = 0;
for (const lab of PRACTICALS) {
  const atlas = models[lab.sex];
  const progress = createProgress();
  const loaded = new Set();

  // Settle a partial Explore view, as a reader does before opening Course.
  const bones = { ...initial(lab.sex), visible: ['skeletal'] };
  const skeleton = neededChunks(atlas, bones);
  for (const chunk of skeleton) loaded.add(chunk);
  progress.update(viewProgress(skeleton, loaded), loaded);
  assert.equal(progress.value(), 100, lab.id);
  assert.ok(progress.covers(skeleton), lab.id);

  const run = begin(lab, 'quiz');
  for (let index = 0; index < lab.questions.length; index++) {
    const state = lessonScene({ ...run, index }, 0);
    const needed = neededChunks(atlas, state);
    assert.ok(needed.size, lab.id);
    const missing = [...needed].filter((chunk) => !loaded.has(chunk));
    // The scene has not reported again. Grading must already be closed.
    assert.equal(progress.covers(needed), !missing.length, lab.id + ' question ' + (index + 1));
    if (missing.length) waits++;
    // Fetch the question's own geometry ahead of the rest of the body.
    const take = createChunkQueue(atlas);
    const first = new Set(Array.from(needed, () => take(state)));
    assert.deepEqual(first, needed, lab.id + ' downloads its question first');
    for (const chunk of missing) {
      assert.ok(!progress.covers(needed), lab.id);
      loaded.add(chunk);
      progress.update(viewProgress(needed, loaded), loaded);
    }
    assert.ok(progress.covers(needed), lab.id);
  }
}
assert.ok(waits > 0, 'The transition must exercise missing answer geometry');

// On a cold whole-body view, let the first skeleton arrive without
// competing for bandwidth. A new target can start loading immediately.
const cold = {
  chunks: [{}, {}, { firstView: true }],
  parts: [
    { id: 'skin', chunk: 0, system: 'integumentary' },
    { id: 'heart', chunk: 1, system: 'cardiac' },
    { id: 'femur', chunk: 2, system: 'skeletal' },
  ],
};
const wholeBody = initial('female');
const first = createChunkQueue(cold);
const arrived = new Set();
assert.equal(first(wholeBody, true, arrived), 2);
assert.equal(first(wholeBody, true, arrived), undefined);
assert.equal(first({ ...wholeBody, only: ['heart'] }, true, arrived), 1);
arrived.add(2);
assert.equal(first(wholeBody, true, arrived), 0);
const deepLink = createChunkQueue(cold);
assert.equal(deepLink({ ...wholeBody, only: ['heart'] }, true, new Set()), 1);
const hiddenSkeleton = createChunkQueue(cold);
assert.equal(hiddenSkeleton({ ...wholeBody, visible: ['cardiac'] }, true, new Set()), 1);

// The outside of the body comes before what it hides, unless the muscles are off.
const layered = {
  chunks: [{ bytes: 10, cover: 0 }, { bytes: 10, cover: 700 }, { bytes: 10, cover: 200 }, { bytes: 10, cover: 100, firstView: true }],
  parts: [
    { id: 'vessel', chunk: 0, system: 'arterial' }, { id: 'hand', chunk: 0, system: 'skeletal' }, { id: 'wrist', chunk: 0, system: 'skeletal' },
    { id: 'deltoid', chunk: 1, system: 'muscular' }, { id: 'calf', chunk: 2, system: 'muscular' }, { id: 'femur', chunk: 3, system: 'skeletal' },
  ],
};
const order = (state) => {
  const take = createChunkQueue(layered), done = new Set(), out = [];
  for (let next; (next = take(state, true, done)) !== undefined; done.add(next)) out.push(next);
  return out;
};
assert.deepEqual(order(initial('male')), [3, 1, 2, 0]);
assert.deepEqual(order({ ...initial('male'), selected: ['wrist'] }).slice(0, 1), [0]);
assert.deepEqual(order({ ...initial('male'), visible: ['skeletal', 'arterial'] }), [3, 0]);

// Hiding every layer leaves nothing to wait for, however little has arrived.
for (const atlas of Object.values(models)) {
  const none = neededChunks(atlas, { visible: [], selected: [] });
  assert.equal(none.size, 0);
  assert.equal(viewProgress(none, new Set([0])), 100);
}
assert.equal(viewProgress(new Set([1, 2, 3]), new Set([1])), 33);
// Rounding must not report completion with a file outstanding.
const many = new Set(Array.from({ length: 1000 }, (_, i) => i));
assert.equal(viewProgress(many, new Set([...many].slice(1))), 99);

// Readiness can change while the displayed percentage stays the same.
const progress = createProgress();
let calls = 0;
progress.subscribe(() => calls++);
progress.update(100, new Set([1]));
progress.update(100, new Set([1, 2]));
assert.equal(calls, 2);
assert.ok(progress.covers(new Set([2])));
assert.ok(!createProgress().covers(new Set([2])));

// A slow visit needs only the outside files, until something under them shows.
{
  const part = (id, chunk, system) => ({ id, chunk, system });
  const { visible } = initial('male');
  const body = {
    outsideSystems: visible,
    chunks: [{ outside: true, firstView: true, cover: 100 }, { outside: true, cover: 900 }, {}, {}, {}, { samples: true }],
    parts: [
      part('femur', 0, 'skeletal'), part('deltoid', 1, 'muscular'), part('heart', 2, 'cardiac'),
      part('spleen', 3, 'lymphatic'), part('prostate', 4, 'reproductive'),
    ],
  };
  const whole = initial('male');
  const files = (state, outside = true) => [...neededChunks(body, state, outside)].sort();
  assert.deepEqual(files(whole), [0, 1]);
  assert.deepEqual(files(whole, false), [0, 1, 2, 3], 'Everyone else needs what they always did');
  assert.deepEqual(files({ ...whole, visible: [...visible, 'integumentary'] }), [0, 1], 'The skin hides nothing');
  assert.deepEqual(files({ ...whole, selected: ['deltoid'] }), [0, 1]);
  assert.deepEqual(files({ ...whole, selected: ['heart'], focus: ['heart'] }), [0, 1, 2], 'A search or link adds its part');
  assert.deepEqual(files({ ...whole, hidden: ['prostate'] }), [0, 1], 'Hiding an enclosed part shows nothing new');
  for (const [reason, change] of Object.entries({
    'a layer off': { visible: visible.filter((id) => id !== 'muscular') },
    'pull apart': { dissection: true }, spread: { explode: 0.2 }, moved: { offsets: { deltoid: [1, 0, 0] } },
    'a cut': { clip: { axis: 'y', position: 0.5 } }, 'a hidden muscle': { hidden: ['deltoid'] }, ghost: { ghost: true },
  })) assert.ok(files({ ...whole, ...change }).includes(2), reason + ' needs the inside');
  assert.deepEqual(files({ ...whole, visible: [...visible, 'reproductive'] }), [0, 1, 2, 3, 4]);
  assert.deepEqual(files({ ...whole, only: ['heart'] }), [2]);
  assert.deepEqual(files({ ...whole, selected: ['spleen'], isolate: true }), [3]);

  // Afterwards a slow visit fetches the rest. One that saves data does not,
  // except the points that the list of nearby structures measures.
  const quiet = (state, start) => [...quietChunks(body, state, start)].sort();
  assert.deepEqual(quiet(whole, 'slow'), [0, 1, 2, 3]);
  assert.deepEqual(quiet(whole, 'saving'), [0, 1]);
  assert.deepEqual(quiet({ ...whole, selected: ['deltoid'] }, 'saving'), [0, 1, 5]);

  // A lab that reuses this body draws every file, and the points draw nothing.
  const every = createChunkQueue(body);
  assert.deepEqual([1, 2, 3, 4, 5, 6].map(() => every(whole)).filter((chunk) => chunk !== undefined).sort(), [0, 1, 2, 3, 4]);

  // A file that did not arrive can be asked for again.
  const take = createChunkQueue(body), only = { ...whole, only: ['heart'] };
  assert.equal(take(only, true, new Set()), 2);
  assert.equal(take(only, true, new Set()), undefined);
  take.putBack(2);
  assert.equal(take(only, true, new Set()), 2);
}

// Overlapping files share the line, cached ones say nothing, and pauses between
// files are not the connection's fault.
{
  const file = (requestStart, responseEnd, transferSize) => ({ requestStart: requestStart + 5, responseEnd: responseEnd + 5, transferSize });
  assert.equal(measuredSpeed([file(0, 1000, 250_000), file(500, 2000, 250_000)]), 2);
  assert.equal(measuredSpeed([file(9000, 9500, 250_000), file(0, 500, 250_000)]), 4);
  assert.equal(measuredSpeed([file(0, 1000, 100_000)]), undefined);
  assert.equal(measuredSpeed([file(0, 1, 0), file(0, 1000, 500_000)]), 4);
}
console.log(`Verified ${waits} quiz transitions wait for their anatomy, and empty views finish loading.`);
