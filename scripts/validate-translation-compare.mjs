// Run the translation comparison command against the approved sample and temporary CSV files.
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { basename, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../', import.meta.url));
const script = 'scripts/compare-translations.mjs';
const samples = ['scripts/fixtures/old.csv', 'scripts/fixtures/new.csv'];
// Sample report approved in https://github.com/anaba5is/anatomy-studio/issues/26#issuecomment-8098415589
const sampleReport = [
  'added     new.csv#1              "Find"     → "Finden"',
  'removed   old.csv#2              "Search"   → "Suchen"',
  'changed   old.csv#3 → new.csv#2  "Compare"    "Vergleich" → "Vergleichen"',
  '',
].join('\n');

const run = (...args) => spawnSync(process.execPath, [script, ...args], { cwd: root, encoding: 'utf8' });
const bytes = () => samples.map(path => readFileSync(join(root, path)));
const temporary = mkdtempSync(join(tmpdir(), 'translation-compare-'));
let count = 0;

// Each pair lives in its own folder so the report can name the files old.csv and new.csv.
const pair = (before, after) => {
  const dir = join(temporary, String(++count));
  mkdirSync(dir);
  const oldPath = join(dir, 'old.csv');
  const newPath = join(dir, 'new.csv');
  writeFileSync(oldPath, before);
  writeFileSync(newPath, after);
  return [oldPath, newPath];
};
const report = (before, after) => {
  const result = run(before, after);
  assert.equal(result.stderr, '');
  assert.equal(result.status, 0);
  return result.stdout;
};
const compare = (before, after) => report(...pair(before, after));
const fails = (args, message) => {
  const result = run(...args);
  assert.equal(result.status, 1);
  assert.equal(result.stdout, '');
  assert.match(result.stderr, message);
};

try {
  const original = bytes();
  const sample = report(...samples);
  assert.equal(sample, sampleReport);
  assert.deepEqual(bytes(), original);

  const guide = readFileSync(join(root, 'docs/translating.md'), 'utf8').replaceAll('\r\n', '\n');
  assert.ok(guide.includes(`node ${script} ${samples.join(' ')}\n`), 'docs/translating.md shows the sample command');
  assert.ok(guide.includes(`\`\`\`text\n${sample}\`\`\``), 'docs/translating.md shows the sample report');

  // Reordering rows is not a difference. Keys match exactly, including case and spaces.
  assert.equal(compare('a,1\nb,2\nc,3\n', 'c,3\nb,2\na,1\n'), '');
  assert.equal(compare('Bone,1\n', 'bone,1\nBone ,1\n'), [
    'added     new.csv#1              "bone"     → "1"',
    'added     new.csv#2              "Bone "    → "1"',
    'removed   old.csv#1              "Bone"     → "1"',
    '',
  ].join('\n'));
  assert.equal(compare('a,1\n', 'a,1\n__proto__,2\n'), 'added     new.csv#2              "__proto__" → "2"\n');

  // Quoted commas and doubled quotes.
  assert.equal(compare('', '"a, ""b""",1\n'), 'added     new.csv#1              "a, \\"b\\"" → "1"\n');

  // A line break inside a quoted field does not advance the record number.
  assert.equal(
    compare('"Line\nbreak",x\nSearch,Suchen\nCompare,Vergleich\n', 'Find,Finden\nCompare,Vergleichen\n"Line\nbreak",x\n'),
    sampleReport,
  );
  assert.equal(
    compare('"Rotate\nthe model.",old\n', '"Rotate\nthe model.",new\n'),
    'changed   old.csv#1 → new.csv#1  "Rotate\\nthe model."   "old" → "new"\n',
  );

  // Duplicate keys are reported before the comparison.
  assert.equal(
    compare('Explore,Entdecken\nSearch,Suchen\nCompare,Vergleich\n', 'Find,Finden\nCompare,Vergleichen\nFind,Finden\n'),
    [
      'new.csv: duplicate English key "Find" in records 1 and 3',
      'added     new.csv#1              "Find"     → "Finden"',
      'removed   old.csv#1              "Explore"  → "Entdecken"',
      'removed   old.csv#2              "Search"   → "Suchen"',
      'changed   old.csv#3 → new.csv#2  "Compare"    "Vergleich" → "Vergleichen"',
      '',
    ].join('\n'),
  );
  assert.equal(
    compare('k,1\nj,2\nk,3\nk,4\n', 'j,2\n'),
    [
      'old.csv: duplicate English key "k" in records 1, 3 and 4',
      'removed   old.csv#1              "k"        → "1"',
      '',
    ].join('\n'),
  );
  // A key repeated within a file is left out of changed translations.
  assert.equal(compare('k,1\n', 'k,2\nk,3\n'), 'new.csv: duplicate English key "k" in records 1 and 2\n');

  // Encodings and line endings.
  assert.equal(compare('', ''), '');
  assert.equal(compare('a,1\nb,2', 'a,1\nb,2\n'), '');
  assert.equal(compare('a,"1\n2"\nb,3\n', '\uFEFFa,"1\r\n2"\r\nb,3\r\n'), '');
  assert.equal(compare('a,\n', 'a,'), '');

  // Failures print no report.
  const good = file(join(temporary, 'good.csv'), 'a,1\n');
  for (const [content, record, problem] of [
    ['a,1\n"b,2\n', 2, 'unclosed quote'],
    ['"a"b,1\n', 1, 'text after closing quote'],
    ['a,1\nb"c,2\n', 2, 'quote inside unquoted field'],
    ['a,1,2\n', 1, 'expected 2 fields, found 3'],
    ['a\n', 1, 'expected 2 fields, found 1'],
    ['a,1\n\nb,2\n', 2, 'expected 2 fields, found 1'],
  ]) {
    const bad = join(temporary, `bad-${++count}.csv`);
    writeFileSync(bad, content);
    const name = basename(bad).replace('.', '\\.');
    for (const args of [[bad, good], [good, bad]]) {
      fails(args, new RegExp(`${name}, record ${record}: ${problem}`));
    }
  }
  const invalid = join(temporary, 'invalid.csv');
  writeFileSync(invalid, Buffer.from([0x61, 0x2c, 0xff, 0x0a]));
  fails([good, invalid], /invalid\.csv: not valid UTF-8/);
  fails([good, join(temporary, 'missing.csv')], /missing\.csv/);
  fails([], /Usage:/);
  fails([good], /Usage:/);
  fails([good, good, good], /Usage:/);
} finally {
  rmSync(temporary, { recursive: true, force: true });
}
console.log('Translation comparison: approved sample report, ordering, duplicates, quoted line breaks, CSV parsing and failures passed.');

function file(path, content) {
  writeFileSync(path, content);
  return path;
}
