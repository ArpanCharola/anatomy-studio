// The original right CT field ended before the elbow. Skin containment
// alone also missed overlapping finger chains that stopped inside the palm.
import assert from 'node:assert/strict';
import { Box3, Vector3 } from 'three';
import { crosses } from '../thorax-contact-tools.mjs';

export function validateFemaleArms(parts, xyz, buffers, close, population) {
  for (const [side, sign] of [['LEFT', 1], ['RIGHT', -1]]) {
    const id = name => 'BH:' + name + '_' + side;
    for (const name of ['HUMERUS', 'ULNA', 'RADIUS']) {
      const part = parts.get(id(name));
      assert.equal(part.fittedSource?.includes('mirrored left') ?? false, side === 'RIGHT');
      if (side === 'RIGHT') {
        const peer = parts.get('BH:' + name + '_LEFT');
        assert.equal(part.vertexCount, peer.vertexCount, part.id + ' is incomplete');
      }
    }
    for (const [a, b] of [
      ['HUMERUS', 'ULNA'], ['HUMERUS', 'RADIUS'], ['RADIUS', 'ULNA'],
      ['RADIUS', 'SCAPHOID'], ['RADIUS', 'LUNATE'],
    ]) close(id(a), id(b), 2);

    // Approximate distal landmarks in the five separate HRA skin envelopes.
    const tips = [[457, 867, 10], [474, 783, -4], [450, 748, -6], [419, 737, -11], [386, 757, -17]];
    for (const [i, [x, y, z]] of tips.entries()) {
      const phalanx = id('PHALANGE_HAND_' + (i + 1));
      close(id('METACARPAL_' + (i + 1)), phalanx, 2);
      const pos = xyz(parts.get(phalanx));
      const tip = new Vector3(sign * x, y, z).multiplyScalar(0.001);
      const v = new Vector3();
      let nearest = Infinity;
      for (let j = 0; j < pos.length; j += 3) nearest = Math.min(nearest, v.fromArray(pos, j).distanceTo(tip));
      assert.ok(nearest < 0.008, phalanx + ' no longer reaches its digit');
    }

    // Forearm and hand muscles from the male model still reach the bones they move.
    const muscle = name => 'FIT:fbp-' + name + '-' + side[0].toLowerCase();
    for (const [name, ...bones] of [
      ['pronator-teres', 'HUMERUS', 'RADIUS'], ['flexor-carpi-radialis', 'HUMERUS', 'METACARPAL_2'],
      ['flexor-carpi-ulnaris', 'HUMERUS', 'ULNA', 'PISIFORM'], ['fds', 'HUMERUS', 'PHALANGE_HAND_3'], ['fdp', 'ULNA', 'PHALANGE_HAND_3'],
      ['fpl', 'RADIUS', 'PHALANGE_HAND_1'], ['pronator-quadratus', 'ULNA', 'RADIUS'], ['brachioradialis', 'HUMERUS', 'RADIUS'],
      ['ecrl', 'HUMERUS', 'METACARPAL_2'], ['ecrb', 'HUMERUS', 'METACARPAL_3'], ['extensor-digitorum', 'HUMERUS', 'PHALANGE_HAND_3'],
      ['edm', 'HUMERUS', 'PHALANGE_HAND_5'], ['ecu', 'HUMERUS', 'METACARPAL_5'], ['anconeus', 'HUMERUS', 'ULNA'],
      ['supinator', 'ULNA', 'RADIUS'], ['apl', 'RADIUS', 'METACARPAL_1'], ['epb', 'RADIUS', 'PHALANGE_HAND_1'],
      ['epl', 'ULNA', 'PHALANGE_HAND_1'], ['extensor-indicis', 'ULNA', 'PHALANGE_HAND_2'], ['apb', 'SCAPHOID', 'METACARPAL_1'],
      ['opponens-pollicis', 'TRAPEZIUM', 'METACARPAL_1'], ['adductor-pollicis', 'METACARPAL_3', 'PHALANGE_HAND_1'],
      ['adm', 'PISIFORM', 'PHALANGE_HAND_5'], ['odm', 'HAMATE', 'METACARPAL_5'], ['dorsal-interossei', 'METACARPAL_2', 'METACARPAL_5'],
      ['palmar-interossei', 'METACARPAL_4']]) for (const bone of bones) close(muscle(name), id(bone), 4);

    // Sweep superiorly and test individual triangles where bounds intersect.
    // Exclude the unchanged girdle and faces that share a vertex.
    const triangles = [];
    for (const key of population('BH:arm-' + side.toLowerCase())) {
      if (key === id('CLAVICLE') || key === id('SCAPULA')) continue;
      const p = parts.get(key), file = buffers.get(p.chunk), pos = xyz(p);
      const index = new Uint32Array(file.buffer, file.byteOffset + p.indices, p.indexCount);
      const points = Array.from({length:p.vertexCount}, (_, i) =>
        new Vector3().fromArray(pos, i * 3).multiplyScalar(1000));
      let volume = 0;
      const cross = new Vector3();
      for (let i = 0; i < index.length; i += 3) {
        const face = [points[index[i]], points[index[i + 1]], points[index[i + 2]]];
        volume += face[0].dot(cross.crossVectors(face[1], face[2]));
        triangles.push({ key, face, box: new Box3().setFromPoints(face) });
      }
      assert.ok(volume > 0, key + ' has inverted winding');
    }
    triangles.sort((a, b) => a.box.min.y - b.box.min.y);
    for (let i = 0; i < triangles.length; i++) {
      const a = triangles[i];
      for (let j = i + 1; j < triangles.length && triangles[j].box.min.y <= a.box.max.y; j++) {
        const b = triangles[j];
        if (!a.box.intersectsBox(b.box) || a.face.some(v => b.face.includes(v))) continue;
        if (crosses(a.face, b.face)) assert.fail(a.key + ' crosses ' + b.key);
      }
    }
  }
  console.log('Both elbows, wrists, ten digits and arm surface crossings checked.');
}
