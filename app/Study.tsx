import { useReferenceText } from './i18n/useReferenceText';
import { useCourseText } from './i18n/useCourseText';
import { useLanguage } from './i18n/LanguageProvider';
import './course.css';
import { LandmarkPractice } from './LandmarkPractice';
import { advancePractice, practiceItems, practiceSession, practiceState, retryPractice } from './practice-round';
import type { DrillState } from './drill-state';
import { connections } from './question-links';
import { useEffect, useLayoutEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  BookOpen,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Crosshair,
  Move,
  RotateCcw,
  SlidersHorizontal,
  User,
  X,
  XCircle,
} from 'lucide-react';
import type { Atlas, Part } from './anatomy';
import { displayName } from './discovery';
import { medicalCard } from './medical-notes';
import type { Practical, PartNote } from './practicals';
import { captioned, LabCaption, type Mark, type Stretch } from './LabCaption';
import { chapterFor, labNumber, labsFor, levelOf, ordinal, reviewIndex } from './curriculum';
import { Close } from './controls';
import { readQuiz } from './quiz-resume';
import { buildInaccuracyUrl } from './report-issue';
import { begin, sourceLesson, mixedSet, recallNeedsSide, recallPrompt, reviewDemonstration, type Session } from './studio';

type StructureGroup = {
  label: string;
  rawName: string;
  ids: string[];
  isTarget: boolean;
};

// The saved id and shared link keep their old names. Learners see one term.
const lessonTitle = (lesson: Practical) =>
  lesson.id === 'mixed' ? 'Course quiz' : lesson.id === 'spotter' ? 'Saved structures quiz' : lesson.id === 'missed-review' ? 'Missed questions' : lesson.title;

const touch = matchMedia('(pointer: coarse)');
const watchTouch = (update: () => void) => {
  touch.addEventListener('change', update);
  return () => touch.removeEventListener('change', update);
};

function Sources({ lesson }: { lesson: Practical }) {
  const { t, label, locale } = useLanguage();
  return (
    <details className="sources">
      <summary>
        {t(locale !== 'en' ? 'Sources in English' : 'Sources')} <ChevronDown />
      </summary>
      {lesson.sources.map((s) => (
        <a target="_blank" rel="noopener noreferrer" key={s.url} title={locale !== 'en' ? s.title : undefined} href={s.url}>
          {label(s.title)}
        </a>
      ))}
    </details>
  );
}

function formatTargetSummary(names: string[], t: ReturnType<typeof useLanguage>['t']) {
  if (!names.length) return t('highlighted structure');
  if (names.length === 1) return names[0];
  if (names.length === 2) return t('{first} or {second}', { first: names[0], second: names[1] });
  return t('{first}, {second}, and {n} more', { first: names[0], second: names[1], n: names.length - 2 });
}

export function Study({
  run,
  drill,
  changeDrill,
  pickDrill,
  transition,
  answer,
  skip,
  onClose,
  onLibrary,
  maleOnly,
  beat,
  onBeat,
  onCaptionNext,
  note,
  onPeek,
  onNames,
  onReview,
  inspect,
  inspectIds,
  atlas,
  onFocusIds,
  onResetView,
  onWidenView,
  labMove,
  onToggleLabMove,
  bodyContext,
  onToggleBodyContext,
  unselect,
  ready,
  recallMode,
  onRecallMode,
  answerRecall,
}: {
  run: Session;
  drill: DrillState | null;
  changeDrill: (state: DrillState | null, session?: Session) => void;
  pickDrill: (id: string) => void;
  transition: (s: Session, typed?: boolean) => void;
  answer: (index: number) => void;
  skip: () => void;
  onClose: () => void;
  onLibrary: (target?: string) => void;
  maleOnly: boolean;
  beat: number;
  onBeat: (beat: number, step?: number) => void;
  onCaptionNext?: () => void;
  note?: PartNote;
  onPeek: (ids: string[] | null) => void;
  onNames?: () => void;
  onReview: (index?: number) => void;
  inspect: string;
  inspectIds: string[];
  atlas: Atlas | null;
  onFocusIds: (ids: string[], label: string) => void;
  onResetView: () => void;
  onWidenView?: () => void;
  labMove?: boolean;
  onToggleLabMove?: () => void;
  bodyContext: boolean;
  onToggleBodyContext?: () => void;
  unselect: () => void;
  ready: boolean;
  recallMode: boolean;
  onRecallMode: (value: boolean) => void;
  answerRecall: (typed: string) => void;
}) {
  const { t, label: ui, locale, anatomy } = useLanguage();
  const { course, retryLabel } = useCourseText();
  const { lesson, phase, index, order, attempts } = run;
  const referenced = sourceLesson(run);
  const onRoute = levelOf(referenced.id) === 'undergraduate';
  const path = labsFor(onRoute ? 'undergraduate' : 'preclinical', maleOnly);
  const block = chapterFor(referenced.id);
  const nextUnit = !lesson.steps.length || lesson.modules ? undefined : path[path.indexOf(lesson) + 1];
  const nextBlock = chapterFor(nextUnit?.id);
  const newBlock = nextBlock?.id !== block?.id;
  const [reviewing, setReviewing] = useState(false);
  const [foundIn3d, setFoundIn3d] = useState(false);
  const task = useRef<HTMLElement>(null);
  const coarse = useSyncExternalStore(watchTouch, () => touch.matches);
  const reviewText = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (reviewing) reviewText.current?.scrollIntoView({ block: 'nearest' });
  }, [reviewing]);
  const scroll = useRef<HTMLDivElement>(null);
  const result = useRef<HTMLDivElement>(null);
  const selection = useRef<HTMLDivElement>(null);
  const recallInputRef = useRef<HTMLInputElement>(null);
  const questionHeading = useRef<HTMLHeadingElement>(null);
  const [confirm, setConfirm] = useState(false);
  const [recallInput, setRecallInput] = useState('');
  const isLearn = phase === 'learn',
    isResult = phase === 'results';
  const step = lesson.steps[index];
  const q = lesson.questions[order[index]];
  const count = isLearn ? lesson.steps.length : order.length;
  const last = index === count - 1;
  const response = attempts[index];
  const submitted = (attempt: Session['attempts'][number]) => attempt.typed ? attempt.label : course(attempt.label);
  const questionIndex = lesson.modules ? referenced.questions.indexOf(q) : order[index];
  const stepIndex = isLearn || isResult ? 0 : reviewIndex(referenced, questionIndex);
  const reviewStep = response && !isResult && referenced.steps[stepIndex] ? reviewDemonstration(referenced.steps[stepIndex], q) : undefined;
  const review = () => {
    onReview(reviewing ? undefined : stepIndex);
    setReviewing(!reviewing);
  };
  // Links and lab steps can open a fresh quiz while an earlier one is unfinished.
  const earlier = useMemo(
    () => (phase === 'quiz' && !attempts.length ? readQuiz(lesson) : null),
    [phase, attempts.length, lesson],
  );
  const missed = order.filter((_, i) => !attempts[i]?.ok);
  const skipped = attempts.filter((a) => a.skipped).length;

  const partMap = useMemo(() => {
    const map = new Map<string, Part>();
    if (atlas) {
      for (const p of atlas.parts) map.set(p.id, p);
    }
    return map;
  }, [atlas]);

  const highlightSet = useMemo(() => new Set(step?.highlight ?? []), [step]);

  const { targets, landmarks } = useMemo(() => {
    if (!isLearn || !step || !atlas) return { targets: [] as StructureGroup[], landmarks: [] as StructureGroup[] };
    const groups = new Map<string, StructureGroup>();
    const addIds = (ids: string[]) => {
      for (const id of ids) {
        if (id === 'FJ2810' || id === 'HRAF0003') continue;
        const part = partMap.get(id);
        if (!part) continue;
        const label = displayName(part.name, 'en');
        const key = label.toLowerCase();
        const isTarget = highlightSet.has(id);
        const existing = groups.get(key);
        if (existing) {
          if (!existing.ids.includes(id)) existing.ids.push(id);
          if (isTarget) existing.isTarget = true;
        } else {
          groups.set(key, { label, rawName: part.name, ids: [id], isTarget });
        }
      }
    };
    addIds(step.highlight);
    addIds(step.only);
    const targetList: StructureGroup[] = [];
    const landmarkList: StructureGroup[] = [];
    for (const group of groups.values()) {
      if (group.isTarget) targetList.push(group);
      else landmarkList.push(group);
    }
    return { targets: targetList, landmarks: landmarkList };
  }, [isLearn, step, atlas, partMap, highlightSet]);

  const inspectIsTarget = useMemo(
    () => isLearn && inspectIds.some((id) => highlightSet.has(id)),
    [isLearn, inspectIds, highlightSet],
  );

  const savedQuiz = lesson.id === 'spotter';
  const refText = useReferenceText(!!inspect || (savedQuiz && (!!response || isResult)));
  const answerText = (answer: string) => savedQuiz ? anatomy(answer) ?? ui(answer) : course(answer);
  const questionText = (item: typeof q) => savedQuiz
    ? t('Identify the {name}.', { name: answerText(item.answer) })
    : course(item.prompt);
  const explanationText = savedQuiz ? refText : course;
  const inspectCard = useMemo(() => {
    if (!inspect) return undefined;
    const direct = medicalCard(inspect);
    if (direct) return direct;
    for (const id of inspectIds) {
      const part = partMap.get(id);
      if (!part) continue;
      const card = medicalCard(part.name) ?? medicalCard(displayName(part.name, 'en'));
      if (card) return card;
    }
    return undefined;
  }, [inspect, inspectIds, partMap]);

  useEffect(() => {
    if (scroll.current) scroll.current.scrollTop = 0;
    setConfirm(false);
    setReviewing(false);
    setRecallInput('');
    setFoundIn3d(false);
  }, [lesson, phase, index]);

  // A footer button can be reused as Show answer when the phase changes.
  // Move keyboard focus to the prompt before another key can activate it.
  useLayoutEffect(() => {
    if (phase === 'learn' || (phase === 'quiz' && response)) return;
    const current = document.activeElement;
    if (current === document.body || current?.closest('.study-actions'))
      questionHeading.current?.focus({ preventScroll: true });
  }, [lesson, phase, index, response]);

  // Starting from Course returns focus to the Course tab, where Enter would open Course again.
  // Move it to the lab, unless the learner has already gone elsewhere.
  const panel = useRef<HTMLElement>(null);
  useEffect(() => {
    const frame = requestAnimationFrame(() => {
      const at = document.activeElement;
      if (at === document.body || at?.closest('.mode-tabs'))
        (questionHeading.current ?? panel.current)?.focus({ preventScroll: true });
    });
    return () => cancelAnimationFrame(frame);
  }, []);

  useEffect(() => {
    if (inspectIsTarget) setFoundIn3d(true);
  }, [inspectIsTarget]);

  const [viewTools, setViewTools] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const dragStart = useRef<number | null>(null);
  const swiped = useRef(false);

  useEffect(() => {
    setRecallInput('');
    const coarse = typeof window !== 'undefined' && window.matchMedia?.('(pointer: coarse)').matches;
    if (!coarse && phase === 'quiz' && !response && !!q?.correctIds?.length && recallMode && ready) {
      recallInputRef.current?.focus();
    }
  }, [lesson, phase, index, recallMode, ready, response, q]);

  useEffect(() => {
    if (response && !isResult) {
      result.current?.focus({ preventScroll: true });
      result.current?.scrollIntoView({ block: 'nearest' });
    }
  }, [response, isResult]);

  useEffect(() => {
    if (inspect) (inspectIsTarget ? task : selection).current?.scrollIntoView({ block: 'nearest' });
  }, [inspect, inspectIsTarget]);

  const seek = (i: number) => transition({ ...run, index: i });
  const goNext = () => {
    if (!last) seek(index + 1);
    else if (isLearn) transition(begin(lesson, 'quiz'));
    else transition({ ...run, phase: 'results' });
  };

  const phases = lesson.modules || !lesson.steps.length
    ? [
        { id: 'quiz', label: t('Quiz') },
        { id: 'results', label: t('Results') },
      ]
    : [
        { id: 'learn', label: t('Lab') },
        { id: 'quiz', label: t('Quiz') },
        { id: 'results', label: t('Results') },
      ];
  const activePhaseIdx = phases.findIndex((p) => p.id === phase);
  const targetNames = targets.map(({ label }) => anatomy(label) ?? label);
  const activeInspectKey = inspect.toLowerCase();
  const scope = drill?.scope ?? 'step';
  const drills = drill?.retryItems ?? (isLearn ? practiceItems(lesson, scope, maleOnly, index + 1) : []);
  const practiceButton = useRef<HTMLButtonElement>(null);
  const previousDrill = useRef<DrillState | null>(null);
  useEffect(() => {
    if (!drill && previousDrill.current) practiceButton.current?.focus();
    previousDrill.current = drill;
  }, [drill]);

  if (isLearn && drill) {
    const retry = drills.at(-1) === drill.item ? retryPractice(drill) : null;
    const open = (next: DrillState) => {
      const moved = next.item.labId !== lesson.id || next.item.step !== index + 1;
      changeDrill(next, moved ? practiceSession(next.item) : undefined);
    };
    return (
      <LandmarkPractice
        state={drill}
        items={drills}
        parts={partMap}
        visible={step.only}
        ready={ready}
        bodyContext={bodyContext}
        toggleContext={onToggleBodyContext}
        missedCount={retry?.retryItems?.length ?? 0}
        retryMissed={retry ? () => open(retry) : undefined}
        change={next => next ? open(advancePractice(drill, next)) : changeDrill(null)}
        pick={pickDrill}
        reset={onResetView}
      />
    );
  }

  const onward = nextUnit
    ? {
        label: newBlock ? t('Next block') : t('Next lab'),
        name: newBlock ? nextBlock?.title : nextUnit.title,
        run: () => (newBlock ? onLibrary(nextBlock?.id) : transition(begin(nextUnit))),
      }
    : onRoute
    ? { label: t('Back to course'), name: undefined, run: () => onLibrary() }
    : lesson.steps.length && !lesson.modules
      ? { label: t('Course quiz'), name: undefined, run: () => transition(begin(mixedSet(path), 'quiz')) }
      : null;
  const retryButton = (kind: 'primary' | 'quiet') => (
    <button
      className={kind}
      onClick={() =>
        transition(
          begin(
            lesson.id === 'mixed' && !missed.length ? mixedSet(path, (lesson.round ?? 0) + 1) : lesson,
            'quiz',
            0,
            missed.length ? missed : undefined,
          ),
        )
      }
    >
      <RotateCcw />{' '}
      {missed.length ? retryLabel(missed.length) : lesson.id === 'mixed' ? t('New course quiz') : t('Retake quiz')}
    </button>
  );

  const reportUrl = buildInaccuracyUrl({
    kind: 'lab', locale, phase,
    catalog: onRoute ? path : block?.labs, labId: referenced.id,
    index: isLearn ? index : questionIndex,
    recall: recallMode,
    review: reviewing && reviewStep ? stepIndex : undefined,
  });

  if (captioned(lesson)) {
    const shared = {
      title: course(lesson.title),
      panel,
      onLibrary: () => onLibrary(),
      onClose,
    };
    const credits = (
      <>
        <Sources lesson={lesson} />
        <a className="ref-link" href={reportUrl} target="_blank" rel="noopener noreferrer">{t('Report an inaccuracy')}</a>
      </>
    );
    if (isLearn) {
      const beats = step.beats!;
      const sum = (steps: typeof lesson.steps) => steps.reduce((n, s) => n + s.beats!.length, 0);
      const at = sum(lesson.steps.slice(0, index)) + beat;
      const total = sum(lesson.steps);
      const back = () => {
        if (beat) return onBeat(beat - 1);
        seek(index - 1);
        onBeat(lesson.steps[index - 1].beats!.length - 1, index - 1);
      };
      const path = lesson.steps.map((s, i): Stretch => ({
        name: course(s.short ?? s.title),
        filled: i < index ? 1 : i > index ? 0 : (beat + 1) / beats.length,
        now: i === index,
        go: () => { onPeek(null); seek(i); },
        peek: (on) => onPeek(on && i !== index ? s.highlight : null),
      }));
      return (
        <LabCaption
          {...shared}
          label={t('Lab')}
          place={t('{n} of {total}', { n: at + 1, total })}
          path={path}
          note={note}
          more={
            <>
              {step.cue && <p><b>{t('Try it')}</b>{course(step.cue)}</p>}
              {step.clinical && <p><b>{t('Clinical')}</b>{course(step.clinical)}</p>}
              <button onClick={onResetView} disabled={!ready}>{t('Reset view')}</button>
              {onToggleBodyContext && (
                <button aria-pressed={bodyContext} onClick={onToggleBodyContext}>
                  {bodyContext ? t('Hide orientation outlines') : t('Show orientation outlines')}
                </button>
              )}
              {onNames && (
                <button type="button" disabled={!ready} onClick={onNames}>
                  {t('Practice the names')}
                  <small style={{ display: 'block', color: 'var(--muted)' }}>
                    {t(lesson.id === 'ug-rotator-cuff' ? '{n} muscles · Unscored' : '{n} structures · Unscored', {
                      n: lesson.names!.length,
                    })}
                  </small>
                </button>
              )}
              <button onClick={() => transition(begin(lesson, 'quiz'))}>{t('Skip to quiz')}</button>
              {credits}
            </>
          }
          back={<button className="caption-arrow" disabled={!at} aria-label={t('Previous step')} onClick={back}><ArrowLeft /></button>}
          next={at === total - 1
            ? <button className="primary" disabled={!ready} onClick={onNames ?? goNext}>{onNames ? t('Practice the names') : t('Start the quiz')}</button>
            : <button className="primary caption-arrow" disabled={!ready} aria-label={t('Next')}
                onClick={onCaptionNext ?? (() => (beat < beats.length - 1 ? onBeat(beat + 1) : goNext()))}><ArrowRight /></button>}
        >
          <p className="caption-text" aria-live="polite">{course(beats[beat]?.text ?? '')}</p>
        </LabCaption>
      );
    }
    const marks = order.map((_, i): Mark => (attempts[i] ? (attempts[i].ok ? 'correct' : attempts[i].skipped ? 'skipped' : 'incorrect') : i === index ? 'now' : 'todo'));
    if (isResult) return (
      <LabCaption
        {...shared}
        label={t('Quiz results')}
        place={t('{n} answered', { n: count })}
        marks={marks}
        more={credits}
        next={
          <>
            {onward && <button key="onward" className={missed.length ? 'outline' : 'primary'} onClick={onward.run}>{onward.label} <ArrowRight /></button>}
            {(missed.length > 0 || !onward) && retryButton('primary')}
          </>
        }
      >
        <h2 ref={questionHeading} tabIndex={-1}>{t('{n} of {total} correct', { n: count - missed.length, total: count })}</h2>
        {missed.length > 0 && <p className="caption-hint">{skipped > 0 && t('{n} skipped', { n: skipped }) + '. '}{t('Open a missed question to see why, then retry.')}</p>}
        {missed.length > 0 ? (
          <div className="caption-choices">
            {missed.map((n) => (
              <button key={n} title={t('Go to this step in the lab')} onClick={() => transition(begin(lesson, 'learn', reviewIndex(lesson, n)))}>
                {course(lesson.questions[n].answer)}
              </button>
            ))}
          </div>
        ) : <p className="caption-hint">{t('You answered every question correctly.')}</p>}
      </LabCaption>
    );
    const onModel = !!q.correctIds?.length;
    return (
      <LabCaption
        {...shared}
        label={t('Quiz')}
        place={t('Question {step} of {total}', { step: index + 1, total: count })}
        marks={marks}
        next={response ? (
          last
            ? <button className="primary" disabled={!ready} onClick={goNext}>{t('See results')}</button>
            : <button className="primary caption-arrow" disabled={!ready} aria-label={t('Next')} onClick={goNext}><ArrowRight /></button>
        ) : (
          <>
            {!confirm && <button key="skip" className="name-mode" disabled={!ready} onClick={skip}>{t('Skip')}</button>}
            <button key="show" className="name-mode" disabled={!ready} onClick={() => (confirm ? answer(-1) : setConfirm(true))}>
              {confirm ? t('Show answer and count as missed') : t('Show answer')}
            </button>
          </>
        )}
      >
        {response ? (
          <div ref={result} tabIndex={-1} role="status">
            <p className={`caption-verdict ${response.ok ? 'correct' : 'incorrect'}`}>
              {response.ok ? <CheckCircle2 /> : <XCircle />}
              {response.ok ? t('Correct') : response.option === -1 ? t('Counted as missed') : t('Incorrect')}
              {!response.ok && response.option !== -1 && <span>{t('Your answer')} · {submitted(response)}</span>}
            </p>
            <p className="caption-text">{course(q.explanation)}</p>
          </div>
        ) : (
          <>
            <h2 ref={questionHeading} tabIndex={-1}>{onModel && recallMode ? course(recallPrompt(q)) : course(q.prompt)}</h2>
            {!onModel ? (
              <div className="caption-choices">
                {q.options?.map((choice, i) => (
                  <button key={choice} disabled={!ready} onClick={() => answer(i)}>{course(choice)}</button>
                ))}
              </div>
            ) : (
              <>
                {recallMode && (
                  <form className="recall-form" onSubmit={(e) => {
                    e.preventDefault();
                    if (ready && recallInput.trim()) answerRecall(recallInput);
                  }}>
                    <div className="recall-input-row">
                      <input ref={recallInputRef} type="text" value={recallInput} onChange={(e) => setRecallInput(e.target.value)}
                        placeholder={t('Structure name')} aria-label={recallNeedsSide(q.answer) ? t('Structure name and side') : t('Structure name')}
                        autoComplete="off" autoCorrect="off" autoCapitalize="none" enterKeyHint="done" spellCheck={false} disabled={!ready} />
                      <button className="primary" type="submit" disabled={!ready || !recallInput.trim()}>{t('Check')}</button>
                    </div>
                  </form>
                )}
                <p className="caption-hint">
                  {!recallMode && t('Tap it on the model.') + ' '}
                  <button type="button" disabled={!ready} onClick={() => onRecallMode(!recallMode)}>
                    {recallMode ? t('Select on the 3D model instead') : t('Type the name instead')}
                  </button>
                </p>
              </>
            )}
          </>
        )}
      </LabCaption>
    );
  }

  return (
    <aside ref={panel} tabIndex={-1} className={`study reader panel${phase === 'quiz' ? ' is-quiz' : ''}`} data-collapsed={collapsed} dir="ltr" lang={locale} aria-label={isLearn ? t('Lab') : isResult ? t('Quiz results') : t('Quiz')}
      onKeyDown={(event) => {
        // Enter and Space on a disclosure or link must not also advance the lab.
        if ((event.key === 'Enter' || event.key === ' ') && (event.target as Element).closest('summary, a'))
          event.stopPropagation();
      }}
    >
      <button
        type="button"
        className="detail-grip"
        aria-label={collapsed ? t('Expand study panel') : t('Collapse study panel')}
        aria-expanded={!collapsed}
        onPointerDown={(event) => {
          if (!event.isPrimary || event.button !== 0) return;
          event.currentTarget.setPointerCapture(event.pointerId);
          dragStart.current = event.clientY;
          swiped.current = false;
        }}
        onPointerUp={(event) => {
          if (!event.isPrimary || dragStart.current === null) return;
          const distance = dragStart.current - event.clientY;
          dragStart.current = null;
          if (Math.abs(distance) < 18) return;
          swiped.current = true;
          setCollapsed(distance < 0);
        }}
        onPointerCancel={() => { dragStart.current = null; }}
        onClick={(event) => {
          if (!swiped.current || event.detail === 0) setCollapsed((c) => !c);
          swiped.current = false;
        }}
      />
      <header className="panel-head">
        <button className="back-link" onClick={() => onLibrary()}>
          <ChevronLeft /> {t('Course')}
        </button>
        {!isResult && (
          <button
            type="button"
            className="view-tools-toggle"
            aria-expanded={viewTools || !!labMove}
            aria-controls="lab-view-tools"
            onClick={() => setViewTools(!viewTools)}
          >
            <SlidersHorizontal /> {t('Display')}
          </button>
        )}
        <Close label={isLearn ? t('Exit lab') : t('Exit quiz')} onClick={onClose} />
      </header>
      <div className="lesson-progress">
        <ol className="phase-stepper" aria-label={t('Lab stages')}>
          {phases.map((stage, i) => {
            // The quiz can be opened directly, so an earlier lab is not marked complete.
            const done = i < activePhaseIdx && stage.id !== 'learn';
            const current = i === activePhaseIdx;
            return (
              <li
                key={stage.id}
                className={`phase-step${current ? ' is-active' : ''}${done ? ' is-done' : ''}`}
                aria-current={current ? 'step' : undefined}
              >
                <span className="phase-badge" aria-hidden="true">
                  {done ? <Check /> : i + 1}
                </span>
                <span>{stage.label}</span>
              </li>
            );
          })}
        </ol>
        <div className="study-index">
          <span>
            {isLearn
              ? t('Step {step} of {total}', { step: index + 1, total: count })
              : isResult
                ? t('{n} answered', { n: count })
                : run.retry
                  ? t('Retry · Question {step} of {total}', { step: index + 1, total: count })
                  : t('Question {step} of {total}', { step: index + 1, total: count })}
          </span>
        </div>
        <div className="progress-line">
          {Array.from({ length: count }, (_, i) =>
            isLearn && !coarse ? (
              <button
                key={i}
                onClick={() => seek(i)}
                aria-label={t('Step {n}: {title}', { n: i + 1, title: course(lesson.steps[i].title) })}
                aria-current={i === index ? 'step' : undefined}
                className={i <= index ? 'done' : ''}
              />
            ) : (
              <i
                key={i}
                className={
                  isLearn ? (i <= index ? 'done' : '') : attempts[i] ? (attempts[i].ok ? 'correct' : attempts[i].skipped ? 'skipped' : 'incorrect') : index === i ? 'current' : ''
                }
              />
            ),
          )}
        </div>
      </div>
      {!isResult && (viewTools || labMove) && (
        <div className="lab-view-toolbar" id="lab-view-tools" role="toolbar" aria-label={t('Display options')}>
          <button type="button" onClick={onResetView} disabled={!ready} title={t('Restore the starting view')}>
            {!onWidenView && <RotateCcw />}
            <span>{t(onWidenView ? 'Close-up' : 'Reset view')}</span>
          </button>
          {onWidenView && (
            <button type="button" onClick={onWidenView} disabled={!ready}>
              {t('Wider view')}
            </button>
          )}
          {onToggleBodyContext && (
            <button
              type="button"
              aria-pressed={bodyContext}
              disabled={!ready}
              onClick={onToggleBodyContext}
              title={bodyContext ? t('Hide orientation outlines') : t('Show orientation outlines')}
            >
              <User />
              <span>{t('Body outline')}</span>
            </button>
          )}
          {onToggleLabMove && (
            <button
              type="button"
              className="lab-move-mobile"
              aria-pressed={labMove}
              disabled={!ready}
              onClick={onToggleLabMove}
              title={t('Move parts in this step (M)')}
            >
              <Move />
              <span>{labMove ? t('Done') : t('Move parts')}</span>
            </button>
          )}
        </div>
      )}
      <div className="reader-scroll" ref={scroll}>
        <div aria-live="polite" className="study-heading">
          <div className="study-caption">
            <span className="category">
              {lesson.modules
                ? isResult
                  ? course(lessonTitle(lesson))
                  : course(referenced.region)
                : !lesson.steps.length ? course(lessonTitle(lesson)) : t('Lab') + ' ' + labNumber(lesson.id) + ' · ' + course(lesson.title)}
            </span>
          </div>
          {earlier && (
            <p className="quiz-earlier">
              {t('You left this quiz at {place}.', { place: t('question {step} of {total}', {
                step: earlier.session.index + 1, total: earlier.session.order.length,
              }) })}{' '}
              <button type="button" disabled={!ready} onClick={() => transition(earlier.session, earlier.typed)}>
                {t('Resume')}
              </button>
            </p>
          )}
          <h2 ref={questionHeading} tabIndex={phase === 'learn' ? undefined : -1}>
            {isLearn
              ? course(step.title)
              : isResult
                ? t(locale !== 'en' && count === 1 ? '{n} of 1 correct' : '{n} of {total} correct', { n: count - missed.length, total: count })
                : recallMode && q.correctIds?.length
                  ? course(recallPrompt(q))
                  : questionText(q)}
          </h2>
          {!isLearn && !isResult && !response && (
            <p className="quiz-how">
              {!q.correctIds?.length
                ? t('Choose one answer.')
                : recallMode
                  ? t('Type the name of the highlighted structure.')
                  : t('Select it on the 3D model. Rotate first if you need to: your first selection is your answer.')}
            </p>
          )}
        </div>
        {isLearn ? (
          <div className="reading" key={index}>
            <p>{course(step.text)}</p>
            <section className="lab-task-card" aria-label={t('Try it')} ref={task}>
              <p className="lab-task-label" role="status">
                {foundIn3d ? (
                  <span className="task-status is-found">
                    <Check /> {t('Found')}
                  </span>
                ) : t('Try it')}
              </p>
              {step.cue && <p className="lab-task-primary">{course(step.cue)}</p>}
              {targetNames.length > 0 && (
                <p className="lab-highlight">
                  {t('Highlighted')}: <strong>{step.target ? course(step.target) : formatTargetSummary(targetNames, t)}</strong>
                </p>
              )}
            </section>
            {inspect && (
              <div className="lab-quick-card" ref={selection} aria-live="polite">
                <div className="quick-card-head">
                  <div>
                    <strong>{anatomy(inspect) ?? ui(inspect)}</strong>
                  </div>
                </div>
                <p className="quick-card-body">
                  {inspectCard ? refText(inspectCard.function ?? inspectCard.summary) :
                    t("Part of this step's anatomical view. Rotate or zoom to inspect its spatial relations.")}
                </p>
                {inspectCard?.clinical && (
                  <p className="quick-card-clinical">
                    <b>{t('Clinical:')}</b> {refText(inspectCard.clinical)}
                  </p>
                )}
                <button type="button" className="quick-restore-link" onClick={unselect}>
                  <X /> {t('Clear selection')}
                </button>
              </div>
            )}
            {step.clinical && (
              <div className="clinical-note">
                <b>{t('Clinical')}</b>
                <p>{course(step.clinical)}</p>
              </div>
            )}
            {last && (
              <div className="transfer">
                <b>{t('Before the quiz')}</b>
                <p>{course(connections[lesson.id])}</p>
                <details className="self-check">
                  <summary>
                    {t('Can you find these?')} <ChevronDown />
                  </summary>
                  <p className="self-check-lead">
                    {t('Rotate the model. Locate and explain each item before you start the quiz.')}
                  </p>
                  <ul>
                    {lesson.objectives.map((o) => (
                      <li key={o}>{course(o)}</li>
                    ))}
                  </ul>
                </details>
              </div>
            )}
            <div className="lab-extras">
              {drills.length > 0 && (
                <button ref={practiceButton} className="drill-launch" disabled={!ready}
                  onClick={() => changeDrill(practiceState(drills[0], 'step'))}>
                  <Crosshair />
                  <span>
                    {t('Practice this step')}
                    <small>{t(drills.length === 1 ? 'Not scored. Find the landmark without the highlight.' : 'Not scored. Find {n} landmarks without the highlight.', { n: drills.length })}</small>
                  </span>
                  <ChevronRight />
                </button>
              )}
              {targets.length + landmarks.length > 0 && (
                <details className="lab-structures">
                  <summary>
                    <span>{t('Structures in this view')} <small>{targets.length + landmarks.length}</small></span> <ChevronDown />
                  </summary>
                  <div className="structure-chips">
                    {[...targets, ...landmarks].map((group) => {
                      const pressed = activeInspectKey === group.label.toLowerCase();
                      return (
                        <button
                          key={group.label}
                          type="button"
                          className={`structure-chip${group.isTarget ? ' is-target' : ''}`}
                          aria-pressed={pressed}
                          disabled={!ready}
                          onClick={() => (pressed ? unselect() : onFocusIds(group.ids, group.label))}
                        >
                          {anatomy(group.label) ?? group.label}
                        </button>
                      );
                    })}
                  </div>
                </details>
              )}
              <details className="lab-about">
                <summary>
                  <span>{t('About this lab')}</span> <ChevronDown />
                </summary>
                <p>{course(lesson.summary)}</p>
                {lesson.objectives.length > 0 && (
                  <>
                    <b>{t('What you will learn')}</b>
                    <ul className="lab-goals-list">
                      {lesson.objectives.map((o) => (
                        <li key={o}>{course(o)}</li>
                      ))}
                    </ul>
                  </>
                )}
                {block && (
                  <button className="lab-context" onClick={() => onLibrary(block.id)}>
                    <BookOpen />
                    {t('Read block')} {ordinal(block.index)} · {course(block.title)}
                    <ChevronRight />
                  </button>
                )}
              </details>
              <Sources lesson={lesson} />
              <a className="ref-link" href={reportUrl} target="_blank" rel="noopener noreferrer">
                {t('Report an inaccuracy')}
              </a>
            </div>
          </div>
        ) : isResult ? (
          <>
            <p className="score-note">
              {missed.length
                ? (skipped > 0 ? t('{n} skipped', { n: skipped }) + '. ' : '') + t('Open a missed question to see why, then retry.')
                : run.retry
                  ? t('You answered every missed question correctly.')
                  : t('You answered every question correctly.')}
              {missed.length > 0 && lesson.id !== 'spotter' && ' ' + t('Missed questions are also saved in Course.')}
              {!missed.length && lesson.steps.length > 0 && ' ' + t('Course will show when this lab is due for review.')}
            </p>
            {[...order.keys()].sort((a, b) => Number(!!attempts[a]?.ok) - Number(!!attempts[b]?.ok)).map((i) => {
              const n = order[i];
              return (
              <details className="answer-review" key={n}>
                <summary>
                  {attempts[i].ok ? <CheckCircle2 className="good" /> : <XCircle className="bad" />}
                  <span>{answerText(lesson.questions[n].answer)}</span>
                  <ChevronDown />
                </summary>
                <strong>{questionText(lesson.questions[n])}</strong>
                {!attempts[i].ok && <p>{attempts[i].skipped ? t('Skipped') : attempts[i].option === -1 ? t('You asked for the answer.') : `${t('Your answer')} · ${submitted(attempts[i])}`}</p>}
                <p>{explanationText(lesson.questions[n].explanation)}</p>
                {(lesson.modules?.[n] ?? lesson).steps.length > 0 && (
                  <button
                    className="review-step"
                    onClick={() => {
                      const parent = lesson.modules?.[n] ?? lesson;
                      transition(
                        begin(
                          parent,
                          'learn',
                          reviewIndex(parent, parent.questions.indexOf(lesson.questions[n])),
                        ),
                      );
                    }}
                  >
                    <BookOpen />
                    {t('Go to this step in the lab')}
                    <ArrowRight />
                  </button>
                )}
              </details>
              );
            })}
            {!lesson.modules && lesson.sources.length > 0 && <Sources lesson={lesson} />}
            <a className="ref-link" href={reportUrl} target="_blank" rel="noopener noreferrer">
              {t('Report an inaccuracy')}
            </a>
          </>
        ) : (
          <>
            {q.correctIds?.length ? (
              !response && (
                <>
                  {recallMode ? (
                    <form
                      className="recall-form"
                      onSubmit={(e) => {
                        e.preventDefault();
                        if (!ready || !recallInput.trim()) return;
                        answerRecall(recallInput);
                      }}
                    >
                      <div className="recall-input-row">
                        <input
                          ref={recallInputRef}
                          type="text"
                          value={recallInput}
                          onChange={(e) => setRecallInput(e.target.value)}
                          placeholder={t('Structure name')}
                          aria-label={recallNeedsSide(q.answer) ? t('Structure name and side') : t('Structure name')}
                          autoComplete="off"
                          autoCorrect="off"
                          autoCapitalize="none"
                          enterKeyHint="done"
                          spellCheck={false}
                          disabled={!ready}
                        />
                        <button className="primary" type="submit" disabled={!ready || !recallInput.trim()}>
                          {t('Check')}
                        </button>
                      </div>
                    </form>
                  ) : null}
                  <button
                    type="button"
                    className="answer-mode"
                    disabled={!ready}
                    onClick={() => onRecallMode(!recallMode)}
                  >
                    {recallMode ? t('Select on the 3D model instead') : t('Type the name instead')}
                  </button>
                </>
              )
            ) : (
              <div className="options">
                {q.options?.map((choice, i) => (
                  <button
                    key={choice}
                    disabled={!!response || !ready}
                    className={
                      response
                        ? i === q.correctIndex
                          ? 'correct'
                          : i === response.option
                            ? 'incorrect'
                            : ''
                        : ''
                    }
                    onClick={() => answer(i)}
                  >
                    <span>{String.fromCharCode(i + 65)}</span>
                    {course(choice)}
                  </button>
                ))}
              </div>
            )}
            {response && (
              <div ref={result} tabIndex={-1} role="status" className={`feedback ${response.ok ? 'correct' : 'incorrect'}`}>
                <strong>
                  {response.ok ? <CheckCircle2 /> : <XCircle />}
                  {response.ok ? t('Correct') : response.option === -1 ? t('Counted as missed') : t('Incorrect')}
                </strong>
                {!response.ok && response.option !== -1 && <p className="your-answer">{t('Your answer')} · {submitted(response)}</p>}
                {!response.ok && <p className="right-answer">{t('Correct answer')} · <b>{answerText(q.answer)}</b></p>}
                {response.ok && <b>{answerText(q.answer)}</b>}
                <p>{explanationText(q.explanation)}</p>
                {reviewStep && (
                  <button className="outline review-3d" aria-pressed={reviewing} onClick={review}
                    title={reviewing ? undefined : t('Show the lab step that teaches this: {title}', { title: course(reviewStep.title) })}>
                    {reviewing ? t('Return to question') : t('Review in 3D')}
                  </button>
                )}
                {reviewing && reviewStep && (
                  <div ref={reviewText} className="lesson-review">
                    <b>
                      {q.correctIds?.length ? course(q.answer) : `${t('Step')} ${stepIndex + 1}`} · {course(reviewStep.title)}
                    </b>
                    <p>{course(reviewStep.text)}</p>
                    {reviewStep.cue && <p>{course(reviewStep.cue)}</p>}
                    {reviewStep.clinical && <p>{course(reviewStep.clinical)}</p>}
                  </div>
                )}
              </div>
            )}
            {response && (
              <>
                {referenced.sources.length > 0 && <Sources lesson={referenced} />}
                <a className="ref-link" href={reportUrl} target="_blank" rel="noopener noreferrer">
                  {t('Report an inaccuracy')}
                </a>
              </>
            )}
          </>
        )}
      </div>
      <footer className="study-actions">
        {isLearn ? (
          <>
            <div className="actions-row">
              <button
                className="outline"
                disabled={!index}
                aria-label={t('Previous step')}
                onClick={() => seek(index - 1)}
              >
                <ArrowLeft />
              </button>
              <button className="primary" onClick={goNext} disabled={!ready}>
                {last ? t('Start the quiz') : t('Next step')}
                <ArrowRight />
              </button>
            </div>
            {!last && (
              <button className="quiet" onClick={() => transition(begin(lesson, 'quiz'))}>
                {t('Skip to quiz')}
                <ChevronRight />
              </button>
            )}
          </>
        ) : isResult ? (
          <>
            {missed.length > 0 || !onward ? retryButton('primary') : null}
            {onward && (
              <button className={missed.length ? 'quiet' : 'primary'} onClick={onward.run}>
                <span>
                  {onward.label}
                  {onward.name && <span className="onward-name">: {course(onward.name)}</span>}
                </span>
                <ArrowRight />
              </button>
            )}
            {!missed.length && onward && retryButton('quiet')}
          </>
        ) : response ? (
          <button className="primary" disabled={!ready} onClick={goNext}>
            {last ? t('See results') : t('Next question')}
            <ArrowRight />
          </button>
        ) : (
          <div className="actions-row">
            <button className="outline show-answer" disabled={!ready} onClick={() => (confirm ? answer(-1) : setConfirm(true))}>
              {confirm ? t('Show answer and count as missed') : t('Show answer')}
            </button>
            {!confirm && <button className="outline" disabled={!ready} onClick={skip}>{t('Skip')}</button>}
          </div>
        )}
      </footer>
    </aside>
  );
}
