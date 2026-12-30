import { ribs, spine, sternum } from './basics.ts';
import { choose, fj, lab, openstax, tap, type Box } from './lab-kit.ts';
import { spoken } from './spoken.ts';

// The stomach is one surface in this model, so points on it mark its parts.
const stomach = 'FJ2564', esophagus = 'FJ2563', duodenum = 'FJ2573', spleen = 'FJ2561', diaphragm = 'FJ3131', pancreas = 'FJ2629';
const greater = 'ZA:abd-greater-omentum', lesser = 'ZA:abd-lesser-omentum';
const vagus = ['ZA:vagus-l', 'ZA:vagus-r'], celiac = fj(3421), arteries = fj(3499, 3594, 3501, 3596);
const cardia = '@0.018,1.205,0.042', fundus = '@0.06,1.226,0.058', body = '@0.055,1.175,0.092', pylorus = '@-0.02,1.14,0.068';
const inner = '@0.014,1.176,0.062', outer = '@0.1,1.165,0.05';
const tubes = [esophagus, stomach, duodenum];
const close: Box = [[-0.07, 1.06, -0.04], [0.12, 1.26, 0.1]], wide: Box = [[-0.13, 0.98, -0.1], [0.13, 1.32, 0.12]];

export const stomachTour = lab('ug-stomach', {
  title: 'The stomach, part by part', region: 'Abdomen', minutes: 9,
  summary: 'Find the parts of the stomach, then see how it churns a meal, guards its exits and avoids digesting itself.',
  objectives: [
    'Name the four main parts of the stomach.',
    'Say what the stomach does to food, and how it protects itself.',
    'Explain what the sphincters at each end do.',
  ],
  notes: [
    { ids: [stomach], name: 'Stomach', facts: [['Position', 'Upper left of the belly, mostly under the ribs.'], ['Empties in', 'About two to four hours after a meal.']] },
    { ids: [esophagus], name: 'Esophagus', facts: [['Meets the stomach at', 'The cardia, just below the diaphragm.']] },
    { ids: [duodenum], name: 'Duodenum', facts: [['Is', 'The first part of the small intestine.'], ['Receives', 'Chyme, a little at a time.']] },
    { ids: [greater], name: 'Greater omentum', facts: [['Hangs from', 'The greater curvature.'], ['Stores', 'Fat.']] },
    { ids: [lesser], name: 'Lesser omentum', facts: [['Joins', 'The lesser curvature to the liver.']] },
    { ids: vagus, name: 'Vagus nerve', facts: [['Number', 'Cranial nerve X.'], ['In the stomach', 'Raises acid and churning.']] },
    { ids: celiac, name: 'Celiac trunk', facts: [['Branch of', 'The abdominal aorta.'], ['Supplies', 'The stomach, liver and spleen.']] },
  ],
  names: [
    { ids: [stomach], name: 'Fundus', aliases: ['Gastric fundus', 'Fundus of the stomach'], step: 2, prompt: 'Which part of the stomach is this?', at: fundus, hint: 'It is the dome that rises above the opening of the esophagus.', fact: 'Swallowed air collects in the fundus when you stand.' },
    { ids: [stomach], name: 'Body', aliases: ['Gastric body', 'Body of the stomach', 'Stomach body'], step: 2, prompt: 'Which part of the stomach is this?', at: body, hint: 'It is the large middle part.', fact: 'The body is the largest part. Most of the churning happens here and below.' },
    { ids: [stomach], name: 'Pylorus', aliases: ['Pyloric part'], step: 2, prompt: 'Which part of the stomach is this?', at: pylorus, hint: 'It narrows toward the small intestine.', fact: 'The pylorus ends in a ring of muscle that lets food out slowly.' },
    { ids: [greater], name: 'Greater omentum', aliases: ['Omentum'], step: 3, hint: 'Find the apron that hangs from the outer curve.', fact: 'It hangs from the greater curvature and covers the intestines.' },
  ],
  steps: [
    { title: 'Find it under the ribs', short: 'Place', only: [stomach, diaphragm, ...ribs, ...sternum, ...spine], focusBounds: wide, highlight: [stomach], angle: 12, ...spoken(
      { text: 'The stomach sits higher than most people think. It lies in the upper left of the belly, mostly under the ribs.', labels: [[stomach, 'Stomach']] },
      { text: 'The diaphragm forms its roof. An empty stomach is small, but it can stretch to hold a large meal.', labels: [[diaphragm, 'Diaphragm'], [stomach, 'Stomach']] },
    ), cue: 'Put your hand on your left side, over your lowest ribs. Your stomach is under it, not behind your belly button.' },
    { title: 'Name the four parts', short: 'Parts', only: tubes, focusBounds: close, highlight: [stomach], angle: 0, ...spoken(
      { text: 'Food enters at the cardia, a small area around the opening of the esophagus.', labels: [[cardia, 'Cardia'], [esophagus, 'Esophagus']] },
      { text: 'The fundus is the dome that rises above that opening. Below it, the body is the largest part.', labels: [[fundus, 'Fundus'], [body, 'Body']] },
      { text: 'The stomach then narrows into the pylorus, which leads to the duodenum. The name means gatekeeper.', labels: [[pylorus, 'Pylorus'], [duodenum, 'Duodenum']] },
    ), cue: 'Trace the path of a bite: cardia, body, pylorus. The fundus lies above the way in.' },
    { title: 'Follow the two curves', short: 'Curves', only: [...tubes, greater, lesser], focusBounds: [[-0.12, 0.9, -0.04], [0.12, 1.26, 0.1]], highlight: [stomach], angle: 0, ...spoken(
      { text: 'The outer edge is long, and the inner edge is short. They are called the greater and lesser curvatures.', labels: [[outer, 'Greater curvature'], [inner, 'Lesser curvature']] },
      { text: 'From the greater curvature hangs the greater omentum, a fatty apron that covers the intestines.', labels: [[greater, 'Greater omentum']], highlight: [greater] },
      { text: 'The lesser omentum joins the lesser curvature to the liver, which is hidden here.', labels: [[lesser, 'Lesser omentum']], highlight: [lesser] },
    ), cue: 'Draw a letter J. The long outer side is the greater curvature, and the short inner side is the lesser.' },
    { title: 'Churn and dissolve', short: 'Mixing', only: tubes, focusBounds: close, highlight: [stomach], angle: 20, ...spoken(
      { text: 'Most of the gut has two layers of smooth muscle. The stomach has a third, so it can twist and squeeze food as well as push it.', labels: [[body, 'Body']] },
      { text: 'Glands in the lining release acid and pepsinogen. The acid turns pepsinogen into pepsin, which breaks down protein. The meal becomes a thick liquid, chyme.', labels: [[body, 'Body']] },
      { text: 'Acid that strong could burn the stomach itself. A layer of mucus covers the lining, and new cells replace the old ones every few days.', labels: [[stomach, 'Stomach']] },
    ), cue: 'Listen to someone’s belly after a meal. Much of the gurgling is gas and liquid being squeezed along.' },
    { title: 'Guard both ends', short: 'Gates', only: tubes, focusBounds: close, highlight: [duodenum], angle: 0, ...spoken(
      { text: 'At the way out, a thick ring of muscle opens a little at a time. This is the pyloric sphincter.', labels: [[pylorus, 'Pyloric sphincter'], [duodenum, 'Duodenum']] },
      { text: 'Only a few milliliters pass with each squeeze, so the intestine has time to work. A meal takes about two to four hours to leave.', labels: [[pylorus, 'Pyloric sphincter'], [duodenum, 'Duodenum']] },
      { text: 'The way in is guarded by the lower esophageal sphincter. If it lets acid leak back up, you may feel heartburn.', labels: [[cardia, 'Lower esophageal sphincter'], [esophagus, 'Esophagus']], highlight: [esophagus] },
    ), cue: 'Heartburn does not come from the heart. You feel it there because the esophagus runs just behind it. A heart attack can feel similar, so new or crushing chest pain is an emergency.' },
    { title: 'Blood and nerves', short: 'Supply', only: [stomach, spleen, ...celiac, ...arteries, ...vagus, ...spine], focusBounds: close, highlight: arteries, target: 'Arteries of the stomach', angle: 0, ...spoken(
      { text: 'Arteries run along both curves of the stomach. They all come, directly or not, from one short trunk of the aorta, the celiac trunk.', labels: [['FJ3499', 'Left gastric artery'], ['FJ3596', 'Right gastroepiploic artery']] },
      { text: 'The vagus nerves tell the stomach to churn and to make acid. The sight or smell of food is enough to start them.', labels: [['ZA:vagus-r', 'Vagus nerve']], highlight: vagus },
    ), cue: 'Think of biting into a lemon. Your mouth waters, and the vagus has already sent word to your stomach.' },
  ],
  questions: [
    choose('Someone swallows air and stands up. In which part of the stomach does the air collect?', ['Pylorus', 'Fundus', 'Body', 'Duodenum'], 1, 'Air rises to the highest part. The fundus is the dome above the opening of the esophagus.', { only: tubes, focusBounds: close }),
    tap('Select the fatty apron that hangs from the outer curve of the stomach.', [greater], 'Greater omentum', 'The greater omentum hangs from the greater curvature and covers the intestines.', { only: [...tubes, greater, lesser, spleen], focusBounds: [[-0.12, 0.9, -0.04], [0.12, 1.26, 0.1]] }),
    choose('Why does acid not burn the wall of a healthy stomach?', ['The acid is too weak', 'Food soaks up all of it', 'The acid is made in the intestine', 'A layer of mucus protects the lining'], 3, 'Mucus covers the lining, and worn cells are replaced every few days. When that defense fails, an ulcer can form.', { only: tubes, focusBounds: close }),
    choose('A baby’s pyloric sphincter is too thick to open. What happens after feeding?', ['Milk stays in the stomach and is thrown up', 'Milk goes into the airway', 'Milk rushes into the intestine', 'The stomach stops making acid'], 0, 'The pylorus is the only way out toward the intestine. If it stays shut, the milk comes back up. This is pyloric stenosis.', { only: tubes, focusBounds: close }),
    tap('Select the first part of the intestine, which receives food from the pylorus.', [duodenum], 'Duodenum', 'The duodenum curves around the head of the pancreas. The pylorus feeds it a little at a time.', { only: [...tubes, pancreas, spleen], focusBounds: close }),
  ],
  sources: [openstax('The stomach', '23-4-the-stomach')],
});
