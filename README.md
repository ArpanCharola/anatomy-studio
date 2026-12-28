# Anatomy Studio

A free, open-source 3D human anatomy atlas and preclinical gross anatomy course for the browser. Pull apart anatomical systems, follow a cross section alongside CT, and quiz yourself on the structures you see.

**[Open the atlas](https://anatomystudio.org/)** · [Start the course](https://anatomystudio.org/?course=1) · [Compare the models](https://anatomystudio.org/?compare=1)

https://github.com/user-attachments/assets/763b56ea-34c4-497a-a9cd-21bf177cc98d

[Try the exploded view](https://anatomystudio.org/?body=male&layout=explode)

## Study in nine languages

[English](https://anatomystudio.org/?lang=en) · [Español](https://anatomystudio.org/?lang=es) · [Português (Brasil)](https://anatomystudio.org/?lang=pt-BR) · [Français](https://anatomystudio.org/?lang=fr) · [简体中文](https://anatomystudio.org/?lang=zh-CN) · [Deutsch](https://anatomystudio.org/?lang=de) · [Italiano](https://anatomystudio.org/?lang=it) · [Русский](https://anatomystudio.org/?lang=ru) · [Українська](https://anatomystudio.org/?lang=uk)

Every edition covers the viewer, structure search, reference notes, preclinical lessons and quizzes. The undergraduate level is in English only. [@yakiiivcom](https://github.com/yakiiivcom) contributed the German, Italian, Russian and Ukrainian translations. To fix a phrase in one of these, edit a spreadsheet and follow the [translation guide](docs/translating.md). Use the language menu to switch while looking at a structure or working through a quiz. Your view and study progress stay in place. [Language guide](docs/languages.md)

[![The French atlas with the language menu open](docs/media/language-menu.jpg)](https://anatomystudio.org/?lang=fr)

## Explore and practice

- **Dissect in 3D.** Explore the [male](https://anatomystudio.org/?body=male) and [female](https://anatomystudio.org/?body=female) reference models. Separate entire systems, isolate a structure, or move it to see what lies behind it. Search also accepts everyday terms such as “kneecap.”
- **Follow a cross section.** Move a cut through the model in any of the three anatomical planes. The male trunk pairs with axial CT. The female head and trunk pair with CT and photographs of one donated body, with draft labels. [Viewer guide](docs/viewer-guide.md)
- **Practice recall.** In English, Course has two levels. **Undergraduate** has 41 short labs and 205 questions for people new to anatomy, with names to place on the model. **Preclinical** has 57 labs and 285 questions, with guided dissection, naming quizzes and spaced review. It opens with the 50 labs that use the male model. Choose **All labs** to include the other seven. The other languages offer Preclinical only. No instructor has reviewed either level yet. [Course map](docs/course-map.md)

[![A Spanish naming quiz shows a highlighted structure in the chest and an answer field](docs/media/spanish-naming-quiz.jpg)](https://anatomystudio.org/?lang=es&practical=thoracic-map&quiz=recall)

[Naming quiz](https://anatomystudio.org/?practical=bronchial-tree&quiz=recall) · [Landmark practice](https://anatomystudio.org/?practical=bronchial-tree&practice=block)

Study progress is saved in your browser. Unfinished quizzes can resume on the same site and are stored separately from progress backups. To move completed progress from the [GitHub Pages fallback](https://anaba5is.github.io/anatomy-studio/), open Course there and choose **Back up progress** and **Download**. Then choose **Restore** in Course on anatomystudio.org.

## Contribute

Anatomy Studio is entirely volunteer-run. We do not monetize the project or pay for contributions.

You can help without writing code. Open the [female model](https://anatomystudio.org/?body=female), search for **Right clavicle** and select it. Expand **Fitted anatomy** and follow **Sources and licenses** to **Female skeletal completion** in [Attribution](public/ATTRIBUTION.md#female-skeletal-completion-bonehub-and-hra). [Reply in #27](https://github.com/anaba5is/anatomy-studio/issues/27) with the source and license you found or the first step that was unclear.

This checks the model’s source. [Independent anatomical review](docs/review-and-models.md#record-the-outcome) requires a qualified reviewer to sign off on the specific anatomy examined.

| Start here | What to share |
| --- | --- |
| [Try the viewer on your phone](https://github.com/anaba5is/anatomy-studio/issues/2) | Which control did you try first when switching models? |
| [Review the female calf muscles](https://github.com/anaba5is/anatomy-studio/issues/6) | Check one attachment on both sides and include a reference. |
| [Find a female diaphragm dataset](https://github.com/anaba5is/anatomy-studio/issues/5) | Link the original dataset and its reuse terms. |
| [Test offline study on Windows](https://github.com/anaba5is/anatomy-studio/issues/28) | After restarting the browser and preview offline, does Course show your completed lab at the same address in the same profile? |
| [Compare translation files](https://github.com/anaba5is/anatomy-studio/issues/26) | Build a read-only Node 24 command. Use the [sample report](https://github.com/anaba5is/anatomy-studio/issues/26#issuecomment-8098415589) as a test. |
| [Help with localization](https://github.com/anaba5is/anatomy-studio/issues/23) | Discuss a language you would like to help add. |

[All tasks](https://github.com/anaba5is/anatomy-studio/issues) · [Contribution guide](CONTRIBUTING.md) · [Roadmap](docs/roadmap.md) · [Contributors](https://github.com/anaba5is/anatomy-studio/graphs/contributors)

## Run locally

Use Node.js 24. Models are included.

```sh
npm ci --ignore-scripts --no-audit --no-fund
npm run dev
```

Open [localhost:3016](http://127.0.0.1:3016/).

For offline study, install dependencies and run `npm run build` while connected. Keep the project folder and its dependencies. Open subsequent sessions with `npm run preview` at [localhost:4173](http://127.0.0.1:4173/).

## Sources and review

For educational use. The course has not been reviewed by faculty. The translated editions are open for independent clinical and native-speaker review. Some structures are reconstructed or fitted from different donors.

The demo and screenshots depict the Anatomy Studio adaptations. The 3D views include BodyParts3D and Z-Anatomy geometry. The demo uses thoracic CT from 3D Slicer SampleData and abdominal CT from TotalSegmentator CT Lite. See the [model and imaging credits](public/ATTRIBUTION.md) for sources, reuse terms, and limitations.

Code under [MIT](LICENSE), based on [Human Atlas](https://github.com/slorksmo/Human-Atlas).
