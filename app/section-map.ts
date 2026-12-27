import type { SectionManifest, SliceEntry, SlicePlace } from './section-reference';

// Every pixel of a mapped image belongs to a named structure. The map is a small
// lossless image whose color is the structure's number: red * 256 + green.
export interface Mapped { name: string; ids: string[] }
interface Pixels { width: number; height: number; data: Uint8ClampedArray }
const cache = new Map<string, Promise<Pixels | null>>();
const ready = new Map<string, Pixels>();

export function loadMap(url: string) {
  let pending = cache.get(url);
  if (!pending) {
    pending = fetch(url)
      .then((response) => (response.ok ? response.blob() : Promise.reject(new Error('Map unavailable'))))
      .then((blob) => createImageBitmap(blob, { colorSpaceConversion: 'none', premultiplyAlpha: 'none' }))
      .then((bitmap) => {
        const canvas = document.createElement('canvas');
        canvas.width = bitmap.width;
        canvas.height = bitmap.height;
        const context = canvas.getContext('2d', { willReadFrequently: true })!;
        context.drawImage(bitmap, 0, 0);
        bitmap.close();
        const pixels = context.getImageData(0, 0, canvas.width, canvas.height);
        ready.set(url, pixels);
        return pixels;
      })
      .catch(() => {
        cache.delete(url);
        return null;
      });
    cache.set(url, pending);
    if (cache.size > 60) {
      const oldest = cache.keys().next().value!;
      cache.delete(oldest);
      ready.delete(oldest);
    }
  }
  return pending;
}

/** The structure at a point of the image, from 0 to 1. Reaches over thin gaps. */
export function structureAt(manifest: SectionManifest, slice: SliceEntry, x: number, y: number): Mapped | null {
  const map = slice.map && ready.get(slice.map);
  if (!map || !manifest.structures) return null;
  const cx = Math.floor(x * map.width), cy = Math.floor(y * map.height);
  for (let reach = 0; reach <= 2; reach++)
    for (let dy = -reach; dy <= reach; dy++)
      for (let dx = -reach; dx <= reach; dx++) {
        if (Math.max(Math.abs(dx), Math.abs(dy)) !== reach) continue;
        const px = cx + dx, py = cy + dy;
        if (px < 0 || py < 0 || px >= map.width || py >= map.height) continue;
        const at = 4 * (py * map.width + px), entry = manifest.structures[map.data[at] * 256 + map.data[at + 1]];
        if (!entry) continue;
        const [name, middle, right, left] = entry;
        // Seen from the feet, the patient's right is on the left of the image.
        const id = middle || (x < (manifest.midline ?? 0.5) ? right || left : left || right);
        return { name, ids: id ? [id] : [] };
      }
  return null;
}

/** The structure at a point of the body, in model meters. Loads its map if needed. */
export async function structureInBody(manifest: SectionManifest, places: SlicePlace[], x: number, y: number, z: number) {
  const { slices, width, height, mmPerPixel = 0.5 } = manifest;
  let near = slices[0];
  for (const slice of slices) if (Math.abs(slice.y - y) < Math.abs(near.y - y)) near = slice;
  const place = places[near.index];
  // Beyond the first and last image there is nothing to name.
  if (!near.map || !place || Math.abs(near.y - y) > 0.012) return null;
  if (!(await loadMap(near.map))) return null;
  const mm = mmPerPixel / 1000;
  return structureAt(manifest, near, 0.5 + (x - place.x) / (width * mm), 0.5 - (z - place.z) / (height * mm));
}
