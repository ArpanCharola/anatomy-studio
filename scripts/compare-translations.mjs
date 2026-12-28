// Compare two versions of a two-column translation CSV by English key. Reads both files, writes neither.
// The report follows the sample in https://github.com/anaba5is/anatomy-studio/issues/26#issuecomment-8098415589
import { readFileSync } from 'node:fs';
import { basename } from 'node:path';

function parse(text, path) {
  const records = [];
  let at = 0;
  const fail = problem => { throw new Error(`${path}, record ${records.length + 1}: ${problem}`); };
  while (at < text.length) {
    const fields = [];
    do {
      let value = '';
      if (text[at] === '"') {
        for (;;) {
          const quote = text.indexOf('"', at + 1);
          if (quote < 0) fail('unclosed quote');
          value += text.slice(at + 1, quote);
          at = quote + 1;
          if (text[at] !== '"') break;
          value += '"';
        }
        if (at < text.length && text[at] !== ',' && text[at] !== '\n') fail('text after closing quote');
      } else {
        const start = at;
        while (at < text.length && text[at] !== ',' && text[at] !== '\n') at++;
        value = text.slice(start, at);
        if (value.includes('"')) fail('quote inside unquoted field');
      }
      fields.push(value);
    } while (text[at++] === ',');
    if (fields.length !== 2) fail(`expected 2 fields, found ${fields.length}`);
    records.push(fields);
  }
  return records;
}

function load(path) {
  const bytes = readFileSync(path);
  let text;
  try {
    text = new TextDecoder('utf-8', { fatal: true }).decode(bytes);
  } catch {
    throw new Error(`${path}: not valid UTF-8`);
  }
  const records = parse(text.replaceAll('\r\n', '\n'), path)
    .map(([key, translation], index) => ({ key, record: index + 1, translation }));
  return { path, name: basename(path), records, keys: Map.groupBy(records, item => item.key) };
}

// Quote a field the way the CSV and the sample report do. Line breaks stay visible as \\n so one record stays one line.
const quote = value => JSON.stringify(value);
const pad = (text, width) => text + ' '.repeat(Math.max(0, width - text.length));

function recordList(found) {
  const numbers = found.map(item => item.record);
  if (numbers.length <= 1) return String(numbers[0] ?? '');
  return `${numbers.slice(0, -1).join(', ')} and ${numbers.at(-1)}`;
}

function names(before, after) {
  if (before.name !== after.name) return [before.name, after.name];
  return [before.path, after.path];
}

function duplicates(side, file, label) {
  return [...file.keys]
    .filter(([, found]) => found.length > 1)
    .map(([key, found]) => ({
      order: found[0].record,
      side,
      text: `${label}: duplicate English key ${quote(key)} in records ${recordList(found)}`,
    }));
}

function report(before, after) {
  const [oldName, newName] = names(before, after);
  const lines = [];

  const duplicateLines = [
    ...duplicates('old', before, oldName),
    ...duplicates('new', after, newName),
  ];
  // Old-file duplicates first, then new-file duplicates, each in record order.
  duplicateLines.sort((a, b) => (a.side === b.side ? a.order - b.order : a.side === 'old' ? -1 : 1));
  for (const line of duplicateLines) lines.push({ kind: 'duplicate', text: line.text });

  const added = [...after.keys]
    .filter(([key]) => !before.keys.has(key))
    .map(([key, found]) => ({
      kind: 'added',
      location: `${newName}#${found[0].record}`,
      key: quote(key),
      translation: quote(found[0].translation),
      order: found[0].record,
    }));
  const removed = [...before.keys]
    .filter(([key]) => !after.keys.has(key))
    .map(([key, found]) => ({
      kind: 'removed',
      location: `${oldName}#${found[0].record}`,
      key: quote(key),
      translation: quote(found[0].translation),
      order: found[0].record,
    }));
  const changed = [...after.keys].flatMap(([key, found]) => {
    const old = before.keys.get(key);
    // A repeated key has no single translation to compare.
    if (old?.length !== 1 || found.length !== 1 || old[0].translation === found[0].translation) return [];
    return [{
      kind: 'changed',
      location: `${oldName}#${old[0].record} → ${newName}#${found[0].record}`,
      key: quote(key),
      old: quote(old[0].translation),
      translation: quote(found[0].translation),
      order: found[0].record,
    }];
  });

  const rows = [...added, ...removed, ...changed];
  const locationWidth = Math.max(23, ...rows.map(row => row.location.length + 1));
  const keyWidth = Math.max(11, ...rows.map(row => row.key.length + 1));
  const rank = { added: 0, removed: 1, changed: 2 };
  rows.sort((a, b) => rank[a.kind] - rank[b.kind] || a.order - b.order);
  for (const row of rows) {
    const start = pad(row.kind, 10) + pad(row.location, locationWidth) + pad(row.key, keyWidth);
    lines.push({
      kind: row.kind,
      text: row.kind === 'changed'
        ? `${start}  ${row.old} → ${row.translation}`
        : `${start}→ ${row.translation}`,
    });
  }
  return lines.map(line => line.text).join('\n');
}

try {
  const paths = process.argv.slice(2);
  if (paths.length !== 2) throw new Error('Usage: node scripts/compare-translations.mjs <old.csv> <new.csv>');
  const [before, after] = paths.map(load);
  const text = report(before, after);
  if (text) console.log(text);
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}
