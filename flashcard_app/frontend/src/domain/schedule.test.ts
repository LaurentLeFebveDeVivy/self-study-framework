import { describe, expect, it } from "vitest";
import type { CardFlagRecord, CardRecord, Grade, ReviewRecord } from "../db/types";
import {
  buildStudyModel,
  countScope,
  getScheduler,
  newCardsLeftToday,
  nextStudyCard,
  previewIntervals,
  queueCounts,
  replayReviews,
} from "./schedule";
import { formatInterval, studyDayStart } from "./time";

function card(id: string, overrides: Partial<CardRecord> = {}): CardRecord {
  return {
    id,
    course: "demo",
    chapter_no: 1,
    chapter_title: "Basics",
    section: "1. First",
    source: "1.1",
    kind: "recall",
    question: `Question ${id}`,
    answer: `Answer ${id}`,
    tags: [],
    position: Number(id.slice(-4)),
    deck_file: "demo/01_basics.md",
    updated_at: "2026-01-01T00:00:00.000Z",
    deleted_at: null,
    server_seq: 1,
    ...overrides,
  };
}

let reviewSeq = 0;
function review(cardId: string, rating: Grade, at: string, deleted = false): ReviewRecord {
  reviewSeq += 1;
  return {
    id: `r-${String(reviewSeq).padStart(4, "0")}`,
    card_id: cardId,
    rating,
    reviewed_at: at,
    duration_ms: 1000,
    updated_at: at,
    deleted_at: deleted ? at : null,
    server_seq: reviewSeq,
  };
}

function flag(cardId: string, suspended: boolean): CardFlagRecord {
  return { id: cardId, suspended, updated_at: "", deleted_at: null, server_seq: 1 };
}

const CARDS = [card("demo-01-0001"), card("demo-01-0002"), card("demo-01-0003")];

describe("replayReviews", () => {
  it("gives every device the same schedule, whatever order the reviews arrived in", async () => {
    const scheduler = await getScheduler();
    const reviews = [
      review("demo-01-0001", 3, "2026-01-01T09:00:00.000Z"),
      review("demo-01-0001", 3, "2026-01-01T09:10:00.000Z"),
      review("demo-01-0001", 3, "2026-01-02T09:00:00.000Z"),
      review("demo-01-0001", 1, "2026-01-08T09:00:00.000Z"),
      review("demo-01-0001", 3, "2026-01-08T09:15:00.000Z"),
    ];
    const forward = replayReviews(scheduler, reviews).get("demo-01-0001");
    const backward = replayReviews(scheduler, [...reviews].reverse()).get("demo-01-0001");

    expect(forward).toEqual(backward);
    expect(forward?.reviewCount).toBe(5);
    expect(forward?.memory.lapses).toBe(1);
    expect(forward?.lastRating).toBe(3);
  });

  it("ignores undone reviews", async () => {
    const scheduler = await getScheduler();
    const progress = replayReviews(scheduler, [
      review("demo-01-0001", 3, "2026-01-01T09:00:00.000Z"),
      review("demo-01-0001", 1, "2026-01-01T09:05:00.000Z", true),
    ]).get("demo-01-0001");

    expect(progress?.reviewCount).toBe(1);
    expect(progress?.lastRating).toBe(3);
  });
});

describe("study queue", () => {
  it("shows due learning cards, then reviews, then new cards in deck order", async () => {
    const scheduler = await getScheduler();
    const now = new Date("2026-01-10T12:00:00.000Z");
    const cards = [...CARDS, card("demo-01-0004")];
    const reviews = [
      // Learning: rated Again 5 minutes ago, due after one minute.
      review("demo-01-0003", 1, "2026-01-10T11:55:00.000Z"),
      // Review: learned long ago, due by now.
      review("demo-01-0002", 3, "2025-12-01T09:00:00.000Z"),
      review("demo-01-0002", 3, "2025-12-01T09:10:00.000Z"),
    ];
    let model = buildStudyModel(scheduler, cards, reviews, [], now);

    expect(nextStudyCard(model, {}, now, 20)).toMatchObject({
      kind: "card",
      card: { id: "demo-01-0003" },
      status: "learning",
    });
    expect(queueCounts(model, {}, now, 20)).toEqual({ learning: 1, review: 1, new: 2 });

    reviews.push(review("demo-01-0003", 3, "2026-01-10T12:00:00.000Z"));
    model = buildStudyModel(scheduler, cards, reviews, [], now);
    expect(nextStudyCard(model, {}, now, 20)).toMatchObject({ card: { id: "demo-01-0002" } });

    reviews.push(review("demo-01-0002", 3, "2026-01-10T12:00:00.000Z"));
    model = buildStudyModel(scheduler, cards, reviews, [], now);
    expect(nextStudyCard(model, {}, now, 20)).toMatchObject({
      card: { id: "demo-01-0001" },
      status: "new",
    });
  });

  it("shows a learning card early when nothing else is left, and otherwise waits", async () => {
    const scheduler = await getScheduler();
    const now = new Date("2026-01-10T12:00:00.000Z");
    const cards = [card("demo-01-0001")];

    // Again: due in a minute, within the learn-ahead window.
    const again = [review("demo-01-0001", 1, "2026-01-10T12:00:00.000Z")];
    const soon = buildStudyModel(scheduler, cards, again, [], now);
    expect(nextStudyCard(soon, {}, now, 20)).toMatchObject({ kind: "card", status: "learning" });

    // Hard: still learning, but due hours from now.
    const hard = [review("demo-01-0001", 2, "2026-01-10T12:00:00.000Z")];
    const later = buildStudyModel(scheduler, cards, hard, [], now);
    const next = nextStudyCard(later, {}, now, 20);
    expect(next.kind).toBe("wait");
    expect(next.kind === "wait" && next.until > new Date("2026-01-10T12:20:00.000Z")).toBe(true);
  });

  it("limits new cards per day across devices, with extra cards on request", async () => {
    const scheduler = await getScheduler();
    const now = new Date("2026-01-10T12:00:00.000Z");
    const reviews = [
      review("demo-01-0001", 3, "2026-01-10T08:00:00.000Z"),
      review("demo-01-0002", 3, "2026-01-09T08:00:00.000Z"),
    ];
    const model = buildStudyModel(scheduler, CARDS, reviews, [], now);

    expect(model.introducedToday).toBe(1);
    expect(newCardsLeftToday(model, 1, 0)).toBe(0);
    expect(newCardsLeftToday(model, 1, 10)).toBe(10);
    expect(nextStudyCard(model, {}, now, 0).kind).not.toBe("card");
  });

  it("skips suspended cards and respects the scope", async () => {
    const scheduler = await getScheduler();
    const now = new Date("2026-01-10T12:00:00.000Z");
    const cards = [...CARDS, card("other-02-0001", { course: "other", chapter_no: 2 })];
    const model = buildStudyModel(scheduler, cards, [], [flag("demo-01-0001", true)], now);

    expect(nextStudyCard(model, {}, now, 20)).toMatchObject({ card: { id: "demo-01-0002" } });
    expect(nextStudyCard(model, { course: "other" }, now, 20)).toMatchObject({
      card: { id: "other-02-0001" },
    });
    expect(countScope(model, { course: "demo" }, now)).toEqual({
      total: 3,
      unseen: 2,
      due: 0,
      suspended: 1,
    });
  });

  it("keeps the courses of a topic together, in deck order", async () => {
    const scheduler = await getScheduler();
    const now = new Date("2026-01-10T12:00:00.000Z");
    const inTopic = (course: string) =>
      card(`${course}-01-0001`, { course, deck_file: `topic/${course}/01_basics.md` });
    const cards = [
      inTopic("zeta"),
      card("middle-01-0001", { course: "middle", deck_file: "middle/01_basics.md" }),
      inTopic("alpha"),
    ];
    const model = buildStudyModel(scheduler, cards, [], [], now);

    expect(model.cards.map((c) => c.course)).toEqual(["middle", "alpha", "zeta"]);
  });

  it("leaves removed cards out but keeps their history", async () => {
    const scheduler = await getScheduler();
    const now = new Date("2026-01-10T12:00:00.000Z");
    const removed = card("demo-01-0001", { deleted_at: "2026-01-05T00:00:00.000Z" });
    const reviews = [review("demo-01-0001", 3, "2026-01-01T08:00:00.000Z")];
    const model = buildStudyModel(scheduler, [removed], reviews, [], now);

    expect(model.cards).toEqual([]);
    expect(model.progress.has("demo-01-0001")).toBe(true);
  });

  it("previews longer intervals for better grades", async () => {
    const scheduler = await getScheduler();
    const now = new Date("2026-01-10T12:00:00.000Z");
    const intervals = previewIntervals(scheduler, "demo-01-0001", undefined, now);

    expect(intervals[1]).toBe(60_000);
    expect(intervals[1]).toBeLessThan(intervals[2]);
    expect(intervals[2]).toBeLessThan(intervals[3]);
    expect(intervals[3]).toBeLessThan(intervals[4]);
  });
});

describe("time", () => {
  it("starts the study day at 4:00 local time", () => {
    const lateNight = new Date(2026, 0, 10, 2, 30);
    expect(studyDayStart(lateNight)).toEqual(new Date(2026, 0, 9, 4, 0));
    const morning = new Date(2026, 0, 10, 4, 0);
    expect(studyDayStart(morning)).toEqual(new Date(2026, 0, 10, 4, 0));
  });

  it("formats intervals briefly", () => {
    expect(formatInterval(30_000)).toBe("<1m");
    expect(formatInterval(10 * 60_000)).toBe("10m");
    expect(formatInterval(3 * 3_600_000)).toBe("3h");
    expect(formatInterval(4 * 86_400_000)).toBe("4d");
    expect(formatInterval(90 * 86_400_000)).toBe("3mo");
    expect(formatInterval(547 * 86_400_000)).toBe("1.5y");
  });
});
