type Point = { x: number; y: number };
type Rect = Pick<DOMRect, 'left' | 'right' | 'top' | 'bottom'>;
const clamp = (n: number, min: number, max: number) => Math.max(min, Math.min(n, max));

type Side = 'left' | 'right' | 'above' | 'below';

function clear(cx: number, cy: number, w: number, h: number, controls: Rect[]) {
  return !controls.some(c => cx + w > c.left - 6 && cx - w < c.right + 6 &&
    cy + h > c.top - 6 && cy - h < c.bottom + 6);
}

// Without a verified surface, keep the editor reachable but draw no connector.
export function canKeepSlot(box: Rect, viewport: Rect, controls: Rect[]) {
  return box.left >= viewport.left && box.right <= viewport.right &&
    box.top >= viewport.top && box.bottom <= viewport.bottom &&
    clear((box.left + box.right) / 2, (box.top + box.bottom) / 2,
      (box.right - box.left) / 2, (box.bottom - box.top) / 2, controls);
}

export function placeSlot(point: Point, width: number, height: number, radius: number,
  viewport: Rect, controls: Rect[], preferred?: Side) {
  const { x, y } = point;
  const w = width / 2, h = height / 2;
  const top = viewport.top + h, bottom = viewport.bottom - h;
  const left = viewport.left + w, right = viewport.right - w;
  if (left > right || top > bottom) return;

  // Reserve room for the input and a modest pan. Keep the facing edge fixed
  // relative to the muscle when a name changes the editor's width.
  const roomLeft = x - viewport.left, roomRight = viewport.right - x;
  const side = preferred ?? (Math.max(roomLeft, roomRight) >= Math.max(240, width) + 68
    ? roomLeft >= roomRight ? 'left' : 'right'
    : y - viewport.top >= height + 90 ? 'above' : 'below');
  const cx = x + (side === 'left' ? -w - 36 : side === 'right' ? w + 36 : 0);
  const cy = y + (side === 'above' ? -h - 64 : side === 'below' ? h + 64 : 0);
  const safe = (px: number, py: number) =>
    Math.hypot(Math.max(0, Math.abs(x - px) - w), Math.max(0, Math.abs(y - py) - h)) >= 18 &&
    clear(px, py, w, h, controls);
  const pos = { x: clamp(cx, left, right), y: clamp(cy, top, bottom) };
  if (!safe(pos.x, pos.y)) {
    // Choose the nearest clear position, returning to the preferred side when possible.
    const columns = [cx, x - w - 22, x + w + 22, left, right,
      ...controls.flatMap(c => [c.left - w - 7, c.right + w + 7])];
    const rows = [cy, y - h - 22, y + h + 22, top, bottom,
      ...controls.flatMap(c => [c.top - h - 7, c.bottom + h + 7])];
    let best = Infinity;
    for (const col of columns) for (const row of rows) {
      const px = clamp(col, left, right), py = clamp(row, top, bottom);
      // Prefer sliding along the same edge over jumping around a toolbar corner.
      const gapChange = side === 'above' || side === 'below' ? py - cy : px - cx;
      const distance = (px - cx) ** 2 + (py - cy) ** 2 + 3 * gapChange ** 2;
      if (distance < best && safe(px, py)) {
        best = distance;
        pos.x = px;
        pos.y = py;
      }
    }
    if (best === Infinity) return;
  }
  const dx = x - pos.x, dy = y - pos.y, length = Math.hypot(dx, dy);
  const u = Math.abs(dx) / length, v = Math.abs(dy) / length;
  let edge = Math.min(w / u, h / v);
  // A diagonal can intersect a rounded corner before reaching either straight edge.
  const a = w - radius, b = h - radius;
  if (edge * u > a && edge * v > b) {
    edge = a * u + b * v + Math.sqrt(Math.max(0, radius ** 2 - (a * v - b * u) ** 2));
  }
  return { side, left: pos.x - w, top: pos.y - h, x: pos.x + dx * edge / length, y: pos.y + dy * edge / length };
}
