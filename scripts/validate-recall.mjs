import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { displayName } from '../app/discovery.ts';
import { PRACTICALS } from '../app/practicals.ts';
import { assembleMaleJoints } from '../app/male-joints.ts';
import { assembleMaleCns } from '../app/male-cns.ts';
import { assembleMaleThoraxNerves } from '../app/male-thorax-nerves.ts';
import { assembleThorax } from '../app/thorax-fit.ts';
import { gradeRecallAnswer, matchRecallAnswer, recallPrompt } from '../app/studio.ts';

const load = (name) => JSON.parse(readFileSync(new URL(`../public/models/${name}`, import.meta.url)));
const models = {
  female: load('atlas-female.json'),
  male: assembleMaleThoraxNerves(assembleMaleCns(assembleMaleJoints(assembleThorax(load('atlas.json'))))),
};
const otherSide = (side) => (side === 'left' ? 'right' : 'left');
const spotters = PRACTICALS.flatMap((lab) => lab.questions.filter((q) => q.correctIds?.length)
  .map((q) => ({ lab, q })));
for (const { lab, q } of spotters) {
  const prompt = recallPrompt(q);
  assert.ok(prompt.trim(), lab.id);
  assert.equal(prompt.endsWith('Include the side.'), !matchRecallAnswer(q.answer.replace(/^(right|left) /i, ''), q.answer), lab.id + ': laterality cue');
  if (q.correctIds.length > 1) assert.ok(q.recallPrompt, lab.id + ': name the whole structure');
  assert.doesNotMatch(prompt, /\b(select|locate|click|tap the|either head)\b/i, lab.id + ': picking instruction in recall');
  assert.ok(!prompt.toLowerCase().includes(q.answer.toLowerCase()), lab.id + ': recall prompt contains answer');
  const name = q.correctIds.length === 1 ? models[lab.sex].parts.find((p) => p.id === q.correctIds[0])?.name : undefined;
  if (name && / \(right\)$/i.test(name) && ['knee-stability', 'orbital-motility'].includes(lab.id)) {
    const label = displayName(name);
    const grade = typed => gradeRecallAnswer(typed, lab, q, name, () => false, [name]);
    assert.ok(grade(label), label);
    for (const wrong of [label.replace(/^Right /, 'Left '), 'not ' + label, label + ' left', label + ' 2', label + ' artery']) {
      assert.ok(!grade(wrong), wrong);
    }
  }
  const aliases = name ? [name] : undefined;
  assert.ok(matchRecallAnswer(q.answer, q.answer, aliases), `${lab.id}: displayed answer`);
  if (name) assert.ok(matchRecallAnswer(name, q.answer, aliases), `${lab.id}: source name`);
  // Naming the side of the highlighted part is extra detail, never a mistake. The other side is one.
  const shown = q.correctIds.map((id) => models[lab.sex].parts.find((p) => p.id === id)?.name);
  const sides = new Set(shown.map((n) => /\((left|right)\)|\bof (left|right) \w+$|^(left|right)\b/i.exec(n ?? '')?.slice(1).find(Boolean)?.toLowerCase()));
  const [side] = sides;
  if (sides.size === 1 && side && !/\b(left|right)\b/i.test(q.answer)) {
    const grade = (typed) => gradeRecallAnswer(typed, lab, q, shown[0], () => false, shown);
    assert.ok(grade(`${side} ${q.answer}`), `${lab.id}: correct side rejected for ${q.answer}`);
    assert.ok(!grade(`${otherSide(side)} ${q.answer}`), `${lab.id}: wrong side accepted for ${q.answer}`);
  }
  assert.ok(!matchRecallAnswer('', q.answer, aliases), `${lab.id}: empty answer`);
  assert.ok(!matchRecallAnswer(`${q.answer} artery`, q.answer, aliases), `${lab.id}: added tissue`);
  const opposites = { right: 'left', left: 'right', anterior: 'posterior', posterior: 'anterior',
    superior: 'inferior', inferior: 'superior', medial: 'lateral', lateral: 'medial' };
  const opposite = q.answer.replace(/\b(right|left|anterior|posterior|superior|inferior|medial|lateral)\b/i,
    (word) => opposites[word.toLowerCase()]);
  if (opposite !== q.answer) {
    assert.ok(!matchRecallAnswer(opposite, q.answer, aliases), `${lab.id}: opposite ${opposite} accepted for ${q.answer}`);
  }
  for (const other of lab.questions.filter((item) => item.correctIds?.length && item !== q)) {
    if (!other.correctIds.some((id) => q.correctIds.includes(id))) {
      assert.ok(!matchRecallAnswer(other.answer, q.answer, aliases), `${lab.id}: ${other.answer} accepted for ${q.answer}`);
    }
  }
}
// Compare displayed labels across each reference, ignoring repeated labels and
// overlapping target IDs, which may be deliberate uses of the same structure.
for (const { lab, q } of spotters) {
  for (const other of spotters) {
    if (lab.sex !== other.lab.sex || q.answer === other.q.answer ||
        q.correctIds.some((id) => other.q.correctIds.includes(id))) continue;
    assert.ok(!matchRecallAnswer(other.q.answer, q.answer),
      `${lab.id}: ${other.q.answer} accepted for distinct answer ${q.answer}`);
  }
}
for (const [typed, answer] of [
  ['adrenal glands', 'Adrenal gland'], ['suprarenal glands', 'Adrenal gland'],
  ['adrenal gland', 'Adrenal gland'], ['suprarenal gland', 'Adrenal gland'],
  ['right middle lobe', 'Right middle lobe segments'], ['RML', 'Right middle lobe segments'],
  ['RS6', 'Right superior segment of lower lobe'], ['right S6', 'Right superior segment of lower lobe'],
  ['right FCU', 'Right flexor carpi ulnaris'], ['R FCU', 'Right flexor carpi ulnaris'],
  ['C-1', 'Atlas'], ['C.2', 'Axis'], ['L-4', 'Fourth lumbar vertebra'], ['T-12', 'Twelfth thoracic vertebra'],
  ['right ACL', 'Right anterior cruciate ligament'], ['r ACL', 'Right anterior cruciate ligament'],
  ['right PCL', 'Right posterior cruciate ligament'], ['right MCL', 'Right tibial collateral ligament'],
  ['3rd ventricle', 'Third ventricle'], ['oesophagus', 'Esophagus'], ['left primary bronchus', 'Left main bronchus'],
]) assert.ok(matchRecallAnswer(typed, answer), `${typed} should match ${answer}`);
for (const [typed, answer] of [
  ['adrenal glands', 'Right adrenal gland'], ['suprarenal glands', 'Right adrenal gland'],
  ['left adrenal gland', 'Right adrenal gland'], ['right adrenal glands', 'Left adrenal gland'],
  ['LS6', 'Right superior segment of lower lobe'], ['S6', 'Right superior segment of lower lobe'],
  ['RS10', 'Right superior segment of lower lobe'],
  ['FCU', 'Right flexor carpi ulnaris'], ['left FCU', 'Right flexor carpi ulnaris'],
  ['C-2', 'Atlas'], ['L-5', 'Fourth lumbar vertebra'], ['T-11', 'Twelfth thoracic vertebra'],
  ['left ACL', 'Right anterior cruciate ligament'], ['ACL', 'Right anterior cruciate ligament'],
  ['right PCL', 'Right anterior cruciate ligament'], ['right LCL', 'Right tibial collateral ligament'],
  ['fourth ventricle', 'Third ventricle'], ['left main bronchus', 'Right main bronchus'],
  ['cranial nerve IV', 'cranial nerve VI'], ['CN 3', 'CN 4'],
  ['left circumflex vein', 'Left circumflex artery'], ['adrenal artery', 'Adrenal gland'],
]) assert.ok(!matchRecallAnswer(typed, answer), `${typed} must not match ${answer}`);
// A trailing letter distinguishes saved structures, even after case folding.
for (const stem of ['Left renal papilla', 'Right minor calyx', 'Sigmoid vein']) {
  const answer = stem + ' a';
  assert.ok(matchRecallAnswer('The ' + stem + ' A.', answer));
  assert.ok(!matchRecallAnswer(stem, answer));
  assert.ok(!matchRecallAnswer(stem + ' b', answer));
  assert.ok(!matchRecallAnswer(answer, stem + ' b'));
  assert.ok(!matchRecallAnswer(answer, stem));
  for (const suffix of ['a/b', 'a or b', 'b/a', 'A / B.']) {
    for (const letter of ['a', 'b']) {
      assert.ok(!matchRecallAnswer(stem + ' ' + suffix, stem + ' ' + letter), stem + ' ' + suffix);
    }
  }
  assert.ok(matchRecallAnswer('A ' + stem + ' b', stem + ' b'));
}
assert.ok(matchRecallAnswer('A renal papilla.', 'Renal papilla'));
assert.ok(matchRecallAnswer('An adrenal gland.', 'Adrenal gland'));
assert.ok(matchRecallAnswer('The head of a rib.', 'Head of rib'));
// English recall must retain the meaning of the complete response.
for (const [reason, typed, answer] of [
  ['Russian opposite side', 'левая RCA', 'Right coronary artery'],
  ['Ukrainian opposite side', 'ліва RCA', 'Right coronary artery'],
  ['opposite side before LCA', 'права LCA', 'Left coronary artery'],
  ['negated abbreviation', 'не RCA', 'Right coronary artery'],
  ['attached qualifier', 'леваяRCA', 'Right coronary artery'],
  ['trailing qualifier', 'C1 осевой позвонок', 'Atlas'],
  ['Chinese qualifier', '错误C1', 'Atlas'],
  ['Greek negation', 'όχι RCA', 'Right coronary artery'],
  ['Arabic negation', 'لا RCA', 'Right coronary artery'],
  ['extra non-ASCII digit', 'C1٢', 'Atlas'],
]) assert.equal(matchRecallAnswer(typed, answer), false, reason);
for (const typed of ['RCA', ' (RCA) ', '“RCA”', 'RCA.']) {
  assert.ok(matchRecallAnswer(typed, 'Right coronary artery'), 'punctuated abbreviation: ' + typed);
}

// Everyday muscle names accepted for the corresponding saved whole-muscle quiz,
// without allowing the wrong side or an individual head of the muscle.
for (const [typed, answer] of [
  ['quadriceps', 'Quadriceps femoris'], ['biceps', 'Biceps brachii'], ['triceps', 'Triceps brachii'],
  ['delts', 'Deltoid'], ['traps', 'Trapezius'], ['pecs', 'Pectoralis major'], ['calf muscles', 'Triceps surae'],
]) {
  assert.ok(matchRecallAnswer(typed, answer));
  assert.ok(matchRecallAnswer('left ' + typed, 'Left ' + answer));
  assert.ok(!matchRecallAnswer(typed, 'Left ' + answer));
  assert.ok(!matchRecallAnswer('left ' + typed, 'Right ' + answer));
}
assert.ok(!matchRecallAnswer('biceps', 'Biceps femoris'));
assert.ok(!matchRecallAnswer('delts', 'Acromial part of right deltoid'));
assert.ok(!matchRecallAnswer('calf muscles', 'Soleus'));
const question = (id, answer) => PRACTICALS.find((lab) => lab.id === id).questions.find((q) => q.answer === answer);
assert.doesNotMatch(question('male-lung-lobes', 'Right middle lobe segments').prompt, /right middle lobe/i);
const backGroup = question('back-muscles-spinal-cord', 'Right erector spinae');
assert.doesNotMatch(backGroup.prompt, /erector spinae/i);
assert.match(recallPrompt(backGroup), /longitudinal columns/i);
assert.match(recallPrompt(question('back-muscles-spinal-cord', 'Right trapezius')), /CN XI/i);
console.log(`Validated ${spotters.length} spotters in ${PRACTICALS.length} labs, including source-name aliases and within-lab answer separation.`);
