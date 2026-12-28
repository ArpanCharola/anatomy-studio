# Translate Anatomy Studio

You can improve German, Italian, Russian or Ukrainian, or start a new language, in any spreadsheet program. You do not need to write code.

## Fix a translation

1. Open the folder for your language in [i18n](../i18n/).
2. Pick the file for the part you want to fix.
3. Change only the second column. The first column is the English text, and the site uses it to find your translation.
4. Save as CSV with UTF-8 encoding and open a pull request. GitHub can also edit the smaller files in the browser.

| File | What it holds |
| --- | --- |
| `viewer.csv` | Buttons, menus and notices |
| `names.csv` | Names of structures |
| `summaries.csv` | One-line descriptions |
| `course.csv` | Labs, questions and readings |
| `reference.csv` | Reference notes and clinical passages |
| `answers.csv` | More spellings that a quiz should accept |
| `search.csv` | Short forms that only the search box should accept |

The same English word can need two translations. "Back" is a button in one file and a part of the body in another, so each file stands alone.

## Rules the check enforces

- Keep words in braces, such as `{n}`, exactly as they are.
- In `names.csv`, `answers.csv` and `search.csv` you can add alternatives after a vertical bar: `Schlüsselbein | Klavikula`. The first one appears on the site.
- Keep the side. A left structure must never be accepted for a right one.
- If a term is uncertain, say so in the pull request. A reviewer would rather see a question than a guess.

## Check your work

With [Node.js](https://nodejs.org) 24 installed, run these from the project folder:

```sh
node scripts/translations.mjs status   # what is left in each language
node scripts/translations.mjs          # check every file and prepare the site
npm run dev                            # open http://127.0.0.1:3016/?lang=de
```

Problems name the file and row, as your spreadsheet shows them.

## Start a language

`node scripts/translations.mjs new pl` creates the files with every English row and an empty second column. Start with `viewer.csv` and `names.csv`. The language joins the menu once every row is filled in and it is registered in [editions.ts](../app/i18n/editions.ts).

## Comparing two versions of a file

Before updating a spreadsheet in [i18n](../i18n/), compare the old and new versions by English key. The command only reads them. This example is the [sample report](https://github.com/anaba5is/anatomy-studio/issues/26#issuecomment-8098415589) for two small files, `scripts/fixtures/old.csv` and `scripts/fixtures/new.csv`:

```sh
node scripts/compare-translations.mjs scripts/fixtures/old.csv scripts/fixtures/new.csv
```

```text
added     new.csv#1              "Find"     → "Finden"
removed   old.csv#2              "Search"   → "Suchen"
changed   old.csv#3 → new.csv#2  "Compare"    "Vergleich" → "Vergleichen"
```

"Explore" moves to the end unchanged, so it stays out of the report. Added and removed keys stay separate, because a removed key and an added key may be unrelated. Record numbers count CSV records from 1. The first row is a translation, and a line break inside a quoted field does not advance the record number.

If an English key appears more than once in a file, the command reports that before the comparison, for example `new.csv: duplicate English key "Find" in records 1 and 3`. A repeated key is left out of the changed lines.

To check your edits, save the committed version outside the repository first:

```sh
git show HEAD:i18n/de/viewer.csv > ../viewer.committed.csv
node scripts/compare-translations.mjs ../viewer.committed.csv i18n/de/viewer.csv
```

The command exits with 0 after a report, and with 1 if it cannot read or parse a file. If the two files have no differences, it prints nothing.

## When the English text changes

`node scripts/translations.mjs update` adds the new rows and moves translations that are no longer used to `retired.csv`, so you can copy from them.

Spanish, French, Brazilian Portuguese and Simplified Chinese still live in [app/i18n](../app/i18n/). See the [language guide](languages.md).

German, Italian, Russian and Ukrainian began with [@yakiiivcom's contribution](https://github.com/anaba5is/anatomy-studio/pull/25). No clinician or independent native speaker has reviewed the full text of any edition yet.
