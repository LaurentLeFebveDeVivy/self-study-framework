import { useState } from "react";
import { api } from "./api";
import type { ChapterInfo, Counts, IngestResult, StudyMode, StudyScope } from "./types";

interface Props {
  chapters: ChapterInfo[];
  onStudy: (scope: StudyScope) => void;
  onIngested: () => void;
}

const MODES: { mode: StudyMode; label: string; count: (c: Counts) => number }[] = [
  { mode: "due", label: "Due", count: (c) => c.due },
  { mode: "new", label: "New", count: (c) => c.new },
  { mode: "wrong", label: "Wrong", count: (c) => c.wrong },
  { mode: "all", label: "Cram all", count: (c) => c.total },
];

function ModeButtons({ counts, onStudy, course, chapter, section }: {
  counts: Counts;
  onStudy: (scope: StudyScope) => void;
  course?: string;
  chapter?: string;
  section?: string;
}) {
  return (
    <span className="mode-buttons">
      {MODES.map(({ mode, label, count }) => {
        const n = count(counts);
        return (
          <button
            key={mode}
            className={`mode mode-${mode}`}
            disabled={n === 0}
            title={`Study ${label.toLowerCase()} cards`}
            onClick={() => onStudy({ mode, course, chapter, section })}
          >
            {label} {n > 0 ? n : ""}
          </button>
        );
      })}
    </span>
  );
}

function sumCounts(items: Counts[]): Counts {
  return items.reduce(
    (acc, c) => ({ total: acc.total + c.total, new: acc.new + c.new, due: acc.due + c.due, wrong: acc.wrong + c.wrong }),
    { total: 0, new: 0, due: 0, wrong: 0 },
  );
}

export const courseLabel = (course: string) => course.replace(/_/g, " ");

export function DeckList({ chapters, onStudy, onIngested }: Props) {
  const [ingesting, setIngesting] = useState(false);
  const [ingestMsg, setIngestMsg] = useState<string | null>(null);
  const [open, setOpen] = useState<Record<string, boolean>>({});

  const ingest = async () => {
    setIngesting(true);
    setIngestMsg(null);
    try {
      const r: IngestResult = await api.ingest();
      let msg = `Ingested: ${r.added} added, ${r.updated} updated, ${r.unchanged} unchanged.`;
      if (r.errors.length) msg += ` Errors: ${r.errors.join(" | ")}`;
      setIngestMsg(msg);
      onIngested();
    } catch (e) {
      setIngestMsg(String(e));
    } finally {
      setIngesting(false);
    }
  };

  // Group chapters by course, preserving the backend's (course, chapter_no) order.
  const courses: { course: string; chapters: ChapterInfo[] }[] = [];
  for (const ch of chapters) {
    const last = courses[courses.length - 1];
    if (last && last.course === ch.course) last.chapters.push(ch);
    else courses.push({ course: ch.course, chapters: [ch] });
  }

  return (
    <div className="decks">
      <div className="decks-toolbar">
        <button onClick={ingest} disabled={ingesting}>
          {ingesting ? "Ingesting…" : "⟳ Ingest content/flashcards/"}
        </button>
        {ingestMsg && <span className="ingest-msg">{ingestMsg}</span>}
      </div>

      {chapters.length === 0 && (
        <p className="empty">
          No cards yet. Put decks in <code>content/flashcards/&lt;course&gt;/</code> and
          click <em>Ingest</em>, or run <code>make ingest</code>.
        </p>
      )}

      {courses.map(({ course, chapters: chs }) => (
        <div key={course} className="course">
          <div className="course-row">
            <h2 className="course-name">{courseLabel(course)}</h2>
            <span className="counts">{chs.length} chapters · {sumCounts(chs).total} cards</span>
            <ModeButtons counts={sumCounts(chs)} course={course} onStudy={onStudy} />
          </div>

          {chs.map((ch) => {
            const key = `${ch.course}/${ch.chapter}`;
            return (
              <div key={key} className="chapter">
                <div className="chapter-row">
                  <button
                    className="link chapter-name"
                    onClick={() => setOpen((o) => ({ ...o, [key]: !o[key] }))}
                  >
                    {open[key] ? "▾" : "▸"} {String(ch.chapter_no).padStart(2, "0")} · {ch.chapter}
                  </button>
                  <span className="counts">
                    {ch.total} cards · {ch.due} due · {ch.new} new · {ch.wrong} wrong
                  </span>
                  <ModeButtons counts={ch} course={ch.course} chapter={ch.chapter} onStudy={onStudy} />
                </div>
                {open[key] && (
                  <div className="sections">
                    {ch.sections.map((s) => (
                      <div key={s.section} className="section-row">
                        <span className="section-name">{s.section || "(no section)"}</span>
                        <span className="counts">
                          {s.total} · {s.due} due · {s.new} new · {s.wrong} wrong
                        </span>
                        <ModeButtons
                          counts={s}
                          course={ch.course}
                          chapter={ch.chapter}
                          section={s.section}
                          onStudy={onStudy}
                        />
                      </div>
                    ))}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      ))}
    </div>
  );
}
