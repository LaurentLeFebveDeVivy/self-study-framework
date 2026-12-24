import { DefaultScheduler, State } from "ts-fsrs";
import type { CardFlagRecord, CardRecord, Grade, ReviewRecord } from "../db/types";
import { studyDayEnd, studyDayStart } from "./time";

/**
 * Every device derives the schedule by replaying the same review log through the same
 * scheduler, so the configuration must be identical everywhere. Changing it reschedules all
 * cards, consistently, once every device runs the new build (design doc 0001, section 7).
 */
const SCHEDULER_CONFIG = {
  version: "FSRS-7",
  desiredRetention: 0.9,
  enableShortTerm: true,
  learningSteps: ["1m", "10m"],
  relearningSteps: ["10m"],
  // Fuzz is seeded with the card id and its review count, so it is the same on every device.
  enableFuzz: true,
  maximumInterval: 36_500,
} as const;

const createScheduler = () => DefaultScheduler(SCHEDULER_CONFIG);

export type Scheduler = Awaited<ReturnType<typeof createScheduler>>;
export type MemoryCard = ReturnType<Scheduler["newCard"]>;

let schedulerPromise: Promise<Scheduler> | undefined;

export function getScheduler(): Promise<Scheduler> {
  schedulerPromise ??= createScheduler();
  return schedulerPromise;
}

/** When nothing else is left, a learning card due this soon is shown early. */
export const LEARN_AHEAD_MS = 20 * 60_000;
export const DEFAULT_NEW_PER_DAY = 20;

export interface CardProgress {
  memory: MemoryCard;
  reviewCount: number;
  lastRating: Grade;
  lastReviewedAt: string;
  firstReviewedAt: string;
}

export interface Scope {
  course?: string;
  chapter?: number;
  section?: string;
}

export interface StudyModel {
  /** Cards still in a deck, in deck order. */
  cards: CardRecord[];
  progress: Map<string, CardProgress>;
  suspended: Set<string>;
  /** Cards first reviewed during the current study day, on any device. */
  introducedToday: number;
}

function byReviewOrder(a: ReviewRecord, b: ReviewRecord): number {
  // Ties on time are broken by id, so every device replays in the same order.
  return a.reviewed_at.localeCompare(b.reviewed_at) || a.id.localeCompare(b.id);
}

export function replayReviews(
  scheduler: Scheduler,
  reviews: ReviewRecord[],
): Map<string, CardProgress> {
  const progress = new Map<string, CardProgress>();
  const alive = reviews.filter((review) => review.deleted_at === null).sort(byReviewOrder);
  for (const review of alive) {
    const now = new Date(review.reviewed_at);
    const previous = progress.get(review.card_id);
    const card = previous?.memory ?? scheduler.newCard({ now, cardId: review.card_id });
    progress.set(review.card_id, {
      memory: scheduler.review({ card, grade: review.rating, now }).card,
      reviewCount: (previous?.reviewCount ?? 0) + 1,
      lastRating: review.rating,
      lastReviewedAt: review.reviewed_at,
      firstReviewedAt: previous?.firstReviewedAt ?? review.reviewed_at,
    });
  }
  return progress;
}

/** The course's directory below the decks, which puts courses of the same topic next to each other. */
function courseDir(card: CardRecord): string {
  return card.deck_file.slice(0, card.deck_file.lastIndexOf("/") + 1);
}

export function byDeckOrder(a: CardRecord, b: CardRecord): number {
  return (
    courseDir(a).localeCompare(courseDir(b)) ||
    a.chapter_no - b.chapter_no ||
    a.position - b.position ||
    a.id.localeCompare(b.id)
  );
}

export function buildStudyModel(
  scheduler: Scheduler,
  cards: CardRecord[],
  reviews: ReviewRecord[],
  flags: CardFlagRecord[],
  now: Date,
): StudyModel {
  const progress = replayReviews(scheduler, reviews);
  const dayStart = studyDayStart(now).toISOString();
  let introducedToday = 0;
  for (const entry of progress.values()) {
    if (entry.firstReviewedAt >= dayStart) introducedToday += 1;
  }
  return {
    cards: cards.filter((card) => card.deleted_at === null).sort(byDeckOrder),
    progress,
    suspended: new Set(flags.filter((flag) => flag.suspended).map((flag) => flag.id)),
    introducedToday,
  };
}

export function inScope(card: CardRecord, scope: Scope): boolean {
  return (
    (scope.course === undefined || card.course === scope.course) &&
    (scope.chapter === undefined || card.chapter_no === scope.chapter) &&
    (scope.section === undefined || card.section === scope.section)
  );
}

export type CardStatus = "new" | "learning" | "review";

export function cardStatus(progress: CardProgress | undefined): CardStatus {
  if (!progress) return "new";
  const state = progress.memory.state;
  return state === State.Learning || state === State.Relearning ? "learning" : "review";
}

export function newCardsLeftToday(model: StudyModel, limit: number, extra: number): number {
  return Math.max(0, limit + extra - model.introducedToday);
}

export interface ScopeCounts {
  total: number;
  /** Never reviewed. */
  unseen: number;
  /** Learning cards due now and reviews due today. */
  due: number;
  suspended: number;
}

function isDue(progress: CardProgress, now: Date, dayEnd: Date): boolean {
  const dueAt = progress.memory.dueAt;
  return cardStatus(progress) === "learning" ? dueAt <= now : dueAt < dayEnd;
}

export function countScope(model: StudyModel, scope: Scope, now: Date): ScopeCounts {
  const dayEnd = studyDayEnd(now);
  const counts: ScopeCounts = { total: 0, unseen: 0, due: 0, suspended: 0 };
  for (const card of model.cards) {
    if (!inScope(card, scope)) continue;
    counts.total += 1;
    if (model.suspended.has(card.id)) {
      counts.suspended += 1;
      continue;
    }
    const progress = model.progress.get(card.id);
    if (!progress) counts.unseen += 1;
    else if (isDue(progress, now, dayEnd)) counts.due += 1;
  }
  return counts;
}

export type NextCard =
  | { kind: "card"; card: CardRecord; status: CardStatus }
  | { kind: "wait"; until: Date }
  | { kind: "done" };

export interface QueueCounts {
  learning: number;
  review: number;
  new: number;
}

interface Candidates {
  learning: { card: CardRecord; dueAt: Date }[];
  review: { card: CardRecord; dueAt: Date }[];
  new: CardRecord[];
}

function candidates(model: StudyModel, scope: Scope, now: Date): Candidates {
  const dayEnd = studyDayEnd(now);
  const result: Candidates = { learning: [], review: [], new: [] };
  for (const card of model.cards) {
    if (!inScope(card, scope) || model.suspended.has(card.id)) continue;
    const progress = model.progress.get(card.id);
    if (!progress) {
      result.new.push(card);
      continue;
    }
    const dueAt = progress.memory.dueAt;
    if (cardStatus(progress) === "learning") {
      if (dueAt < dayEnd) result.learning.push({ card, dueAt });
    } else if (dueAt < dayEnd) {
      result.review.push({ card, dueAt });
    }
  }
  const byDue = (a: { dueAt: Date }, b: { dueAt: Date }) => a.dueAt.getTime() - b.dueAt.getTime();
  result.learning.sort(byDue);
  result.review.sort(byDue);
  return result;
}

export function queueCounts(
  model: StudyModel,
  scope: Scope,
  now: Date,
  newLeft: number,
): QueueCounts {
  const found = candidates(model, scope, now);
  return {
    learning: found.learning.filter((entry) => entry.dueAt <= now).length,
    review: found.review.length,
    new: Math.min(newLeft, found.new.length),
  };
}

/**
 * Picks the next card: learning cards that are due, then today's reviews, then new cards in
 * deck order, then learning cards due soon. Derived from the review log alone, so an undo
 * or a sync simply changes the answer.
 */
export function nextStudyCard(
  model: StudyModel,
  scope: Scope,
  now: Date,
  newLeft: number,
): NextCard {
  const found = candidates(model, scope, now);
  const learningNow = found.learning.find((entry) => entry.dueAt <= now);
  if (learningNow) return { kind: "card", card: learningNow.card, status: "learning" };
  const review = found.review[0];
  if (review) return { kind: "card", card: review.card, status: "review" };
  const fresh = newLeft > 0 ? found.new[0] : undefined;
  if (fresh) return { kind: "card", card: fresh, status: "new" };
  const soon = found.learning[0];
  if (soon && soon.dueAt.getTime() <= now.getTime() + LEARN_AHEAD_MS) {
    return { kind: "card", card: soon.card, status: "learning" };
  }
  if (soon) return { kind: "wait", until: soon.dueAt };
  return { kind: "done" };
}

/** How long until the card would be due again after each grade. */
export function previewIntervals(
  scheduler: Scheduler,
  cardId: string,
  progress: CardProgress | undefined,
  now: Date,
): Record<Grade, number> {
  const card = progress?.memory ?? scheduler.newCard({ now, cardId });
  const result = { 1: 0, 2: 0, 3: 0, 4: 0 } as Record<Grade, number>;
  for (const item of scheduler.preview({ card, now })) {
    result[item.grade as Grade] = item.card.dueAt.getTime() - now.getTime();
  }
  return result;
}

/** Cards whose most recent rating was Again, for practice. */
export function isMistake(progress: CardProgress | undefined): boolean {
  return progress?.lastRating === 1;
}
