import assert from 'node:assert/strict';
import { UNDERGRADUATE } from '../app/lessons/undergraduate.ts';
import { advanceReading, begin } from '../app/studio.ts';

const lab = UNDERGRADUATE.find(l => l.id === 'ug-rotator-cuff');
assert.equal(lab.names.length, 4);
const learn = index => begin(lab, 'learn', index);
const last = lab.steps.length - 1;
const partial = Object.freeze({ step: 1, read: false, lastStudy: 10, score: 3, total: 5, best: 4,
  attempts: 2, misses: [1, 3], lastTest: 8, nextReview: 99, streak: 1 });
const complete = Object.freeze({ ...partial, step: last, read: true });
for (const old of [undefined, partial, complete]) {
  for (const index of [last - 1, last]) {
    for (const beat of lab.steps[index].beats.keys()) assert.equal(advanceReading(old, learn(index), beat), old);
  }
  assert.equal(advanceReading(old, begin(lab, 'quiz'), 0), old);
}
for (const old of [undefined, partial]) {
  let record = old;
  for (const [index, step] of lab.steps.entries()) {
    for (const beat of step.beats.keys()) {
      const atEnd = index === last && beat + 1 === step.beats.length;
      assert.equal(!!record?.read, atEnd);
      if (!atEnd) record = advanceReading(record, learn(index), beat, 42);
    }
  }
  assert.deepEqual(record, { ...old, step: last, read: true, lastStudy: 42 });
  assert.equal(advanceReading(record, learn(0), 2), record);
}
console.log('Guided completion, jumps, partial resume, prior completion and grade fields passed.');
