import type { Practical } from '../practicals.ts';
import { spoken } from './spoken.ts';

// Undergraduate part 3. These labs have no preclinical version, so they bring
// their own model parts, cover pictures and review links.
const fj = (...ids: number[]) => ids.map((id) => 'FJ' + id);
const range = (a: number, b: number) => fj(...Array.from({ length: b - a + 1 }, (_, i) => a + i));
const openstax = 'https://openstax.org/books/anatomy-and-physiology-2e/pages/';

const frontal = 'FJ3200', occipital = 'FJ3309', sphenoid = 'FJ3394', mandible = 'FJ3289', atlas = 'FJ3176';
const parietal = fj(3380, 3274), temporal = fj(3386, 3281), zygomatic = fj(3392, 3287), maxilla = fj(3375, 3269), nasal = fj(3378, 3272);
const skullParts = [frontal, occipital, sphenoid, mandible, atlas, ...parietal, ...temporal, ...zygomatic, ...maxilla, ...nasal,
  ...fj(3199, 3371, 3265, 3379, 3273, 3395, 3369, 3263), ...range(1254, 1281)];

export const skull: Practical = {
  id: 'ug-skull', blockId: 'ug-skull',
  title: 'The bones of the skull',
  region: 'Head and neck', minutes: 10, sex: 'male',
  summary: 'Put the main bones of the head in place, from the forehead to the jaw, and find the weak spot at the temple.',
  objectives: [
    'Find the main bones that surround the brain.',
    'Find the bones of the cheek, upper jaw and lower jaw.',
    'Explain why a blow to the temple can be serious.',
  ],
  notes: [
    { ids: [frontal], name: 'Frontal bone', facts: [['Forms', 'The forehead and the roof of each eye socket.']] },
    { ids: parietal, name: 'Parietal bone', facts: [['Forms', 'The top and side of the skull.']] },
    { ids: [occipital], name: 'Occipital bone', facts: [['Opening', 'The foramen magnum, where the spinal cord begins.']] },
    { ids: temporal, name: 'Temporal bone', facts: [['Contains', 'The middle and inner ear.']] },
    { ids: [sphenoid], name: 'Sphenoid bone', facts: [['Position', 'Runs across the skull behind the eyes. A small part shows at each temple.']] },
    { ids: zygomatic, name: 'Zygomatic bone', facts: [['Common name', 'Cheekbone.']] },
    { ids: maxilla, name: 'Maxilla', facts: [['Holds', 'The upper teeth.']] },
    { ids: [mandible], name: 'Mandible', facts: [['Joint', 'Meets the temporal bone in front of each ear.']] },
  ],
  names: [
    { ids: [frontal], name: 'Frontal bone', aliases: ['Frontal'], step: 1, hint: 'Find the bone of the forehead.', fact: 'The frontal bone also forms the roof of each eye socket.' },
    { ids: [occipital], name: 'Occipital bone', aliases: ['Occipital'], step: 2, hint: 'Find the bone at the back of the head.', fact: 'The spinal cord passes through an opening in the occipital bone.' },
    { ids: [temporal[0]], name: 'Temporal bone', aliases: ['Right temporal bone', 'Temporal'], step: 3, hint: 'Find the bone around the ear.', fact: 'The temporal bone holds the parts of the ear used for hearing and balance.' },
    { ids: [mandible], name: 'Mandible', aliases: ['Lower jaw', 'Jawbone', 'Jaw'], step: 5, hint: 'Find the bone that moves when you chew.', fact: 'The mandible holds the lower teeth.' },
  ],
  steps: [
    {
      title: 'Start at the forehead', short: 'Front', only: skullParts, highlight: [frontal], angle: 20,
      ...spoken(
        { text: 'The skull is made of many bones fitted together. This one, the frontal bone, forms your forehead and the roof of each eye socket.', labels: [[frontal, 'Frontal bone']] },
        { text: 'Most skull bones meet at tight seams called sutures. In adults, these seams barely move.', labels: [[frontal, 'Frontal bone'], [parietal[1], 'Parietal bone']], highlight: [frontal, ...parietal] },
      ),
      cue: 'Turn the skull and look for the edge where the frontal bone meets the next bone back.',
    },
    {
      title: 'Go over the top to the back', short: 'Top and back', only: skullParts, highlight: [...parietal, occipital], target: 'Parietal and occipital bones', angle: 145,
      ...spoken(
        { text: 'Two parietal bones, right and left, form the top and sides. The occipital bone forms the back and part of the base.', labels: [[parietal[1], 'Parietal bone'], [occipital, 'Occipital bone']] },
        { text: 'The occipital bone has a large opening, the foramen magnum, where the brain meets the spinal cord. The first neck vertebra, the atlas, sits just below it.', labels: [[occipital, 'Occipital bone'], [atlas, 'Atlas']], highlight: [occipital, atlas] },
      ),
      cue: 'Feel the bump low on the back of your own head. It belongs to the occipital bone.',
    },
    {
      title: 'Find the weak spot', short: 'Temple', only: skullParts, highlight: [temporal[0]], angle: -75,
      ...spoken(
        { text: 'The temporal bone surrounds the ear. Inside it are the small parts you use for hearing and balance.', labels: [[temporal[0], 'Temporal bone']] },
        { text: 'Just in front is the temple. Four bones meet there: frontal, parietal, temporal and sphenoid. The skull is thin at this spot.', labels: [[temporal[0], 'Temporal bone'], [sphenoid, 'Sphenoid bone']], highlight: [frontal, parietal[0], temporal[0], sphenoid] },
        { text: 'An artery runs just inside. A hard blow here can tear it and cause bleeding inside the skull.', labels: [[sphenoid, 'Sphenoid bone']], highlight: [sphenoid] },
      ),
      cue: 'Touch your own temple, then find the place on the model where the four bones come together.',
    },
    {
      title: 'Build the face', short: 'Face', only: skullParts, highlight: [...zygomatic, ...maxilla], target: 'Cheekbones and upper jaw', angle: -20,
      ...spoken(
        { text: 'The zygomatic bone is your cheekbone. The maxilla holds the upper teeth and forms much of the middle of the face.', labels: [[zygomatic[0], 'Zygomatic bone'], [maxilla[0], 'Maxilla']] },
        { text: 'Two small nasal bones form the bridge of the nose. The rest of the outer nose is mostly cartilage, so a skull has only an opening there.', labels: [[nasal[0], 'Nasal bone']], highlight: nasal },
      ),
      cue: 'Pinch the bridge of your nose, then the tip. Feel where bone gives way to cartilage.',
    },
    {
      title: 'Move the jaw', short: 'Jaw', only: skullParts, highlight: [mandible], angle: -50,
      ...spoken(
        { text: 'The mandible, or lower jaw, holds the lower teeth. It is the only large bone of the skull that moves freely.', labels: [[mandible, 'Mandible']] },
        { text: 'It meets the temporal bone just in front of the ear. Rest a finger there and open your mouth to feel the joint move.', labels: [[mandible, 'Mandible'], [temporal[0], 'Temporal bone']], highlight: [mandible, temporal[0]] },
      ),
      cue: 'Trace the jaw from the chin back to the joint in front of the ear.',
    },
  ],
  questions: [
    { prompt: 'Select the bone with the large opening where the brain meets the spinal cord.', only: skullParts, correctIds: [occipital], answer: 'Occipital bone', angle: 180, explanation: 'The occipital bone forms the back and part of the base of the skull. Its opening is the foramen magnum.' },
    { prompt: 'Select the bone of the skull that moves when you chew.', only: skullParts, correctIds: [mandible], answer: 'Mandible', angle: -50, explanation: 'The mandible is the lower jaw. It moves at the joint in front of each ear.' },
    { prompt: 'A ball hits someone hard on the temple. Why can this be serious?', only: skullParts, options: ['The brain is not covered by bone there', 'The bone is thin, and an artery runs just inside it', 'The spinal cord leaves the skull there', 'The jaw joint protects the brain there'], correctIndex: 1, answer: 'The bone is thin, and an artery runs just inside it', angle: -75, explanation: 'Four bones meet at the temple, where the skull is thin. A break there can tear the artery and cause bleeding inside the skull.' },
    { prompt: 'Select the right cheekbone.', only: skullParts, correctIds: [zygomatic[0]], answer: 'Right zygomatic bone', angle: -20, explanation: 'The zygomatic bone is the cheekbone. The patient’s right is on your left when the skull faces you.' },
    { prompt: 'Why does a skull have an opening where the nose should be?', only: skullParts, options: ['The nose belongs to the lower jaw', 'The nasal bones lie deep inside the skull', 'The nose has no support of its own', 'Most of the outer nose is cartilage, not bone'], correctIndex: 3, answer: 'Most of the outer nose is cartilage, not bone', angle: 0, explanation: 'Only the bridge of the nose is bone. The cartilage below it is not part of the skull.' },
  ],
  sources: [{ title: 'OpenStax · The skull', url: openstax + '7-2-the-skull' }],
};

const tongue = 'FJ2761', esophagus = 'FJ2563', stomach = 'FJ2564', duodenum = 'FJ2573', gallbladder = 'FJ2817', pancreas = 'FJ2629';
const ascending = 'FJ2566', transverse = 'FJ2572', descending = 'FJ2567', rectum = 'FJ2571', appendix = 'FJ2565';
const liver = fj(1858, 2409, 2816, 2818, 2819, 2820, 2821, 2822, 2823, 2824);
const jejunum = [...range(2606, 2628)];
const ileum = [...range(2574, 2598), ...range(2600, 2605)];
const colon = [ascending, transverse, descending];
const throat = fj(2747, 2759, 2754, 2742, 2740, 2752);
const gut = [tongue, mandible, ...throat, esophagus, stomach, duodenum, ...jejunum, ...ileum, ...colon, rectum, appendix];
const upperGut = [esophagus, stomach, duodenum, pancreas, ...colon, ...jejunum];
const juices = [duodenum, pancreas, gallbladder, ...liver, 'FJ3079', 'FJ3096', 'FJ3123'];
const lowerGut = [...jejunum, ...ileum, ...colon, rectum, appendix];

export const digestiveTour: Practical = {
  id: 'ug-digestive-tour', blockId: 'ug-digestive-tour',
  title: 'Follow a meal',
  region: 'Abdomen', minutes: 10, sex: 'male',
  summary: 'Follow one meal from the first bite to the end, and see what each stop does to it.',
  objectives: [
    'Put the parts of the digestive tract in order.',
    'Say what the stomach, small intestine and large intestine each do.',
    'Explain how the liver and pancreas help without food passing through them.',
  ],
  notes: [
    { ids: [esophagus], name: 'Esophagus', facts: [['Course', 'Runs behind the windpipe and the heart.']] },
    { ids: [stomach], name: 'Stomach', facts: [['Position', 'Upper left side of the abdomen, under the diaphragm.']] },
    { ids: [duodenum], name: 'Duodenum', facts: [['Shape', 'A C-shaped curve around the head of the pancreas.']] },
    { ids: [gallbladder], name: 'Gallbladder', facts: [['Stores', 'Bile made by the liver.']] },
    { ids: [pancreas], name: 'Pancreas', facts: [['Makes', 'Digestive juice, and hormones such as insulin.']] },
    { ids: [ascending], name: 'Ascending colon', facts: [['On this model', 'Includes the pouch where it begins, the cecum.']] },
    { ids: [descending], name: 'Descending colon', facts: [['On this model', 'Includes the S-shaped end, the sigmoid colon.']] },
    { ids: [appendix], name: 'Appendix', facts: [['Attached to', 'The cecum, the start of the large intestine.']] },
  ],
  names: [
    { ids: [stomach], name: 'Stomach', step: 2, hint: 'Find the organ that mixes food with acid.', fact: 'The stomach releases food into the small intestine a little at a time.' },
    { ids: [duodenum], name: 'Duodenum', step: 3, hint: 'Find the C-shaped first part of the small intestine.', fact: 'Bile and pancreatic juice empty into the duodenum.' },
    { ids: [gallbladder], name: 'Gallbladder', aliases: ['Gall bladder'], step: 3, hint: 'Find the small sac tucked under the liver.', fact: 'The gallbladder stores bile until you eat.' },
    { ids: [transverse], name: 'Transverse colon', step: 5, hint: 'Find the part of the large intestine that crosses the belly.', fact: 'The transverse colon runs from the right side to the left.' },
  ],
  steps: [
    {
      title: 'Swallow it', short: 'Swallow', only: gut, focus: [mandible, tongue, ...throat, esophagus, stomach], highlight: [esophagus], angle: 25,
      ...spoken(
        { text: 'You chew, and the tongue pushes the food back. A swallow sends it through the throat and into the esophagus, a tube that leads to the stomach.', labels: [[tongue, 'Tongue'], [esophagus, 'Esophagus']] },
        { text: 'Muscle in the wall squeezes the food along. That is why you can swallow even when you are lying down.', labels: [[esophagus, 'Esophagus']] },
      ),
      cue: 'Trace the tube from the throat, through the chest, to the stomach.',
    },
    {
      title: 'Churn it', short: 'Stomach', only: upperGut, focus: [stomach, duodenum], highlight: [stomach], angle: 0,
      ...spoken(
        { text: 'The stomach holds the meal, churns it and mixes it with acid. Solid food turns into a thick liquid.', labels: [[stomach, 'Stomach']] },
        { text: 'A ring of muscle guards the way out. It lets a little at a time into the duodenum, the first part of the small intestine.', labels: [[stomach, 'Stomach'], [duodenum, 'Duodenum']], highlight: [stomach, duodenum] },
      ),
      cue: 'Find where the stomach narrows and becomes the duodenum.',
    },
    {
      title: 'Add the juices', short: 'Juices', only: juices, highlight: [duodenum], angle: 0,
      ...spoken(
        { text: 'The stomach is hidden here. The duodenum curves like a C around one end of the pancreas.', labels: [[duodenum, 'Duodenum'], [pancreas, 'Pancreas']] },
        { text: 'The liver makes bile, which helps break up fat. The gallbladder stores it until you eat.', labels: [[liver[7], 'Liver'], [gallbladder, 'Gallbladder']], highlight: [...liver, gallbladder] },
        { text: 'The pancreas makes juice that digests food. Bile and this juice flow into the duodenum. The food never enters the liver or pancreas.', labels: [[pancreas, 'Pancreas'], [duodenum, 'Duodenum']], highlight: [pancreas, duodenum] },
      ),
      cue: 'Look from below and behind to see how close the gallbladder is to the duodenum.',
    },
    {
      title: 'Take in the nutrients', short: 'Small intestine', only: lowerGut, highlight: [...jejunum, ...ileum], target: 'Jejunum and ileum', angle: 0,
      ...spoken(
        { text: 'Next come the jejunum and the ileum, coiled in the middle of the belly. Together they are several meters long.', labels: [['FJ2610', 'Jejunum'], ['FJ2592', 'Ileum']] },
        { text: 'Most nutrients pass into the blood here. The lining is folded over and over, which gives it a huge surface.', labels: [['FJ2610', 'Jejunum']] },
      ),
      cue: 'Notice how the large intestine frames these coils on three sides.',
    },
    {
      title: 'Save the water', short: 'Large intestine', only: lowerGut, highlight: colon, target: 'Large intestine', angle: 0,
      ...spoken(
        { text: 'What is left enters the large intestine. It goes up the right side, across, and down the left.', labels: [[ascending, 'Ascending colon'], [transverse, 'Transverse colon'], [descending, 'Descending colon']] },
        { text: 'Water is taken back into the body, so the waste becomes solid. It waits in the rectum until you go to the bathroom.', labels: [[rectum, 'Rectum']], highlight: [rectum] },
        { text: 'Seen from behind, a thin tube hangs near the start of the large intestine. This is the appendix. If it becomes inflamed, that is appendicitis.', labels: [[appendix, 'Appendix'], [ascending, 'Ascending colon']], highlight: [appendix], angle: 180 },
      ),
      cue: 'Trace the frame on your own belly: up the right side, across, and down the left.',
    },
  ],
  questions: [
    { prompt: 'Select the organ that churns food and mixes it with acid.', only: upperGut, focus: [stomach, duodenum], correctIds: [stomach], answer: 'Stomach', angle: 0, explanation: 'The stomach turns the meal into a thick liquid before passing it on a little at a time.' },
    { prompt: 'A swallowed pill has just left the stomach. Where is it now?', only: gut, options: ['Ileum', 'Transverse colon', 'Duodenum', 'Liver'], correctIndex: 2, answer: 'Duodenum', angle: 0, explanation: 'The duodenum is the first part of the small intestine. The jejunum and ileum come after it.' },
    { prompt: 'A gallstone blocks the flow of bile. Which part of a meal becomes harder to digest?', only: juices, options: ['Fat', 'Starch', 'Sugar', 'Salt'], correctIndex: 0, answer: 'Fat', angle: 0, explanation: 'Bile helps break fat into tiny drops so that it can be digested.' },
    { prompt: 'A patient has lost a large part of the jejunum and ileum. What would you worry about most?', only: lowerGut, options: ['Making too little bile', 'Taking in too few nutrients', 'Trouble swallowing', 'Too much stomach acid'], correctIndex: 1, answer: 'Taking in too few nutrients', angle: 0, explanation: 'Most nutrients pass into the blood through the long, folded lining of the small intestine.' },
    { prompt: 'Select the part of the large intestine that crosses the belly from right to left.', only: lowerGut, correctIds: [transverse], answer: 'Transverse colon', angle: 0, explanation: 'The transverse colon joins the ascending colon on the right to the descending colon on the left.' },
  ],
  sources: [
    { title: 'OpenStax · Overview of the digestive system', url: openstax + '23-1-overview-of-the-digestive-system' },
    { title: 'OpenStax · The small and large intestines', url: openstax + '23-5-the-small-and-large-intestines' },
  ],
};

// Gyri grouped by lobe. The model has no single mesh for the frontal, parietal or temporal lobes.
const frontalLobe = fj(1833, 1834, 1787, 1788, 1744, 1745, 1793, 1794);
const precentral = fj(1800, 1801), postcentral = fj(1797, 1798);
const parietalLobe = fj(1835, 1836, 1841, 1842, 1732, 1733);
const temporalLobe = fj(1837, 1838, 1839, 1840, 1789, 1790, 1746, 1747);
const occipitalLobe = fj(1791, 1792), cerebellum = fj(1781, 1830);
const midbrain = fj(1770, 1817, 1774, 1821), pons = fj(1775, 1822), medulla = fj(1769, 1831);
const underside = fj(1783, 1784, 1785, 1786);
const wholeBrain = [...frontalLobe, ...precentral, ...postcentral, ...parietalLobe, ...temporalLobe, ...occipitalLobe, ...underside, ...cerebellum, ...midbrain, ...pons, ...medulla];
const halfBrain = [...fj(1834, 1788, 1745, 1794, 1801, 1798, 1836, 1842, 1733, 1838, 1840, 1790, 1747, 1792, 1784, 1786, 1740, 1806, 1827), 'FJ1742',
  ...cerebellum, ...midbrain, ...pons, ...medulla];

export const brainRegions: Practical = {
  id: 'ug-brain-regions', blockId: 'ug-brain-regions',
  title: 'A map of the brain',
  region: 'Head and neck', minutes: 10, sex: 'male',
  summary: 'Find the main parts of the brain, match each one to what it does, and predict what happens when one is damaged.',
  objectives: [
    'Find the four main lobes, the cerebellum and the brainstem.',
    'Match vision, touch, movement and balance to a part of the brain.',
    'Explain why a stroke on one side weakens the other side of the body.',
  ],
  notes: [
    { ids: precentral, name: 'Precentral gyrus', facts: [['Lobe', 'Frontal.'], ['Role', 'Sends movement commands to the opposite side of the body.']] },
    { ids: postcentral, name: 'Postcentral gyrus', facts: [['Lobe', 'Parietal.'], ['Role', 'Receives touch from the opposite side of the body.']] },
    { ids: occipitalLobe, name: 'Occipital lobe', facts: [['Role', 'Vision.']] },
    { ids: cerebellum, name: 'Cerebellum', facts: [['Name', 'Latin for “little brain.”']] },
    { ids: pons, name: 'Pons', facts: [['Position', 'Between the midbrain and the medulla, in front of the cerebellum.']] },
    { ids: medulla, name: 'Medulla', facts: [['Position', 'The lowest part of the brainstem. It continues as the spinal cord.']] },
  ],
  names: [
    { ids: precentral, name: 'Precentral gyrus', aliases: ['Motor cortex', 'Primary motor cortex'], step: 2, hint: 'Find the ridge that sends commands to your muscles.', fact: 'It mostly controls the opposite side of the body.' },
    { ids: occipitalLobe, name: 'Occipital lobe', aliases: ['Occipital'], step: 3, hint: 'Find the lobe at the back that handles vision.', fact: 'The occipital lobe handles vision.' },
    { ids: cerebellum, name: 'Cerebellum', step: 4, hint: 'Find the part tucked under the back of the brain.', fact: 'The cerebellum keeps movement smooth.' },
    { ids: pons, name: 'Pons', step: 5, hint: 'Find the bulge in the middle of the brainstem.', fact: 'The pons lies between the midbrain and the medulla.' },
  ],
  steps: [
    {
      title: 'Split it into lobes', short: 'Lobes', only: wholeBrain, highlight: frontalLobe, target: 'Frontal lobe', angle: 80,
      ...spoken(
        { text: 'The large, wrinkled part is the cerebrum. Each half has four main lobes. The frontal lobe, at the front, helps you plan and make decisions.', labels: [['FJ1787', 'Frontal lobe']] },
        { text: 'The parietal lobe is behind it, near the top. The temporal lobe runs along the side, and the occipital lobe is at the back.', labels: [['FJ1841', 'Parietal lobe'], ['FJ1789', 'Temporal lobe'], ['FJ1791', 'Occipital lobe']], highlight: [...parietalLobe, ...postcentral, ...temporalLobe, ...occipitalLobe] },
      ),
      cue: 'Turn the brain around and find the same four lobes on the other side.',
    },
    {
      title: 'Move and feel', short: 'Motor', only: wholeBrain, highlight: precentral, target: 'Precentral gyrus', angle: 80,
      ...spoken(
        { text: 'This ridge at the back of the frontal lobe sends commands to your muscles. It is the precentral gyrus, or motor cortex.', labels: [['FJ1800', 'Precentral gyrus']] },
        { text: 'The ridge right behind it is the postcentral gyrus. It receives touch from your skin.', labels: [['FJ1797', 'Postcentral gyrus']], highlight: postcentral },
        { text: 'Each side of the brain mostly handles the opposite side of the body. A stroke on the left can weaken the right arm.', labels: [['FJ1800', 'Precentral gyrus'], ['FJ1797', 'Postcentral gyrus']], highlight: [...precentral, ...postcentral] },
      ),
      cue: 'Raise your right hand. Then find the side of the brain that sent the command.',
    },
    {
      title: 'See, hear and remember', short: 'Senses', only: wholeBrain, highlight: occipitalLobe, target: 'Occipital lobe', angle: 110,
      ...spoken(
        { text: 'The occipital lobe handles vision. It is at the back of the head, on the far side from your eyes.', labels: [['FJ1791', 'Occipital lobe']] },
        { text: 'The temporal lobe, near your ear, handles hearing. It also helps you understand words.', labels: [['FJ1789', 'Temporal lobe']], highlight: temporalLobe },
        { text: 'Hidden deep inside the temporal lobe is the hippocampus. You need it to make new memories.', labels: [['FJ1789', 'Temporal lobe']], highlight: temporalLobe },
      ),
      cue: 'Point to the back of your head, then to the spot just above your ear. Name what each one does.',
    },
    {
      title: 'Find the little brain', short: 'Cerebellum', only: wholeBrain, highlight: cerebellum, target: 'Cerebellum', angle: 130,
      ...spoken(
        { text: 'The cerebellum is tucked under the back of the brain. It keeps your movements smooth and helps you balance.', labels: [['FJ1781', 'Cerebellum']] },
        { text: 'It does not start a movement. It corrects it along the way. If it is damaged, strength is normal but reaching and walking are unsteady.', labels: [['FJ1781', 'Cerebellum']] },
      ),
      cue: 'Close your eyes and touch your nose. Your cerebellum just helped you land in the right place.',
    },
    {
      title: 'Reach the brainstem', short: 'Brainstem', only: halfBrain, highlight: [...midbrain, ...pons, ...medulla], target: 'Brainstem', angle: 90,
      ...spoken(
        { text: 'The left half of the cerebrum is hidden here. The brainstem joins the brain to the spinal cord. Its parts are the midbrain, pons and medulla.', labels: [['FJ1770', 'Midbrain'], ['FJ1775', 'Pons'], ['FJ1769', 'Medulla']] },
        { text: 'The medulla helps control breathing and heartbeat. That is why even a small injury here can be deadly.', labels: [['FJ1769', 'Medulla']], highlight: medulla },
      ),
      cue: 'Trace the brainstem from top to bottom and name its three parts.',
    },
  ],
  questions: [
    { prompt: 'Select the lobe of the brain that handles vision.', only: wholeBrain, correctIds: occipitalLobe, answer: 'Occipital lobe', angle: 110, explanation: 'The occipital lobe is at the back of the head. Signals from the eyes travel all the way there.' },
    { prompt: 'A stroke damages the motor cortex on the left side. What would you expect to see?', only: wholeBrain, options: ['Weakness on the left side of the body', 'Trouble hearing in both ears', 'Weakness on the right side of the body', 'Normal strength with shaky movements'], correctIndex: 2, answer: 'Weakness on the right side of the body', angle: 80, explanation: 'Each side of the motor cortex mostly controls the opposite side of the body.' },
    { prompt: 'After an illness, someone can talk about childhood but cannot remember meeting you an hour ago. Which part may be damaged?', only: wholeBrain, options: ['Hippocampus', 'Cerebellum', 'Medulla', 'Postcentral gyrus'], correctIndex: 0, answer: 'Hippocampus', angle: 80, explanation: 'The hippocampus, deep in the temporal lobe, helps make new memories. Older ones can survive without it.' },
    { prompt: 'Someone has normal strength, but the hand shakes and misses the cup. Select the part most likely damaged.', only: wholeBrain, correctIds: cerebellum, answer: 'Cerebellum', angle: 130, explanation: 'The cerebellum corrects a movement while it happens. Without it, movements are strong but unsteady.' },
    { prompt: 'Why can a small injury to the medulla be deadly?', only: halfBrain, options: ['It is the largest part of the brain', 'It stores all your memories', 'It handles vision', 'It helps control breathing and heartbeat'], correctIndex: 3, answer: 'It helps control breathing and heartbeat', angle: 90, explanation: 'The medulla is small, but breathing and heartbeat depend on it.' },
  ],
  sources: [{ title: 'OpenStax · The central nervous system', url: openstax + '13-2-the-central-nervous-system' }],
};
