/** How this visit starts Explore. `slow` shows the outside of the body first and
 * fetches the rest quietly. `saving` fetches the rest only when it is needed. */
export type Start = 'full' | 'slow' | 'saving';

type Transfer = { requestStart: number; responseEnd: number; transferSize: number };

// Below this, the whole body takes more than about 20 seconds.
const SLOW_MBPS = 5;
// Smaller samples mostly measure the delay before a file starts.
const ENOUGH_BYTES = 300_000;

/** Megabits per second over the time that at least one file was on its way.
 * Cached files do not count. Undefined until enough has arrived. */
export function measuredSpeed(files: readonly Transfer[]): number | undefined {
  let bytes = 0, busy = 0, end = 0;
  const sent = files.filter((file) => file.transferSize > 0 && file.requestStart > 0);
  for (const file of sent.sort((a, b) => a.requestStart - b.requestStart)) {
    bytes += file.transferSize;
    busy += Math.max(0, file.responseEnd - Math.max(end, file.requestStart));
    end = Math.max(end, file.responseEnd);
  }
  return bytes < ENOUGH_BYTES || !busy ? undefined : (bytes * 8) / busy / 1000;
}

let start: Start | undefined;

export const currentStart = (): Start => start ?? 'full';

/** Decide once for each visit, while no model file is on its way. Files still
 * arriving would make a fast connection look slow. */
export function chooseStart(): Start {
  if (start) return start;
  const { connection } = navigator as Navigator & { connection?: { saveData?: boolean } };
  if (connection?.saveData) return (start = 'saving');
  // Safari has no `connection`, but reports this from version 16.4. Without
  // sizes there is no speed, and the visit starts as it always did.
  const speed = measuredSpeed(performance.getEntriesByType('resource') as PerformanceResourceTiming[]);
  if (speed !== undefined) start = speed < SLOW_MBPS ? 'slow' : 'full';
  return currentStart();
}
