import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";
import { CardContent } from "../components/CardContent";
import { ChangeRequestSheet } from "../components/ChangeRequestSheet";
import { Button } from "../components/ui/Button";
import { Sheet } from "../components/ui/Dialog";
import type { CardRecord, Grade } from "../db/types";
import { scopeFromParams } from "../domain/labels";
import {
  inScope,
  isMistake,
  newCardsLeftToday,
  nextStudyCard,
  previewIntervals,
  queueCounts,
  type Scope,
} from "../domain/schedule";
import { formatInterval } from "../domain/time";
import { useStudyData, type StudyData } from "../hooks";
import { addExtraNewToday } from "../repos/preferences";
import { studyRepo } from "../repos/studyRepo";
import { decksPath, type StudyMode } from "./DecksScreen";

const GRADES: { grade: Grade; label: string; key: string; className: string }[] = [
  { grade: 1, label: "Again", key: "1", className: "bg-again" },
  { grade: 2, label: "Hard", key: "2", className: "bg-hard" },
  { grade: 3, label: "Good", key: "3", className: "bg-good" },
  { grade: 4, label: "Easy", key: "4", className: "bg-easy" },
];

const EXTRA_NEW_STEP = 10;

function isTyping(event: KeyboardEvent): boolean {
  const target = event.target as HTMLElement | null;
  return Boolean(target?.closest("input, textarea, select, [role=dialog]"));
}

/** Scrolls the answer into view when it starts below the visible area. */
function useRevealScroll(revealed: boolean) {
  const answerRef = useRef<HTMLDivElement>(null);
  const mainRef = useRef<HTMLElement>(null);
  useEffect(() => {
    const answer = answerRef.current;
    const main = mainRef.current;
    if (!revealed || !answer || !main) return;
    const offset = answer.getBoundingClientRect().top - main.getBoundingClientRect().top;
    if (offset > main.clientHeight * 0.6) answer.scrollIntoView({ block: "start" });
  }, [revealed]);
  return { answerRef, mainRef };
}

interface SessionFrameProps {
  exitTo: string;
  status: React.ReactNode;
  actions?: React.ReactNode;
  footer?: React.ReactNode;
  mainRef?: React.Ref<HTMLElement>;
  onMainClick?: () => void;
  children: React.ReactNode;
}

/** Full screen: a slim top bar, scrollable card, and the controls in thumb reach. */
function SessionFrame({
  exitTo,
  status,
  actions,
  footer,
  mainRef,
  onMainClick,
  children,
}: SessionFrameProps) {
  return (
    <div className="mx-auto flex h-dvh max-w-3xl flex-col">
      <header className="pt-safe flex min-h-12 shrink-0 items-center gap-1 border-b border-line px-2">
        <Link
          to={exitTo}
          aria-label="End session"
          className="flex size-11 items-center justify-center rounded-lg text-2xl text-muted"
        >
          ×
        </Link>
        <div className="min-w-0 flex-1 text-center text-sm">{status}</div>
        {actions}
      </header>
      <main
        ref={mainRef}
        onClick={onMainClick}
        className="min-h-0 flex-1 overflow-y-auto px-4 py-4"
      >
        {children}
      </main>
      {footer && (
        <footer className="shrink-0 border-t border-line bg-surface px-3 pt-3 pb-[max(0.75rem,env(safe-area-inset-bottom))]">
          {footer}
        </footer>
      )}
    </div>
  );
}

function IconButton(props: {
  label: string;
  onClick: () => void;
  disabled?: boolean;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      aria-label={props.label}
      onClick={props.onClick}
      disabled={props.disabled}
      className="flex size-11 items-center justify-center rounded-lg text-xl text-accent disabled:text-muted disabled:opacity-40"
    >
      {props.children}
    </button>
  );
}

function CardOptions(props: {
  card: CardRecord | null;
  onClose: () => void;
  onRequestChange: (card: CardRecord) => void;
  onSuspend?: (card: CardRecord) => void;
}) {
  const { card } = props;
  return (
    <Sheet open={card !== null} onOpenChange={(open) => !open && props.onClose()} title="This card">
      {card && (
        <div className="flex flex-col gap-2">
          <Button onClick={() => props.onRequestChange(card)}>Request a change</Button>
          {props.onSuspend && (
            <Button variant="danger" onClick={() => props.onSuspend?.(card)}>
              Suspend card
            </Button>
          )}
          <Link
            to={`/cards/${encodeURIComponent(card.id)}`}
            className="flex min-h-11 items-center justify-center rounded-lg font-medium text-accent"
          >
            Card details and history
          </Link>
          <p className="text-center text-xs text-muted">{card.id}</p>
        </div>
      )}
    </Sheet>
  );
}

/** The card on screen stays put until it is rated, even if the queue changes meanwhile. */
interface Shown {
  cardId: string;
  revealed: boolean;
}

function ScheduledSession({ data, scope }: { data: StudyData; scope: Scope }) {
  const navigate = useNavigate();
  const exitTo = decksPath(scope);
  const { model, scheduler, preferences, now } = data;
  const newLeft = newCardsLeftToday(model, preferences.newPerDay, preferences.extraNewToday);

  const [shown, setShown] = useState<Shown | null>(null);
  // After a write, the data it was based on is stale until the database answers again.
  const [staleData, setStaleData] = useState<StudyData | null>(null);
  const [undoStack, setUndoStack] = useState<{ reviewId: string; cardId: string }[]>([]);
  const [reviewed, setReviewed] = useState(0);
  const [options, setOptions] = useState<CardRecord | null>(null);
  const [changeFor, setChangeFor] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const fresh = data !== staleData;
  const next = useMemo(
    () => nextStudyCard(model, scope, now, newLeft),
    [model, scope, now, newLeft],
  );

  if (shown === null && fresh && next.kind === "card") {
    setShown({ cardId: next.card.id, revealed: false });
  }
  // The time a question appeared, for the review's duration.
  const shownAt = useRef(0);
  useEffect(() => {
    if (shown && !shown.revealed) shownAt.current = Date.now();
  }, [shown]);

  const card = shown ? (model.cards.find((entry) => entry.id === shown.cardId) ?? null) : null;
  const revealed = shown?.revealed ?? false;
  const { answerRef, mainRef } = useRevealScroll(revealed);

  const intervals = useMemo(
    () =>
      card && revealed
        ? previewIntervals(scheduler, card.id, model.progress.get(card.id), new Date())
        : null,
    [card, revealed, scheduler, model],
  );

  const reveal = useCallback(() => {
    setShown((current) => (current ? { ...current, revealed: true } : current));
  }, []);

  const rate = useCallback(
    async (grade: Grade) => {
      if (!shown?.revealed || busy) return;
      setBusy(true);
      try {
        const reviewId = await studyRepo.recordReview(
          shown.cardId,
          grade,
          Date.now() - shownAt.current,
        );
        setUndoStack((stack) => [...stack, { reviewId, cardId: shown.cardId }]);
        setReviewed((count) => count + 1);
        setStaleData(data);
        setShown(null);
      } finally {
        setBusy(false);
      }
    },
    [shown, busy, data],
  );

  const undo = useCallback(async () => {
    const last = undoStack[undoStack.length - 1];
    if (!last || busy) return;
    setBusy(true);
    try {
      await studyRepo.undoReview(last.reviewId);
      setUndoStack((stack) => stack.slice(0, -1));
      setReviewed((count) => Math.max(0, count - 1));
      setStaleData(data);
      setShown({ cardId: last.cardId, revealed: false });
    } finally {
      setBusy(false);
    }
  }, [undoStack, busy, data]);

  const suspend = async (target: CardRecord) => {
    setOptions(null);
    await studyRepo.setSuspended(target.id, true);
    setStaleData(data);
    if (shown?.cardId === target.id) setShown(null);
  };

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (isTyping(event) || event.metaKey || event.ctrlKey || event.altKey) return;
      if (event.key === " " || event.key === "Enter") {
        event.preventDefault();
        reveal();
      } else if (["1", "2", "3", "4"].includes(event.key)) {
        void rate(Number(event.key) as Grade);
      } else if (event.key === "u") {
        void undo();
      } else if (event.key === "Escape") {
        void navigate(exitTo);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [reveal, rate, undo, navigate, exitTo]);

  const counts = queueCounts(model, scope, now, newLeft);
  const status = (
    <span className="tabular" data-testid="queue-counts">
      <span className="text-easy">{counts.new} new</span>
      {" · "}
      <span className="text-again">{counts.learning} learning</span>
      {" · "}
      <span className="text-good">{counts.review} review</span>
    </span>
  );
  const actions = (
    <>
      <IconButton
        label="Undo last rating"
        onClick={() => void undo()}
        disabled={!undoStack.length || busy}
      >
        <svg
          viewBox="0 0 24 24"
          className="size-6"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
          aria-hidden="true"
        >
          <path d="M9 14 4 9l5-5" />
          <path d="M4 9h10.5a5.5 5.5 0 0 1 0 11H11" />
        </svg>
      </IconButton>
      <IconButton label="Card options" onClick={() => card && setOptions(card)} disabled={!card}>
        ⋯
      </IconButton>
    </>
  );
  const sheets = (
    <>
      <CardOptions
        card={options}
        onClose={() => setOptions(null)}
        onRequestChange={(target) => {
          setOptions(null);
          setChangeFor(target.id);
        }}
        onSuspend={(target) => void suspend(target)}
      />
      <ChangeRequestSheet cardId={changeFor} onClose={() => setChangeFor(null)} />
    </>
  );

  if (!card) {
    if (!fresh || next.kind === "card") {
      return (
        <SessionFrame exitTo={exitTo} status={status} actions={actions}>
          {null}
        </SessionFrame>
      );
    }
    const unseen = model.cards.filter(
      (entry) =>
        inScope(entry, scope) && !model.suspended.has(entry.id) && !model.progress.has(entry.id),
    ).length;
    return (
      <SessionFrame exitTo={exitTo} status={status} actions={actions}>
        <div className="flex flex-col items-center gap-3 pt-12 text-center">
          <h1 className="text-2xl font-bold">
            {next.kind === "wait" ? "Nothing due right now" : "All done for now"}
          </h1>
          {reviewed > 0 && (
            <p className="text-muted" data-testid="session-summary">
              You reviewed {reviewed} card{reviewed === 1 ? "" : "s"} in this session.
            </p>
          )}
          {next.kind === "wait" && (
            <p className="text-muted">
              A card you are learning is due again in{" "}
              {formatInterval(next.until.getTime() - now.getTime())}.
            </p>
          )}
          {unseen > 0 && newLeft === 0 && (
            <Button onClick={() => void addExtraNewToday(EXTRA_NEW_STEP, new Date())}>
              Study {Math.min(EXTRA_NEW_STEP, unseen)} more new cards today
            </Button>
          )}
          <Link to={exitTo} className="font-medium text-accent">
            Back to decks
          </Link>
        </div>
        {sheets}
      </SessionFrame>
    );
  }

  const footer = revealed ? (
    <div className="grid grid-cols-4 gap-2">
      {GRADES.map(({ grade, label, className }) => (
        <button
          key={grade}
          type="button"
          disabled={busy}
          onClick={() => void rate(grade)}
          className={`flex min-h-16 flex-col items-center justify-center rounded-xl font-semibold text-on-grade active:opacity-80 ${className}`}
        >
          <span>{label}</span>
          <span className="tabular text-xs font-normal opacity-90">
            {intervals ? formatInterval(intervals[grade]) : ""}
          </span>
        </button>
      ))}
    </div>
  ) : (
    <Button variant="primary" className="min-h-16 w-full text-lg" onClick={reveal}>
      Show answer
    </Button>
  );

  return (
    <SessionFrame
      exitTo={exitTo}
      status={status}
      actions={actions}
      footer={footer}
      mainRef={mainRef}
      onMainClick={revealed ? undefined : reveal}
    >
      <CardContent card={card} revealed={revealed} answerRef={answerRef} />
      {sheets}
    </SessionFrame>
  );
}

function shuffled<T>(items: T[]): T[] {
  const result = [...items];
  for (let index = result.length - 1; index > 0; index -= 1) {
    const other = Math.floor(Math.random() * (index + 1));
    [result[index], result[other]] = [result[other]!, result[index]!];
  }
  return result;
}

/** Goes through cards without recording anything, so the schedule is left as it is. */
function PracticeSession({
  data,
  scope,
  mistakesOnly,
}: {
  data: StudyData;
  scope: Scope;
  mistakesOnly: boolean;
}) {
  const exitTo = decksPath(scope);
  const { model } = data;
  const [queue, setQueue] = useState<string[]>(() =>
    shuffled(
      model.cards
        .filter(
          (card) =>
            inScope(card, scope) &&
            !model.suspended.has(card.id) &&
            (!mistakesOnly || isMistake(model.progress.get(card.id))),
        )
        .map((card) => card.id),
    ),
  );
  const [revealed, setRevealed] = useState(false);
  const [options, setOptions] = useState<CardRecord | null>(null);
  const [changeFor, setChangeFor] = useState<string | null>(null);
  const { answerRef, mainRef } = useRevealScroll(revealed);

  const card = model.cards.find((entry) => entry.id === queue[0]) ?? null;
  const advance = useCallback(
    (again: boolean) => {
      if (!revealed) return;
      setQueue((current) => {
        const [first, ...rest] = current;
        return again && first ? [...rest, first] : rest;
      });
      setRevealed(false);
    },
    [revealed],
  );

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (isTyping(event) || event.metaKey || event.ctrlKey || event.altKey) return;
      if (event.key === " " || event.key === "Enter") {
        event.preventDefault();
        setRevealed(true);
      } else if (event.key === "1") {
        advance(true);
      } else if (event.key === "2" || event.key === "3" || event.key === "4") {
        advance(false);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [advance]);

  const status = (
    <span className="tabular" data-testid="queue-counts">
      {mistakesOnly ? "Mistakes" : "Practice"} · {queue.length} left
    </span>
  );
  const actions = (
    <IconButton label="Card options" onClick={() => card && setOptions(card)} disabled={!card}>
      ⋯
    </IconButton>
  );

  if (!card) {
    return (
      <SessionFrame exitTo={exitTo} status={status}>
        <div className="flex flex-col items-center gap-3 pt-12 text-center">
          <h1 className="text-2xl font-bold">Practice complete</h1>
          <p className="text-muted">Practice does not change when cards are due.</p>
          <Link to={exitTo} className="font-medium text-accent">
            Back to decks
          </Link>
        </div>
      </SessionFrame>
    );
  }

  const footer = revealed ? (
    <div className="grid grid-cols-2 gap-2">
      <button
        type="button"
        onClick={() => advance(true)}
        className="min-h-16 rounded-xl bg-again font-semibold text-on-grade"
      >
        Again
      </button>
      <button
        type="button"
        onClick={() => advance(false)}
        className="min-h-16 rounded-xl bg-good font-semibold text-on-grade"
      >
        Got it
      </button>
    </div>
  ) : (
    <Button variant="primary" className="min-h-16 w-full text-lg" onClick={() => setRevealed(true)}>
      Show answer
    </Button>
  );

  return (
    <SessionFrame
      exitTo={exitTo}
      status={status}
      actions={actions}
      footer={footer}
      mainRef={mainRef}
      onMainClick={revealed ? undefined : () => setRevealed(true)}
    >
      <CardContent card={card} revealed={revealed} answerRef={answerRef} />
      <CardOptions
        card={options}
        onClose={() => setOptions(null)}
        onRequestChange={(target) => {
          setOptions(null);
          setChangeFor(target.id);
        }}
      />
      <ChangeRequestSheet cardId={changeFor} onClose={() => setChangeFor(null)} />
    </SessionFrame>
  );
}

function modeOf(value: string | null): StudyMode {
  return value === "practice" || value === "mistakes" ? value : "study";
}

export function StudyScreen() {
  const [params] = useSearchParams();
  const data = useStudyData(15_000);
  const scopeKey = params.toString();
  const scope = useMemo(() => scopeFromParams(new URLSearchParams(scopeKey)), [scopeKey]);
  const mode = modeOf(params.get("mode"));

  if (!data) {
    return (
      <SessionFrame exitTo={decksPath(scope)} status="Loading">
        {null}
      </SessionFrame>
    );
  }
  if (mode === "study") return <ScheduledSession data={data} scope={scope} />;
  // Practice keeps its own queue, so it starts once the data has loaded and is not rebuilt.
  return <PracticeSession data={data} scope={scope} mistakesOnly={mode === "mistakes"} />;
}
