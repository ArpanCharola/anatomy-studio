import * as T from 'three';
import type { Sheet } from './practicals';

// Flat guides for a lab step, in atlas meters: a box with one flat side is drawn
// as a see-through sheet, and a box with two flat sides as a line. They are
// drawings, not anatomy, so they never enter the raycaster.
const color = 0x0b7f72;
const thin = 0.002;

export function labSheets(scene: T.Scene) {
  const group = new T.Group();
  const face = new T.MeshBasicMaterial({ color, transparent: true, opacity: 0.15, side: T.DoubleSide, depthWrite: false, toneMapped: false });
  const edge = new T.LineBasicMaterial({ color, transparent: true, opacity: 0.7, depthWrite: false, toneMapped: false });
  const line = new T.MeshBasicMaterial({ color: 0x06463f, transparent: true, opacity: 0.9, depthTest: false, depthWrite: false, toneMapped: false });
  let shown: Sheet[] | undefined;
  const clear = () => {
    for (const child of group.children) (child as T.Mesh).geometry.dispose();
    group.clear();
  };
  scene.add(group);
  return {
    show(sheets?: Sheet[]) {
      if (sheets === shown) return;
      shown = sheets;
      clear();
      for (const [lo, hi] of sheets ?? []) {
        const size = hi.map((v, i) => v - lo[i]);
        const isLine = size.filter((v) => !v).length === 2;
        const box = new T.BoxGeometry(...(size.map((v) => v || (isLine ? thin : 0)) as [number, number, number]));
        const mesh = new T.Mesh(box, isLine ? line : face);
        mesh.position.set(...(lo.map((v, i) => (v + hi[i]) / 2) as [number, number, number]));
        mesh.renderOrder = isLine ? 6 : 3;
        group.add(mesh);
        if (isLine) continue;
        const outline = new T.LineSegments(new T.EdgesGeometry(box), edge);
        outline.position.copy(mesh.position);
        outline.renderOrder = 4;
        group.add(outline);
      }
    },
    dispose() {
      clear();
      for (const material of [face, edge, line]) material.dispose();
    },
  };
}
