import assert from 'node:assert/strict';
import test from 'node:test';
import { everyLab, labById, labsFor, levelOf } from '../app/curriculum.ts';
import { landmarkDrills } from '../app/landmark-drills.ts';
import { shareLessonURL } from '../app/lesson-share.ts';
import { linkedPractice, practiceSession, practiceState } from '../app/practice-round.ts';
import { begin, linkedLesson, mixedSet } from '../app/studio.ts';

const roots = ['https://example.org/', 'http://example.org:8080/atlas/'];
const extra = '&source=DEMO&class=DEMO&answer=DEMO&native=1&spotter=DEMO&course=1&step=DEMO#DEMO';
const lab = labById('bronchial-tree');
test('copy only the active lab, course context and one-based step', () => {
  for (const root of roots) for (const lesson of everyLab) {
    const level = levelOf(lesson.id);
    const href = root + '?lang=es-MX&lang=DEMO&level=' + level + '&track=all' + extra;
    const run = begin(lesson, 'learn', lesson.steps.length - 1);
    const copy = shareLessonURL(href, run, null, false, false);
    assert.equal(copy, root + '?lang=es&practical=' + lesson.id + '&level=' + level + '&track=all&step=' + lesson.steps.length);
    assert.equal(linkedLesson(lesson, new URL(copy).searchParams).index, run.index);
  }
});

test('practice scopes and local landmark ordinals reopen the same exercise', () => {
  for (const item of landmarkDrills) for (const scope of ['step', 'lab', 'block']) {
    const run = practiceSession(item);
    const drill = { ...practiceState(item, scope), picked: 'DEMO', result: 'shown', retryItems: [item] };
    const copied = shareLessonURL(roots[1] + '?track=all' + extra, run, drill, false, false);
    assert(!copied.includes('DEMO'));
    const restored = linkedPractice(run.lesson, new URL(copied).searchParams, false);
    assert.equal(restored.item, item);
    assert.deepEqual(restored, practiceState(item, scope));
  }
});

test('quiz and results share a fresh round with no local attempt or retry subset', () => {
  for (const phase of ['quiz', 'results']) for (const recall of [true, false]) {
    const run = { ...begin(lab, 'quiz', 0, [2]), phase, attempts: [{ label: 'DEMO', ok: false, typed: true }] };
    const href = 'https://DEMO:DEMO@example.org/?lang=DEMO&level=DEMO&track=male' + extra;
    const copy = shareLessonURL(href, run, null, recall, false);
    assert.equal(copy, roots[0] + '?practical=bronchial-tree&track=male&quiz=' + (recall ? 'recall' : '1'));
    const fresh = linkedLesson(lab, new URL(copy).searchParams);
    assert(!fresh.retry && !fresh.attempts.length && fresh.order.length === lab.questions.length);
    assert.equal(!!fresh.recallRound, recall);
  }
});

test('a course quiz keeps the active track and round even with a stale URL', () => {
  for (const maleOnly of [true, false]) for (const round of [0, 1, 2, 3, 4]) {
    const lesson = mixedSet(labsFor('preclinical', maleOnly), round);
    const href = roots[1] + '?round=DEMO&track=' + (maleOnly ? 'all' : 'male') + extra;
    const copy = shareLessonURL(href, begin(lesson, 'quiz'), null, true, false);
    const track = maleOnly ? 'male' : 'all';
    assert.equal(copy, roots[1] + '?practical=mixed&track=' + track + '&round=' + round + '&quiz=1');
  }
});

test('only explicitly shareable spotter keys cross into a link', () => {
  const url = roots[1] + '?lang=fr' + extra;
  const link = (id, spotterKeys) => shareLessonURL(url, begin({ ...lab, id, spotterKeys, sex: 'female' }, 'quiz'), null, true, true);
  assert.equal(link('spotter', ['sample-1', 'sample-2']), roots[1] + '?lang=fr&body=female&model=bonehub&spotter=sample-1%2Csample-2&quiz=recall');
  assert.equal(link('spotter'), null);
  assert.equal(link('spotter', []), null);
  assert.equal(link('missed-review'), null);
  assert.equal(shareLessonURL('file:///DEMO/index.html', begin(lab), null, false, false), null);
});
