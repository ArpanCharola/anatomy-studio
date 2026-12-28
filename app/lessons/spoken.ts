import type { Beat } from '../practicals.ts';

// Captioned steps are written once. The review panel and search read them as a paragraph.
export const spoken = (...beats: Beat[]) => ({ beats, text: beats.map((b) => b.text).join(' ') });
