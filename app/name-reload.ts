import type { NameTask } from './practicals';

// Keep the pilot key. A single consumable record cannot linger in a different lab.
// Only bridge pagehide to the next reload. Never store an answer or a result.
const key = 'atlas.studio.ug-rotator-cuff.names.v1';
type Position = { step: number; beat: number; at: number; typing: boolean; previewTail: boolean };

export function leaveNames(lesson: string, target: string, position: Position) {
  try {
    sessionStorage.setItem(key, JSON.stringify({ lesson, target, ...position, time: Date.now() }));
  } catch { /* Storage is optional. */ }
}

export function takeNames(lesson: string | undefined, step: number, beats: number, tasks?: NameTask[]): Position | undefined {
  try {
    const raw = sessionStorage.getItem(key);
    if (raw == null) return;
    sessionStorage.removeItem(key);
    const nav = performance.getEntriesByType('navigation')[0] as PerformanceNavigationTiming | undefined;
    if (nav?.type !== 'reload' || !lesson || !tasks || raw.length > 240) return;
    const v = JSON.parse(raw);
    if (!v || !Number.isInteger(v.at) || v.at < 0 || v.at >= tasks.length) return;
    // The original six fields can only refer to the shoulder pilot.
    if (v.lesson === undefined) {
      if (lesson !== 'ug-rotator-cuff' || Object.keys(v).length !== 6) return;
    } else if (Object.keys(v).length !== 8 || v.lesson !== lesson || v.target !== tasks[v.at].ids[0]) return;
    const age = Date.now() - v.time;
    if (!Number.isSafeInteger(v.time) || age < 0 || age > 30000 || v.step !== step ||
        !Number.isInteger(v.beat) || v.beat < 0 || v.beat >= beats ||
        typeof v.typing !== 'boolean' || typeof v.previewTail !== 'boolean') return;
    return v;
  } catch { return; }
}
