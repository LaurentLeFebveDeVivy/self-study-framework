import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import { ChangeRequestBox } from "./ChangeRequestBox";
import { courseLabel } from "./DeckList";
import { Markdown } from "./Markdown";
import type { Card, Rating, StudyScope } from "./types";

const RATINGS: { rating: Rating; label: string; key: string; hint: string; cls: string }[] = [
  { rating: 0, label: "Again", key: "1", hint: "forgot — retry in 10 min", cls: "again" },
  { rating: 1, label: "Hard", key: "2", hint: "barely", cls: "hard" },
  { rating: 2, label: "Good", key: "3", hint: "recalled", cls: "good" },
  { rating: 3, label: "Easy", key: "4", hint: "trivial", cls: "easy" },
];

interface Props {
  scope: StudyScope;
  onExit: () => void;
  onChanged?: () => void;
}

export function StudyView({ scope, onExit, onChanged }: Props) {
  const [queue, setQueue] = useState<Card[] | null>(null);
  const [done, setDone] = useState(0);
  const [revealed, setRevealed] = useState(false);
  const [results, setResults] = useState<{ correct: number; wrong: number }>({ correct: 0, wrong: 0 });
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.studyQueue(scope, 50).then(setQueue).catch((e) => setError(String(e)));
  }, [scope]);

  const current = queue?.[0] ?? null;

  const rate = useCallback(
    async (rating: Rating) => {
      if (!current || !queue) return;
      try {
        await api.review(current.id, rating);
      } catch (e) {
        setError(String(e));
        return;
      }
      setRevealed(false);
      setDone((d) => d + 1);
      setResults((r) =>
        rating === 0 ? { ...r, wrong: r.wrong + 1 } : { ...r, correct: r.correct + 1 }
      );
      // A forgotten card comes back at the end of this session.
      setQueue(rating === 0 ? [...queue.slice(1), current] : queue.slice(1));
    },
    [current, queue]
  );

  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      if (target && (target.tagName === "TEXTAREA" || target.tagName === "INPUT")) return;
      if (e.key === " " || e.key === "Enter") {
        e.preventDefault();
        if (!revealed) setRevealed(true);
      } else if (revealed && ["1", "2", "3", "4"].includes(e.key)) {
        rate((Number(e.key) - 1) as Rating);
      } else if (e.key === "Escape") {
        onExit();
      }
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [revealed, rate, onExit]);

  if (error) {
    return (
      <div className="study-empty">
        <p className="error">{error}</p>
        <button onClick={onExit}>Back to decks</button>
      </div>
    );
  }
  if (queue === null) return <div className="study-empty">Loading…</div>;

  if (!current) {
    return (
      <div className="study-empty">
        <h2>{done > 0 ? "Session complete 🎉" : "Nothing to study"}</h2>
        {done > 0 ? (
          <p>
            {done} reviews — {results.correct} recalled, {results.wrong} forgotten.
          </p>
        ) : (
          <p>No cards match this selection right now. Try another mode or come back later.</p>
        )}
        <button onClick={onExit}>Back to decks</button>
      </div>
    );
  }

  const total = done + queue.length;
  const scopeLabel = [
    scope.course ? courseLabel(scope.course) : "All courses",
    scope.chapter,
    scope.section,
  ].filter(Boolean).join(" · ");

  return (
    <div className="study">
      <div className="study-header">
        <button className="link" onClick={onExit}>← exit (Esc)</button>
        <span className="scope">{scopeLabel} · mode: {scope.mode}</span>
        <span className="progress-text">{done} / {total}</span>
      </div>
      <div className="progress-bar">
        <div className="progress-fill" style={{ width: `${(done / Math.max(total, 1)) * 100}%` }} />
      </div>

      <div className="card-panel">
        <div className="card-meta">
          <span className={`chip kind kind-${current.kind}`}>{current.kind}</span>
          {current.section && <span className="chip">{current.section}</span>}
          {current.source && <span className="chip source" title="Grounded in this chapter section">§{current.source}</span>}
          {current.tags.map((t) => (
            <span key={t} className="chip tag">{t}</span>
          ))}
          {current.lapses > 0 && <span className="chip lapse">{current.lapses}× forgotten</span>}
          {current.card_uid && <span className="chip uid">{current.card_uid}</span>}
        </div>
        <Markdown className="question" text={current.question} />
        {current.kind === "explain" && !revealed && (
          <p className="muted explain-hint">Explain it out loud, then compare with the points on the back.</p>
        )}
        {revealed ? (
          <>
            <hr />
            <Markdown className="answer" text={current.answer} />
            <ChangeRequestBox card={current} onSaved={onChanged} />
          </>
        ) : (
          <button className="reveal" onClick={() => setRevealed(true)}>
            Show answer <kbd>space</kbd>
          </button>
        )}
      </div>

      {revealed && (
        <div className="ratings">
          {RATINGS.map((r) => (
            <button key={r.rating} className={`rating ${r.cls}`} onClick={() => rate(r.rating)}>
              <span className="rating-label">{r.label}</span>
              <span className="rating-hint">{r.hint}</span>
              <kbd>{r.key}</kbd>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
