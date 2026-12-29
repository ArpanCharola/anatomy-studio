import type { Atlas, Concept, Sex } from './anatomy.ts';
import { resolvePin, sanitizePins } from './explorer-state.ts';

const key = 'atlas.studio.pins';

// Save the action the learner chose, even if a different tab has since changed the list.
export async function editBookmark(
  catalog: Atlas, sex: Sex, shown: Concept[], chosen: Concept, remove?: Concept,
) {
  function commit() {
    const raw = localStorage.getItem(key);
    const stored = raw === null ? { male: [], female: [] } : JSON.parse(raw);
    if (!stored || typeof stored !== 'object' || Array.isArray(stored)) return;
    const pins = sanitizePins(stored);
    const list = pins[sex];
    // Never write a shortened list over rows the current reader cannot interpret.
    if (sex in stored && (!Array.isArray(stored[sex]) || list.length !== stored[sex].length)) return;
    const selected = (saved: Concept) => {
      const current = resolvePin(catalog, saved);
      return current?.id === chosen.id && current.elements.join() === chosen.elements.join();
    };
    if (remove) {
      let index = shown.indexOf(remove);
      if (index < 0) return;
      if (JSON.stringify(list) !== JSON.stringify(shown)) {
        // One ID can describe a full group or just a subset. A stale index is unsafe.
        const same = (pin: Concept) => pin.id === remove.id && pin.name === remove.name &&
          pin.elements.length === remove.elements.length && pin.elements.every((id, i) => id === remove.elements[i]);
        index = list.findIndex(same);
        if (index < 0) return { pins, ok: !list.some(selected) };
        if (list.filter(same).length !== 1 || shown.filter(same).length !== 1) return { pins, ok: false };
      }
      list.splice(index, 1);
    } else {
      if (list.some(selected)) return { pins, ok: true };
      list.unshift(chosen);
    }
    const next = JSON.stringify({ ...stored, [sex]: list });
    if (localStorage.getItem(key) !== raw) return;
    localStorage.setItem(key, next);
    if (localStorage.getItem(key) === next) return { pins, ok: true };
  }
  try {
    // The synchronous fallback detects some races but cannot serialize other tabs.
    if (!navigator.locks) return commit();
    return await navigator.locks.request(key, { signal: AbortSignal.timeout(3000) }, commit);
  } catch {
    return;
  }
}
