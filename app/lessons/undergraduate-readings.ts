// Short, plain readings for the undergraduate level. They cover the same blocks
// as course-content.ts and lead into the undergraduate labs. English only, like the labs.
export type Reading = { summary: string; systems: string[]; sections: { title: string; text: string }[] };

export const UNDERGRADUATE_READINGS: Record<string, Reading> = {
  foundations: {
    summary: 'Learn how to describe where things are, then meet the systems, the main spaces inside the body, and the bones, joints and muscles.',
    systems: ['Directions', 'Body cavities'],
    sections: [
      {
        title: 'Left means the patient’s left',
        text: 'Picture someone standing and facing you, arms at their sides, palms forward. This is the anatomical position, and every direction starts from it. Their right side is on your left. Anterior means toward the front of the body. Posterior means toward the back.',
      },
      {
        title: 'The trunk has two big spaces',
        text: 'The chest is the thoracic cavity. It holds the heart and lungs. Below it is the abdominopelvic cavity, which holds the stomach, liver, bowel and bladder. A dome of muscle called the diaphragm separates the two.',
      },
      {
        title: 'Between the lungs is the mediastinum',
        text: 'Each lung sits in its own sac, one on each side. The space between them is the mediastinum. The heart is there, and the esophagus, the tube to your stomach, runs down behind it.',
      },
      {
        title: 'Organs slide inside thin sacs',
        text: 'Push your fist into a soft balloon. One layer touches your fist and another faces out, with a thin space between them. The lungs and heart sit in sacs like this. A little fluid between the layers lets them slide as you breathe and as your heart beats.',
      },
    ],
  },
  back: {
    summary: 'See how the bones of the spine stack up, and where the nerves come out.',
    systems: ['Spine', 'Spinal cord'],
    sections: [
      {
        title: 'What a vertebra looks like',
        text: 'Each bone of the spine is a vertebra. The thick block in front, the body, carries weight. The arch behind it protects the spinal cord. The bumps you can feel down the middle of your back are the spinous processes.',
      },
      {
        title: 'Three regions to count',
        text: 'Most people have 7 vertebrae in the neck, 12 in the chest and 5 in the lower back. Their names are cervical, thoracic and lumbar. Ribs join the thoracic ones. The lumbar ones are the largest because they carry the most weight.',
      },
      {
        title: 'Nerves leave between the bones',
        text: 'Stack two vertebrae and a small opening appears on each side. A spinal nerve leaves through it. In most adults the cord itself ends near the top of the lower back, so the lowest nerves travel farther down inside the canal before they exit.',
      },
      {
        title: 'Why a disk can hurt a leg',
        text: 'A disk sits between the bodies of neighboring vertebrae. It has a soft center inside a tough ring. If the center pushes through the ring in the lower back, it can press on a nerve headed for the leg. The pain can show up in the leg even though the problem is in the back.',
      },
    ],
  },
  'upper-limb': {
    summary: 'Start at the shoulder, then follow the arm down to the hand.',
    systems: ['Bones and joints', 'Muscles', 'Nerves'],
    sections: [
      {
        title: 'The shoulder trades grip for reach',
        text: 'The top of the arm bone, the humerus, is round. It sits against a shallow socket on the shoulder blade, the scapula. The shallow socket lets your arm move in almost every direction. It also makes the joint easier to dislocate.',
      },
      {
        title: 'Four muscles keep it centered',
        text: 'The deltoid is the big muscle that lifts your arm. Under it are four smaller ones called the rotator cuff. They turn the arm in and out, and they hold the ball against the socket while the deltoid pulls.',
      },
      {
        title: 'One muscle bends, another straightens',
        text: 'At the elbow, the biceps and brachialis bend your arm and the triceps straightens it. The forearm follows a similar plan. Most muscles on the palm side bend the wrist and fingers. Most on the back straighten them.',
      },
      {
        title: 'Why typing can make fingers tingle',
        text: 'At the wrist, the median nerve shares a narrow tunnel with nine tendons. If the tunnel gets tight, the nerve is squeezed. The thumb, index and middle fingers can tingle. This is carpal tunnel syndrome.',
      },
    ],
  },
  'lower-limb': {
    summary: 'Follow your body weight from the hips to the ground.',
    systems: ['Bones and joints', 'Muscles', 'Nerves'],
    sections: [
      {
        title: 'The hip is built for weight',
        text: 'Your weight passes from the spine to the hip bones, then down the thigh bone, the femur. The top of the femur is a ball that sits in a deep socket. It is steadier than the shoulder but cannot move as far.',
      },
      {
        title: 'Standing on one leg takes work',
        text: 'Lift your left foot. Your left hip wants to drop because nothing is holding it up from below. Muscles on the outside of your right hip pull to keep you level. If they are weak, the left hip drops with each step on the right.',
      },
      {
        title: 'The thigh has three groups',
        text: 'The front group, the quadriceps, straightens the knee. The back group, the hamstrings, bends it. The inner group, the adductors, pulls the legs together. Each group has its own main nerve.',
      },
      {
        title: 'A nerve you can bump',
        text: 'The common fibular nerve wraps around the outside of the leg just below the knee, close to the skin. It serves the muscles that lift your foot. If it is injured there, the toes can drag when you walk. This is called foot drop.',
      },
    ],
  },
  thorax: {
    summary: 'Follow a breath into the lungs and a drop of blood through the heart.',
    systems: ['Breathing', 'Circulation'],
    sections: [
      {
        title: 'Air travels down a branching tree',
        text: 'Air goes down the windpipe, the trachea, which splits into two main bronchi. Each one keeps branching into smaller tubes. The smallest lead to tiny air sacs called alveoli, where oxygen moves into the blood.',
      },
      {
        title: 'The two lungs do not match',
        text: 'The right lung has three lobes and the left has two. The heart leans to the left, so the left lung has a little less room.',
      },
      {
        title: 'The heart is two pumps side by side',
        text: 'The right side sends blood to the lungs to pick up oxygen. The left side sends that blood to the rest of the body. On each side, blood enters an upper chamber, the atrium, and leaves from a lower one, the ventricle.',
      },
      {
        title: 'Valves keep blood moving one way',
        text: 'A valve closes behind each push so blood does not slip back. If the valve on the left between the atrium and ventricle gets too narrow, blood backs up toward the lungs. That is how a heart problem can leave someone short of breath.',
      },
    ],
  },
  abdomen: {
    summary: 'Find the main organs of the belly, then follow food, blood and urine.',
    systems: ['Digestion', 'Kidneys'],
    sections: [
      {
        title: 'Some organs hang, others stay put',
        text: 'A thin lining called the peritoneum covers much of the bowel. Most of the small intestine hangs from a fold of it and can shift around. The kidneys and most of the pancreas lie behind the lining, against the back wall.',
      },
      {
        title: 'The pancreas has two jobs',
        text: 'The pancreas lies behind the stomach, with its head tucked into the curve of the duodenum. It sends digestive juice into the bowel through a duct. It also releases hormones such as insulin into the blood.',
      },
      {
        title: 'Blood from the bowel visits the liver first',
        text: 'Blood leaving the bowel carries the nutrients you just absorbed. The portal vein takes it to the liver before it returns to the heart. The liver can store, change or break down what arrives.',
      },
      {
        title: 'Urine only goes one way',
        text: 'Urine drips from the inner part of the kidney into small cups called calyces. These join into a funnel, the renal pelvis, which drains into a long tube, the ureter, and then the bladder. If the way out is blocked, the parts above it swell.',
      },
    ],
  },
  pelvis: {
    summary: 'See how the bladder, bowel and reproductive organs fit into one small space.',
    systems: ['Bladder', 'Reproduction'],
    sections: [
      {
        title: 'A ring of bone with a muscular floor',
        text: 'The hip bones meet in front at the pubic symphysis and join the sacrum behind. Muscles stretch across the bottom like a sling. They hold the organs up and leave openings for the passages that lead out.',
      },
      {
        title: 'The bladder in front, the rectum behind',
        text: 'This order is the same in both sexes, so use it to find your way. In the female pelvis, the uterus sits between them. In the male pelvis, the prostate sits just below the bladder.',
      },
      {
        title: 'Where two paths meet',
        text: 'In the male pelvis, the urethra runs through the prostate. The ducts that carry semen open into it there, so urine and semen share the rest of the way out. If the prostate grows, it can squeeze the urethra and slow the stream.',
      },
      {
        title: 'The path of an egg',
        text: 'In the female pelvis, an ovary lies on each side of the uterus. An egg leaves the ovary and enters the uterine tube, which leads to the uterus.',
      },
    ],
  },
  'head-neck': {
    summary: 'Start with the bones of the head, then look at the voice box, the brain and the fluid around it.',
    systems: ['Skull', 'Airway', 'Brain'],
    sections: [
      {
        title: 'Most of the skull does not move',
        text: 'The skull is many bones locked together at seams called sutures. They form a hard case around the brain and the frame of the face. The lower jaw is the exception. It moves at a joint just in front of each ear.',
      },
      {
        title: 'Two tubes, one in front of the other',
        text: 'The windpipe runs down the front of the neck. The esophagus runs behind it. The voice box, the larynx, sits at the top of the windpipe. A flap called the epiglottis helps keep food out of the airway when you swallow.',
      },
      {
        title: 'How the voice works',
        text: 'Two vocal folds stretch across the larynx. They open wide when you breathe in. When you speak, they come together and air makes them vibrate. Stretching them tighter raises the pitch.',
      },
      {
        title: 'Each part of the brain has its jobs',
        text: 'The large, wrinkled part helps you think, move, feel and see. Behind and below it, the cerebellum keeps your movements smooth. The brainstem joins the brain to the spinal cord and helps control breathing and heartbeat.',
      },
      {
        title: 'The brain has fluid inside it',
        text: 'The brain has four connected spaces called ventricles. They hold cerebrospinal fluid, or CSF. The fluid flows from the two large ones into the third, down a narrow channel into the fourth, and then out around the brain and spinal cord.',
      },
      {
        title: 'What a blockage does',
        text: 'The channel between the third and fourth ventricles is very narrow. If it is blocked, fluid builds up behind it and the spaces above it swell. The part below stays about the same size.',
      },
    ],
  },
};
