import type { Practical, PracticalQuestion, Sheet } from '../practicals.ts';

// Short forms shared by the undergraduate labs that have no preclinical version.
export const fj = (...ids: number[]) => ids.map((id) => 'FJ' + id);
export const range = (a: number, b: number) => fj(...Array.from({ length: b - a + 1 }, (_, i) => a + i));
/** The right part and its mirrored left copy. */
export const pair = (...ids: number[]) => ids.flatMap((id) => ['FJ' + id, `FJ${id}M`]);
export type Box = [number[], number[]];
type View = Partial<PracticalQuestion> & { only: string[] };
export const tap = (prompt: string, correctIds: string[], answer: string, explanation: string, view: View): PracticalQuestion =>
  ({ angle: 0, ...view, prompt, correctIds, answer, explanation });
export const choose = (prompt: string, options: string[], correctIndex: number, explanation: string, view: View): PracticalQuestion =>
  ({ angle: 0, ...view, prompt, options, correctIndex, answer: options[correctIndex], explanation });
const book = 'https://openstax.org/books/anatomy-and-physiology-2e/pages/';
export const openstax = (title: string, page: string) => ({ title: 'OpenStax · ' + title, url: book + page });
export const lab = (id: string, rest: Omit<Practical, 'id' | 'blockId' | 'sex'>): Practical => ({ id, blockId: id, sex: 'male', ...rest });
export const across = (y: number, half: number, z: number): Sheet => [[-half, y, z], [half, y, z]];
export const down = (x: number, low: number, high: number, z: number): Sheet => [[x, low, z], [x, high, z]];
