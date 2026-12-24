import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { ScreenHeader } from "../components/AppShell";
import { Button } from "../components/ui/Button";
import { Sheet } from "../components/ui/Dialog";
import { chapterLabel, courseLabel, scopeParams, topicLabel } from "../domain/labels";
import {
  countScope,
  inScope,
  isMistake,
  newCardsLeftToday,
  type Scope,
  type ScopeCounts,
  type StudyModel,
} from "../domain/schedule";
import { useStudyData, useSyncState } from "../hooks";

export type StudyMode = "study" | "practice" | "mistakes";

export function studyPath(scope: Scope, mode: StudyMode): string {
  const params = scopeParams(scope);
  params.set("mode", mode);
  return `/study?${params.toString()}`;
}

export function decksPath(scope: Scope): string {
  if (scope.course === undefined) return "/";
  if (scope.chapter === undefined) return `/decks/${encodeURIComponent(scope.course)}`;
  return `/decks/${encodeURIComponent(scope.course)}/${scope.chapter}`;
}

interface Child {
  key: string;
  title: string;
  /** The topic a course is grouped under, if any. */
  topic?: string | undefined;
  scope: Scope;
  /** Courses and chapters open their own screen. Sections open a menu. */
  link: boolean;
}

function childrenOf(model: StudyModel, scope: Scope): Child[] {
  const seen = new Map<string, Child>();
  for (const card of model.cards) {
    if (!inScope(card, scope)) continue;
    if (scope.course === undefined) {
      seen.set(card.course, {
        key: card.course,
        title: courseLabel(card.course),
        topic: topicLabel(card.deck_file),
        scope: { course: card.course },
        link: true,
      });
    } else if (scope.chapter === undefined) {
      seen.set(String(card.chapter_no), {
        key: String(card.chapter_no),
        title: chapterLabel(card.chapter_no, card.chapter_title),
        scope: { course: card.course, chapter: card.chapter_no },
        link: true,
      });
    } else {
      seen.set(card.section, {
        key: card.section,
        title: card.section || "No section",
        scope: { ...scope, section: card.section },
        link: false,
      });
    }
  }
  // Cards are in deck order, so insertion order is topic, course, chapter and section order.
  return [...seen.values()];
}

function mistakesIn(model: StudyModel, scope: Scope): number {
  return model.cards.filter(
    (card) =>
      inScope(card, scope) &&
      !model.suspended.has(card.id) &&
      isMistake(model.progress.get(card.id)),
  ).length;
}

function CountsLine({ counts, newToday }: { counts: ScopeCounts; newToday: number }) {
  return (
    <span className="tabular text-sm text-muted">
      <span className={counts.due > 0 ? "font-semibold text-ink" : ""}>{counts.due} due</span>
      {" · "}
      {newToday} new
      {" · "}
      {counts.total} cards
    </span>
  );
}

interface ScopeMenuProps {
  open: { title: string; scope: Scope } | null;
  model: StudyModel;
  newLeft: number;
  now: Date;
  onClose: () => void;
}

function ScopeMenu({ open, model, newLeft, now, onClose }: ScopeMenuProps) {
  const navigate = useNavigate();
  if (!open) return null;
  const counts = countScope(model, open.scope, now);
  const studyable = counts.due + Math.min(newLeft, counts.unseen);
  const mistakes = mistakesIn(model, open.scope);
  const go = (mode: StudyMode) => {
    onClose();
    void navigate(studyPath(open.scope, mode));
  };
  return (
    <Sheet open onOpenChange={(next) => !next && onClose()} title={open.title}>
      <div className="flex flex-col gap-2">
        <Button variant="primary" disabled={studyable === 0} onClick={() => go("study")}>
          Study {studyable} due and new
        </Button>
        <Button disabled={counts.total - counts.suspended === 0} onClick={() => go("practice")}>
          Practice all {counts.total - counts.suspended} cards
        </Button>
        <Button disabled={mistakes === 0} onClick={() => go("mistakes")}>
          Practice {mistakes} recent mistake{mistakes === 1 ? "" : "s"}
        </Button>
        <p className="text-sm text-muted">
          Practice shuffles the cards and leaves the schedule as it is.
        </p>
      </div>
    </Sheet>
  );
}

function EmptyState() {
  const sync = useSyncState();
  return (
    <div className="mx-3 rounded-xl border border-line bg-surface p-4">
      <h2 className="text-lg font-semibold">No cards yet</h2>
      {sync.paired ? (
        <p className="mt-1 text-muted">
          Cards arrive from the Mac when this device syncs. Make sure the Mac is awake and on the
          same network, then tap the sync status above.
        </p>
      ) : (
        <>
          <p className="mt-1 text-muted">Pair this device with the Mac to load your decks.</p>
          <Link
            to="/settings"
            className="mt-3 flex min-h-11 items-center justify-center rounded-lg bg-accent font-semibold text-on-accent"
          >
            Pair this device
          </Link>
        </>
      )}
    </div>
  );
}

export function DecksScreen() {
  const params = useParams();
  const data = useStudyData();
  const navigate = useNavigate();
  const [menu, setMenu] = useState<{ title: string; scope: Scope } | null>(null);

  const scope: Scope = {};
  if (params.course !== undefined) scope.course = params.course;
  if (params.chapter !== undefined) scope.chapter = Number(params.chapter);

  if (!data) return <ScreenHeader title="Flashcards" />;
  const { model, preferences, now } = data;
  const newLeft = newCardsLeftToday(model, preferences.newPerDay, preferences.extraNewToday);

  const firstCard = model.cards.find((card) => inScope(card, scope));
  let title = "Flashcards";
  let back: { to: string; label: string } | undefined;
  if (scope.course !== undefined) {
    title = courseLabel(scope.course);
    back = { to: "/", label: "all courses" };
  }
  if (scope.chapter !== undefined) {
    title = firstCard ? chapterLabel(firstCard.chapter_no, firstCard.chapter_title) : "Chapter";
    back = { to: decksPath({ course: scope.course! }), label: courseLabel(scope.course!) };
  }

  if (model.cards.length === 0 || !firstCard) {
    return (
      <>
        <ScreenHeader title={title} back={back} />
        <EmptyState />
      </>
    );
  }

  const counts = countScope(model, scope, now);
  const newToday = Math.min(newLeft, counts.unseen);
  const studyable = counts.due + newToday;

  return (
    <>
      <ScreenHeader title={title} back={back} />
      <main className="flex flex-col gap-3 px-3">
        <section className="rounded-xl border border-line bg-surface p-4" aria-label="Today">
          <div className="flex items-baseline gap-6">
            <p>
              <span className="tabular block text-3xl font-bold" data-testid="due-count">
                {counts.due}
              </span>
              <span className="text-sm text-muted">due</span>
            </p>
            <p>
              <span className="tabular block text-3xl font-bold" data-testid="new-count">
                {newToday}
              </span>
              <span className="text-sm text-muted">new today</span>
            </p>
          </div>
          <div className="mt-4 flex gap-2">
            <Button
              variant="primary"
              className="min-h-12 flex-1 text-lg"
              disabled={studyable === 0}
              onClick={() => void navigate(studyPath(scope, "study"))}
            >
              {studyable === 0 ? "All done for today" : "Study"}
            </Button>
            <Button className="min-h-12" onClick={() => setMenu({ title, scope })}>
              More
            </Button>
          </div>
          {studyable === 0 && counts.unseen > 0 && newLeft === 0 && (
            <p className="mt-2 text-sm text-muted">
              Today's new cards are done. "More" lets you practice, or raise the daily limit in
              Settings.
            </p>
          )}
        </section>

        <ul className="flex flex-col overflow-hidden rounded-xl border border-line bg-surface">
          {childrenOf(model, scope).map((child) => {
            const childCounts = countScope(model, child.scope, now);
            const content = (
              <>
                {child.topic !== undefined && (
                  <span className="block text-xs text-muted">{child.topic}</span>
                )}
                <span className="block font-medium">{child.title}</span>
                <CountsLine counts={childCounts} newToday={Math.min(newLeft, childCounts.unseen)} />
              </>
            );
            const className =
              "flex min-h-14 w-full flex-col justify-center px-4 py-2 text-left active:bg-field";
            return (
              <li key={child.key} className="border-b border-line last:border-b-0">
                {child.link ? (
                  <Link to={decksPath(child.scope)} className={className}>
                    {content}
                  </Link>
                ) : (
                  <button
                    type="button"
                    className={className}
                    onClick={() => setMenu({ title: child.title, scope: child.scope })}
                  >
                    {content}
                  </button>
                )}
              </li>
            );
          })}
        </ul>
      </main>
      <ScopeMenu
        open={menu}
        model={model}
        newLeft={newLeft}
        now={now}
        onClose={() => setMenu(null)}
      />
    </>
  );
}
