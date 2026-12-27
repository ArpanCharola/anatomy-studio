import type { ClipAxis } from './anatomy';
import { placeOf, type ImageMode, type SectionManifest, type SlicePlace } from './section-reference.ts';

// Front-to-back and side-to-side images, rebuilt from the transverse series.
// Images are read once at reduced size, then any plane is a short copy loop.
export interface Volume {
  key: string;
  width: number;
  height: number;
  /** Height in meters of each image, from feet to head. */
  at: number[];
  data: Uint8ClampedArray[];
}
let last: Volume | undefined;
let pixels: ImageData | undefined;

/** The images take about 35 MB, so drop them when the tool closes. */
export function releaseVolume() {
  last = pixels = undefined;
}

export async function loadVolume(
  manifest: SectionManifest,
  mode: ImageMode,
  width: number,
  signal: AbortSignal,
  progress: (percent: number) => void,
) {
  const key = `${manifest.sex}:${mode}:${width}`;
  if (last?.key === key) return last;
  const height = Math.round((width * manifest.height) / manifest.width);
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  const context = canvas.getContext('2d', { willReadFrequently: true })!;
  const { slices } = manifest;
  const data: Uint8ClampedArray[] = [];
  let next = 0, done = 0;
  const worker = async () => {
    while (next < slices.length && !signal.aborted) {
      const index = next++;
      const response = await fetch(slices[index][mode] ?? slices[index].soft, { signal });
      if (!response.ok) throw new Error('Image unavailable');
      const bitmap = await createImageBitmap(await response.blob());
      context.drawImage(bitmap, 0, 0, width, height);
      bitmap.close();
      data[index] = context.getImageData(0, 0, width, height).data;
      progress(Math.round((100 * ++done) / slices.length));
    }
  };
  await Promise.all(Array.from({ length: 6 }, worker));
  signal.throwIfAborted();
  last = { key, width, height, at: slices.map((slice) => slice.y), data };
  return last;
}

/** `across` is the place of the cut in the transverse image, from 0 to 1. */
export function drawPlane(canvas: HTMLCanvasElement, volume: Volume, axis: ClipAxis, across: number, metersPerPixel: number) {
  const { width, height, at, data } = volume;
  const coronal = axis === 'z';
  const columns = coronal ? width : height;
  const rows = Math.round((at[at.length - 1] - at[0]) / metersPerPixel);
  if (canvas.width !== columns || canvas.height !== rows) {
    canvas.width = columns;
    canvas.height = rows;
  }
  const context = canvas.getContext('2d')!;
  if (pixels?.width !== columns || pixels.height !== rows) pixels = context.createImageData(columns, rows);
  const image = pixels;
  const lines = coronal ? height : width;
  const line = Math.min(lines - 1, Math.max(0, Math.round(across * lines)));
  const start = 4 * (coronal ? line * width : line);
  const stride = 4 * (coronal ? 1 : width);
  let upper = at.length - 1;
  for (let row = 0, out = 0; row < rows; row++) {
    const y = at[at.length - 1] - row * metersPerPixel;
    while (upper > 1 && at[upper - 1] > y) upper--;
    const t = Math.min(1, Math.max(0, (y - at[upper - 1]) / (at[upper] - at[upper - 1])));
    const a = data[upper - 1], b = data[upper];
    for (let column = 0, from = start; column < columns; column++, from += stride, out += 4) {
      image.data[out] = a[from] + (b[from] - a[from]) * t;
      image.data[out + 1] = a[from + 1] + (b[from + 1] - a[from + 1]) * t;
      image.data[out + 2] = a[from + 2] + (b[from + 2] - a[from + 2]) * t;
      image.data[out + 3] = 255;
    }
  }
  context.putImageData(image, 0, 0);
}

export interface BodyFrame {
  /** Model position of the left and right edges, then of the top and bottom. */
  edges: [number, number, number, number];
  masks: Uint8Array[];
  offsets: { x: number; z: number }[];
}
/** Where a rebuilt image lies in the model, and which pixels show the trunk. */
export function bodyFrame(volume: Volume, manifest: SectionManifest, places: SlicePlace[], mode: ImageMode, axis: ClipAxis): BodyFrame {
  const { width, height, at } = volume;
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  const context = canvas.getContext('2d', { willReadFrequently: true })!;
  const scale = width / manifest.width;
  const masks = places.map(({ ring, limbs = [] }) => {
    context.clearRect(0, 0, width, height);
    context.beginPath();
    for (const points of [ring, ...limbs]) {
      for (let i = 0; i < points.length; i += 2)
        context[i ? 'lineTo' : 'moveTo'](points[i] * scale, points[i + 1] * scale);
      context.closePath();
    }
    context.fill();
    const { data } = context.getImageData(0, 0, width, height);
    const mask = new Uint8Array(width * height);
    for (let i = 0; i < mask.length; i++) mask[i] = data[4 * i + 3];
    return mask;
  });
  const offsets = places.map((place) => placeOf(place, mode));
  const mm = (manifest.mmPerPixel ?? 0.5) / 1000;
  const key = axis === 'z' ? 'x' : 'z';
  const half = ((axis === 'z' ? manifest.width : manifest.height) * mm) / 2;
  const low = Math.min(...offsets.map((o) => o[key])) - half, high = Math.max(...offsets.map((o) => o[key])) + half;
  // Facing the patient, their right is on the left. From their left, the front is.
  return { edges: axis === 'z' ? [low, high, at[at.length - 1], at[0]] : [high, low, at[at.length - 1], at[0]], masks, offsets };
}

/** Like drawPlane, with every image in its measured place on the model. */
export function drawBodyPlane(canvas: HTMLCanvasElement, volume: Volume, frame: BodyFrame, axis: ClipAxis, coordinate: number, metersPerPixel: number) {
  const { width, height, at, data } = volume;
  const { edges: [left, right, top, bottom], masks, offsets } = frame;
  const columns = Math.round(Math.abs(right - left) / metersPerPixel), rows = Math.round((top - bottom) / metersPerPixel);
  if (canvas.width !== columns || canvas.height !== rows) {
    canvas.width = columns;
    canvas.height = rows;
  }
  const context = canvas.getContext('2d')!;
  if (pixels?.width !== columns || pixels.height !== rows) pixels = context.createImageData(columns, rows);
  const out = pixels.data;
  out.fill(0);
  // One strip of pixels per image: where it starts, how it steps, where it ends.
  const strips = at.map((_, i) => {
    const { x, z } = offsets[i];
    if (axis === 'z') {
      const line = Math.round(height / 2 - (coordinate - z) / metersPerPixel);
      return line < 0 || line >= height ? null : { from: line * width, step: 1, shift: Math.round(width / 2 + (left - x) / metersPerPixel), length: width };
    }
    const line = Math.round(width / 2 + (coordinate - x) / metersPerPixel);
    return line < 0 || line >= width ? null : { from: line, step: width, shift: Math.round(height / 2 - (left - z) / metersPerPixel), length: height };
  });
  let upper = at.length - 1;
  for (let row = 0; row < rows; row++) {
    const y = top - row * metersPerPixel;
    while (upper > 1 && at[upper - 1] > y) upper--;
    const t = Math.min(1, Math.max(0, (y - at[upper - 1]) / (at[upper] - at[upper - 1])));
    const a = strips[upper - 1], b = strips[upper];
    const dataA = data[upper - 1], dataB = data[upper], maskA = masks[upper - 1], maskB = masks[upper];
    // Weights in 256ths keep the inner loop in whole numbers.
    const partB = Math.round(t * 256), partA = 256 - partB;
    const useA = a && partA > 0, useB = b && partB > 0;
    const first = Math.max(0, Math.min(useA ? -a.shift : columns, useB ? -b.shift : columns));
    const last = Math.min(columns, Math.max(useA ? a.length - a.shift : 0, useB ? b.length - b.shift : 0));
    for (let column = first, to = (row * columns + first) * 4; column < last; column++, to += 4) {
      let wa = 0, wb = 0, pa = 0, pb = 0;
      if (useA) {
        const k = column + a.shift;
        if (k >= 0 && k < a.length) {
          pa = a.from + k * a.step;
          wa = maskA[pa] * partA;
        }
      }
      if (useB) {
        const k = column + b.shift;
        if (k >= 0 && k < b.length) {
          pb = b.from + k * b.step;
          wb = maskB[pb] * partB;
        }
      }
      const w = wa + wb;
      if (w < 256) continue;
      pa *= 4;
      pb *= 4;
      const share = 1 / w;
      out[to] = (dataA[pa] * wa + dataB[pb] * wb) * share;
      out[to + 1] = (dataA[pa + 1] * wa + dataB[pb + 1] * wb) * share;
      out[to + 2] = (dataA[pa + 2] * wa + dataB[pb + 2] * wb) * share;
      out[to + 3] = w >> 8;
    }
  }
  context.putImageData(pixels, 0, 0);
}
