import { v4 as uuidv4 } from "uuid";
import { db } from "../db/schema";
import { deleteRecord, putRecord, syncedTransaction } from "../db/syncStore";
import type { Grade } from "../db/types";
import { nowIso } from "../domain/time";

/** Longer pauses say nothing about recall, such as a phone left on the table. */
const MAX_DURATION_MS = 10 * 60_000;

export const studyRepo = {
  /** Records a rating and returns the review's id, for undo. */
  async recordReview(cardId: string, rating: Grade, durationMs: number): Promise<string> {
    const id = uuidv4();
    const now = nowIso();
    await syncedTransaction(() =>
      putRecord(
        "reviews",
        id,
        {
          card_id: cardId,
          rating,
          reviewed_at: now,
          duration_ms: Math.max(0, Math.min(Math.round(durationMs), MAX_DURATION_MS)),
        },
        now,
      ),
    );
    return id;
  },

  /** An undone review is kept as a tombstone, so the undo reaches every device. */
  undoReview(reviewId: string): Promise<void> {
    return syncedTransaction(() => deleteRecord("reviews", reviewId, nowIso()));
  },

  setSuspended(cardId: string, suspended: boolean): Promise<void> {
    return syncedTransaction(() => putRecord("card_flags", cardId, { suspended }, nowIso()));
  },

  requestChange(cardId: string, request: string): Promise<void> {
    const now = nowIso();
    return syncedTransaction(() =>
      putRecord(
        "change_requests",
        uuidv4(),
        { card_id: cardId, request: request.trim(), created_at: now },
        now,
      ),
    );
  },

  reviewsOf(cardId: string) {
    return db.reviews.where("card_id").equals(cardId).toArray();
  },

  changeRequestsOf(cardId: string) {
    return db.change_requests.where("card_id").equals(cardId).toArray();
  },
};
