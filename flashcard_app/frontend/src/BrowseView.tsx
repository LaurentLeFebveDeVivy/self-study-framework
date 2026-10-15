import { Fragment, useEffect, useState } from "react";
import { api } from "./api";
import { ChangeRequestBox } from "./ChangeRequestBox";
import { courseLabel } from "./DeckList";
import { Markdown } from "./Markdown";
import type { Card, ChapterInfo } from "./types";

interface Props {
  chapters: ChapterInfo[];
  onChanged?: () => void;
}

function fmtDate(iso: string | null): string {
  if (!iso) return "—";
  return new Date(iso).toLocaleString(undefined, {
    year: "2-digit", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit",
  });
}

export function BrowseView({ chapters, onChanged }: Props) {
  const [course, setCourse] = useState("");
  const [chapter, setChapter] = useState("");
  const [section, setSection] = useState("");
  const [search, setSearch] = useState("");
  const [cards, setCards] = useState<Card[]>([]);
  const [expanded, setExpanded] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  const courses = Array.from(new Set(chapters.map((c) => c.course)));
  const courseChapters = chapters.filter((c) => !course || c.course === course);
  const sections = courseChapters.find((c) => c.chapter === chapter)?.sections ?? [];

  useEffect(() => {
    const t = setTimeout(() => {
      api
        .cards({
          course: course || undefined,
          chapter: chapter || undefined,
          section: section || undefined,
          search: search || undefined,
        })
        .then(setCards)
        .catch((e) => setError(String(e)));
    }, 200);
    return () => clearTimeout(t);
  }, [course, chapter, section, search]);

  const toggleSuspend = async (card: Card) => {
    await api.suspend(card.id, !card.suspended);
    setCards((cs) => cs.map((c) => (c.id === card.id ? { ...c, suspended: !card.suspended } : c)));
  };

  return (
    <div className="browse">
      <div className="browse-filters">
        {courses.length > 1 && (
          <select value={course} onChange={(e) => { setCourse(e.target.value); setChapter(""); setSection(""); }}>
            <option value="">All courses</option>
            {courses.map((c) => (
              <option key={c} value={c}>{courseLabel(c)}</option>
            ))}
          </select>
        )}
        <select value={chapter} onChange={(e) => { setChapter(e.target.value); setSection(""); }}>
          <option value="">All chapters</option>
          {courseChapters.map((c) => (
            <option key={`${c.course}/${c.chapter}`} value={c.chapter}>
              {String(c.chapter_no).padStart(2, "0")} · {c.chapter}
            </option>
          ))}
        </select>
        <select value={section} onChange={(e) => setSection(e.target.value)} disabled={!chapter}>
          <option value="">All sections</option>
          {sections.map((s) => (
            <option key={s.section} value={s.section}>{s.section}</option>
          ))}
        </select>
        <input
          type="search"
          placeholder="Search question / answer / tags / id…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        <span className="counts">{cards.length} cards</span>
      </div>
      {error && <p className="error">{error}</p>}

      <table className="card-table">
        <thead>
          <tr>
            <th>Question</th>
            <th>Section</th>
            <th>Kind</th>
            <th>Due</th>
            <th>Last visit</th>
            <th>Last</th>
            <th>Interval</th>
            <th>Lapses</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          {cards.map((c) => (
            <Fragment key={c.id}>
              <tr
                className={c.suspended ? "suspended" : ""}
                onClick={() => setExpanded(expanded === c.id ? null : c.id)}
              >
                <td className="q-cell">{c.question.split("\n")[0]}</td>
                <td>{c.section}{c.source ? ` (§${c.source})` : ""}</td>
                <td><span className={`chip kind kind-${c.kind}`}>{c.kind}</span></td>
                <td>{fmtDate(c.due_at)}</td>
                <td>{fmtDate(c.last_reviewed_at)}</td>
                <td>
                  {c.last_correct === null ? "—" : c.last_correct ? "✓" : "✗"}
                </td>
                <td>{c.interval_days}d</td>
                <td>{c.lapses}</td>
                <td>
                  <button
                    className="link"
                    onClick={(e) => { e.stopPropagation(); toggleSuspend(c); }}
                  >
                    {c.suspended ? "unsuspend" : "suspend"}
                  </button>
                </td>
              </tr>
              {expanded === c.id && (
                <tr className="detail-row">
                  <td colSpan={9}>
                    {c.card_uid && <div className="muted small">{c.card_uid} · {c.source_file}</div>}
                    <Markdown className="question" text={c.question} />
                    <hr />
                    <Markdown className="answer" text={c.answer} />
                    <ChangeRequestBox card={c} onSaved={onChanged} />
                  </td>
                </tr>
              )}
            </Fragment>
          ))}
        </tbody>
      </table>
    </div>
  );
}
