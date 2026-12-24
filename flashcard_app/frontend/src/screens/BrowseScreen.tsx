import { useDeferredValue, useState } from "react";
import { Link } from "react-router";
import { ScreenHeader } from "../components/AppShell";
import { fullCourseLabel } from "../domain/labels";
import { cardStatus, isMistake, type StudyModel } from "../domain/schedule";
import { useStudyData } from "../hooks";
import type { CardRecord } from "../db/types";

const FILTERS = {
  all: "All cards",
  new: "New",
  learning: "Learning",
  review: "In review",
  mistakes: "Recent mistakes",
  suspended: "Suspended",
} as const;
type Filter = keyof typeof FILTERS;

const SHOWN_LIMIT = 200;

function matchesFilter(model: StudyModel, card: CardRecord, filter: Filter): boolean {
  const progress = model.progress.get(card.id);
  switch (filter) {
    case "all":
      return true;
    case "suspended":
      return model.suspended.has(card.id);
    case "mistakes":
      return isMistake(progress);
    default:
      return cardStatus(progress) === filter;
  }
}

function matchesSearch(card: CardRecord, words: string[]): boolean {
  const haystack =
    `${card.question}\n${card.answer}\n${card.tags.join(" ")}\n${card.id}\n${card.section}`.toLowerCase();
  return words.every((word) => haystack.includes(word));
}

/** A one-line preview: the question without markdown symbols. */
function plainQuestion(card: CardRecord): string {
  return (card.question.split("\n")[0] ?? "").replace(/[`*_$]/g, "");
}

export function BrowseScreen() {
  const data = useStudyData();
  const [query, setQuery] = useState("");
  const [course, setCourse] = useState("");
  const [filter, setFilter] = useState<Filter>("all");
  const deferredQuery = useDeferredValue(query);

  if (!data) return <ScreenHeader title="Browse" />;
  const { model } = data;
  const courses = new Map(model.cards.map((card) => [card.course, card.deck_file]));
  const words = deferredQuery.toLowerCase().split(/\s+/).filter(Boolean);
  const results = model.cards.filter(
    (card) =>
      (!course || card.course === course) &&
      matchesFilter(model, card, filter) &&
      matchesSearch(card, words),
  );

  return (
    <>
      <ScreenHeader title="Browse" />
      <main className="flex flex-col gap-3 px-3">
        <input
          type="search"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="Search questions, answers, tags"
          aria-label="Search cards"
          autoCorrect="off"
          autoCapitalize="none"
          className="min-h-11 rounded-lg border border-line bg-surface px-3"
        />
        <div className="grid grid-cols-2 gap-2">
          <select
            aria-label="Course"
            value={course}
            onChange={(event) => setCourse(event.target.value)}
            className="min-h-11 rounded-lg border border-line bg-surface px-2"
          >
            <option value="">All courses</option>
            {[...courses].map(([name, deckFile]) => (
              <option key={name} value={name}>
                {fullCourseLabel(name, deckFile)}
              </option>
            ))}
          </select>
          <select
            aria-label="Status"
            value={filter}
            onChange={(event) => setFilter(event.target.value as Filter)}
            className="min-h-11 rounded-lg border border-line bg-surface px-2"
          >
            {Object.entries(FILTERS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </div>
        <p className="text-sm text-muted" data-testid="browse-count">
          {results.length} card{results.length === 1 ? "" : "s"}
          {results.length > SHOWN_LIMIT ? `, showing the first ${SHOWN_LIMIT}` : ""}
        </p>
        <ul className="flex flex-col overflow-hidden rounded-xl border border-line bg-surface">
          {results.slice(0, SHOWN_LIMIT).map((card) => (
            <li key={card.id} className="border-b border-line last:border-b-0">
              <Link
                to={`/cards/${encodeURIComponent(card.id)}`}
                className="flex min-h-14 flex-col justify-center px-4 py-2 active:bg-field"
              >
                <span className="line-clamp-2">{plainQuestion(card)}</span>
                <span className="text-xs text-muted">
                  {card.id}
                  {model.suspended.has(card.id) ? " · suspended" : ""}
                </span>
              </Link>
            </li>
          ))}
        </ul>
      </main>
    </>
  );
}
