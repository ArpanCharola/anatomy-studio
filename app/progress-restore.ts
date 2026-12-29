import type { RecordsByLesson, StudyRecord } from './studio';

const visitOnly = (row: StudyRecord): row is { lastStudy: number } =>
  row.lastStudy != null && Object.keys(row).length === 1;

// Opening a quiz can save only a visit time. Such a row has no study result
// or reading position to replace. All substantive imports still replace by ID.
export function restoreProgress(latest: RecordsByLesson, parsed: RecordsByLesson): RecordsByLesson {
  const next = { ...latest, ...parsed };
  for (const [id, row] of Object.entries(parsed)) {
    const old = latest[id];
    if (old && visitOnly(row)) {
      next[id] = { ...old, lastStudy: Math.max(old.lastStudy ?? 0, row.lastStudy) };
    }
  }
  return next;
}

function sameRecord(a: StudyRecord, b: StudyRecord, assessmentOnly = false) {
  const keys = Object.keys({ ...a, ...b }) as (keyof StudyRecord)[];
  return keys.every(key => {
    if (assessmentOnly && (key === 'step' || key === 'read' || key === 'lastStudy')) return true;
    return key === 'misses' ? JSON.stringify(a.misses) === JSON.stringify(b.misses) : a[key] === b[key];
  });
}

// Call inside the store update, using the same parsed file for at most one approved retry.
// Any second non-null pending result means stop, even {} if every conflict disappeared.
export function planRestore(
  latest: RecordsByLesson, parsed: RecordsByLesson, approved?: RecordsByLesson | null,
): { next: RecordsByLesson; pending: RecordsByLesson | null } {
  const pending: RecordsByLesson = {};
  for (const [id, incoming] of Object.entries(parsed)) {
    const saved = latest[id];
    if (saved?.score == null || visitOnly(incoming) || sameRecord(saved, incoming, true)) continue;
    pending[id] = { ...saved, ...(saved.misses && { misses: [...saved.misses] }) };
  }
  const ids = Object.keys(pending);
  if (ids.length !== Object.keys(approved ?? {}).length ||
      ids.some(id => !approved?.[id] || !sameRecord(pending[id], approved[id]))) {
    return { next: latest, pending };
  }
  return { next: restoreProgress(latest, parsed), pending: null };
}
