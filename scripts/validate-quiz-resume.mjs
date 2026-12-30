// An unfinished quiz must come back exactly as it was left, or not at all.
import assert from 'node:assert/strict';
import { PRACTICALS } from '../app/practicals.ts';
import { begin, beginRecall, mixedSet, missedReviewSet } from '../app/studio.ts';
import { quizCursor, dropQuiz, quizKey, quizPlace, readQuiz, savedRound, saveQuiz, startOver } from '../app/quiz-resume.ts';

const data = new Map();
globalThis.localStorage = { getItem: (k) => data.get(k) ?? null, setItem: (k, v) => data.set(k, String(v)) };
const KEY = 'atlas.studio.quizzes';
const DAY = 86_400_000;
const now = 1_800_000_000_000;
const lab = PRACTICALS.find((l) => l.id === 'bronchial-tree');
const miss = { ok: false, label: 'esophagus', option: undefined };
const right = { ok: true, label: 'left main bronchus', option: undefined };
const raw = () => JSON.parse(data.get(KEY));
const edit = (change) => {
  const all = raw();
  change(all[lab.id]);
  data.set(KEY, JSON.stringify(all));
};

// Opening a quiz is not progress.
saveQuiz(begin(lab, 'quiz'), false, now);
assert.equal(readQuiz(lab, now), null);

// Answers, order, retry state and answer mode survive unchanged.
const run = { ...beginRecall(lab, { attempts: 1 }), attempts: [miss, right], index: 2 };
saveQuiz(run, true, now);
const back = readQuiz(lab, now);
assert.deepEqual(back.session, run);
assert.equal(back.typed, true);
assert.equal(quizPlace(back), 'question 3 of 5');
assert.deepEqual([...data.keys()], [KEY], 'study records are untouched');
saveQuiz(begin(lab, 'quiz'), false, now);
assert.deepEqual(readQuiz(lab, now).session, run, 'a fresh, unanswered quiz keeps the earlier place');
assert.deepEqual(startOver(run).order, run.order);
assert.equal(startOver(run).attempts.length, 0);

// An answered question is not asked again.
saveQuiz({ ...run, index: 1 }, true, now);
assert.equal(readQuiz(lab, now).session.index, 2);
const all5 = { ...run, index: 4, attempts: [miss, right, miss, miss, miss] };
saveQuiz(all5, false, now);
assert.deepEqual(readQuiz(lab, now).session, all5);
const retry = { ...begin(lab, 'quiz', 0, [1, 3]), attempts: [right], index: 1 };
saveQuiz(retry, false, now);
assert.deepEqual(readQuiz(lab, now).session, retry);

// Language switches should never translate the learner's own typed text.
const typed = { ...begin(lab, 'quiz'), order: [0, 1, 2, 3, 4], attempts: [{ ...miss, label: 'Mi respuesta', typed: true }], index: 1 };
saveQuiz(typed, true, now);
assert.deepEqual(readQuiz(lab, now).session, typed);

// The stored limit counts UTF-16 units, including both halves of a surrogate pair.
for (const label of ['x'.repeat(500), '骨'.repeat(500), '🦴'.repeat(250), 'e\u0301'.repeat(250)]) {
  const boundary = { ...typed, attempts: [{ ...typed.attempts[0], label }] };
  saveQuiz(boundary, true, now);
  assert.deepEqual(readQuiz(lab, now).session, boundary);
  const before = data.get(KEY);
  const over = { ...boundary, index: 1, attempts: [...boundary.attempts, { ...typed.attempts[0], label: label + 'x' }] };
  saveQuiz(over, true, now + 1);
  assert.equal(data.get(KEY), before, 'unreadable attempt must not replace healthy progress');
  edit((v) => { v.attempts[0].label = label + 'x'; });
  assert.equal(readQuiz(lab, now), null, 'oversized stored labels remain invalid');
}

// Expiry and changed questions.
saveQuiz(run, true, now);
assert.ok(readQuiz(lab, now + 14 * DAY - 1));
assert.equal(readQuiz(lab, now + 14 * DAY), null);
const changed = { ...lab, questions: lab.questions.map((q, i) => (i ? q : { ...q, answer: 'Changed' })) };
assert.equal(readQuiz(changed, now), null);

// Damaged data is refused, never repaired.
for (const [name, change] of Object.entries({
  order: (v) => (v.order = [0, 0, 1, 2, 3]),
  range: (v) => (v.order[0] = 9),
  short: (v) => v.order.pop(),
  index: (v) => (v.index = 4),
  attempts: (v) => (v.attempts = 'x'),
  ok: (v) => (v.attempts[0].ok = 1),
  label: (v) => (v.attempts[0].label = {}),
  option: (v) => (v.attempts[0].option = 99),
  typed: (v) => delete v.typed,
  typedAnswer: (v) => (v.attempts[0].typed = 'yes'),
  round: (v) => (v.recallRound = -1),
  date: (v) => (v.at = now + 9 * DAY),
})) {
  saveQuiz(run, true, now);
  edit(change);
  assert.equal(readQuiz(lab, now), null, name);
}
for (const bad of ['{', '[]', '"x"', 'null', JSON.stringify({ [lab.id]: null })]) {
  data.set(KEY, bad);
  assert.equal(readQuiz(lab, now), null);
}

// The course quiz returns to the same round, separately for each track.
const male = PRACTICALS.filter((l) => l.sex === 'male');
const mixed = mixedSet(male, 3);
const course = { ...begin(mixed, 'quiz'), attempts: [miss], index: 1 };
saveQuiz(course, false, now);
assert.equal(quizKey(mixed), 'mixed-male');
assert.equal(savedRound('mixed-male'), 3);
assert.equal(readQuiz(mixedSet(male, savedRound('mixed-male')), now).session.index, 1);
assert.equal(readQuiz(mixedSet(male, 2), now), null);
assert.equal(readQuiz(mixedSet(PRACTICALS, 3), now), null);

saveQuiz(run, true, now);
dropQuiz(lab, now);
assert.equal(readQuiz(lab, now), null);
assert.ok(raw()['mixed-male'], 'finishing one quiz keeps the others');
console.log('Unfinished quizzes: saved place, expiry, changed questions and damaged data checked.');

// A resumed page owns only the checkpoint it observed, never a later attempt.
data.clear();
const session = begin(lab, 'quiz');
const active = quizCursor(session);
const answered = { ...session, attempts: [right] };
assert(active(answered, false));
const resumed = readQuiz(lab).session;
const otherTab = quizCursor(resumed);
const advanced = { ...answered, index: 1, attempts: [right, miss] };
assert(active(advanced, false));
assert(!otherTab({ ...resumed, attempts: [right, right] }, false));
assert.equal(readQuiz(lab).session.attempts.length, 2);
const final = { ...session, index: 4, attempts: [right, miss, right, right, right] };
assert(active(final, false));
const stale = readQuiz(lab).session;
const staleFinish = quizCursor(stale);
const end = { ...final, phase: 'results' };
assert(active(end, false));
assert(!active(end, false));
assert(!staleFinish({ ...stale, phase: 'results' }, false));
assert.equal(readQuiz(lab), null);
const newRun = begin(lab, 'quiz');
assert(quizCursor(newRun)({ ...newRun, attempts: [miss] }, false));
assert(!staleFinish({ ...stale, phase: 'results' }, false));
assert.equal(readQuiz(lab).session.attempts[0].ok, false);
const restarted = quizCursor(readQuiz(lab).session);
dropQuiz(lab);
assert(!restarted({ ...newRun, attempts: [right] }, false));
const fresh = quizCursor(session);
data.set('atlas.studio.lessons', JSON.stringify({ [lab.id]: { lastTest: 10 } }));
assert(!fresh(answered, false));
assert.equal(readQuiz(lab), null);
console.log('Stale answer, completed attempt, duplicate finish, newer run and first-question guards passed.');

// A legacy, fully answered checkpoint can survive an earlier build's result.
data.clear();
const gradeKey = 'atlas.studio.lessons';
const result = { score: 5, total: 5, lastTest: now, attempts: 1 };
const legacy = (session, at) => {
  saveQuiz(session, false, at);
  const rows = raw();
  delete rows[quizKey(session.lesson)].priorGrade;
  data.set(KEY, JSON.stringify(rows));
};
data.set(gradeKey, JSON.stringify({ [lab.id]: result }));
for (const at of [now - 380, now]) {
  legacy(all5, at);
  const bytes = data.get(KEY);
  assert.equal(readQuiz(lab, now), null);
  assert(!quizCursor(all5)({ ...all5, phase: 'results' }, false));
  assert.equal(data.get(KEY), bytes);
}
legacy(run, now + 1);
assert.equal(readQuiz(lab, now + 1).session.index, 2);
const retake = begin(lab, 'quiz');
assert(quizCursor(retake)({ ...retake, attempts: [right] }, true));
for (const attempt of [all5, retry]) {
  saveQuiz(attempt, false, now);
  assert.deepEqual(readQuiz(lab, now).session, attempt);
}
const waiting = quizCursor(retry);
data.set(gradeKey, JSON.stringify({ [lab.id]: { ...result, attempts: 2 } }));
assert.equal(readQuiz(lab, now), null);
assert(!waiting({ ...retry, phase: 'results' }, false));
legacy(course, now - 1);
data.set(gradeKey, JSON.stringify({ 'mixed-male': result }));
assert.equal(savedRound('mixed-male'), 0);
assert.equal(readQuiz(mixed, now), null);
saveQuiz(course, false, now);
assert.equal(savedRound('mixed-male'), 3);
assert.equal(readQuiz(mixedSet(male, 8), now).session.index, 1);
const review = missedReviewSet([lab], { [lab.id]: { misses: [0, 1] } });
saveQuiz({ ...begin(review, 'quiz'), attempts: [miss] }, false, now);
assert.equal(readQuiz(review, now).session.index, 1);
console.log('Prior grade, equal time retake, partial resume, retry, mixed rollover and missed review passed.');
