import { Dexie, type EntityTable, type Table } from "dexie";
import type {
  CardFlagRecord,
  CardRecord,
  ChangeRequestRecord,
  KeyValueRow,
  OutboxEntry,
  ReviewRecord,
} from "./types";

export class FlashcardDatabase extends Dexie {
  cards!: EntityTable<CardRecord, "id">;
  reviews!: EntityTable<ReviewRecord, "id">;
  card_flags!: EntityTable<CardFlagRecord, "id">;
  change_requests!: EntityTable<ChangeRequestRecord, "id">;
  outbox!: Table<OutboxEntry, [string, string]>;
  sync_meta!: EntityTable<KeyValueRow, "key">;
  /** Per-device preferences, which are not synced. */
  preferences!: EntityTable<KeyValueRow, "key">;

  constructor() {
    super("flashcards");
    // A future version that adds a pulled table must also reset the sync cursor, so the
    // records an older build skipped are read again.
    this.version(1).stores({
      cards: "id",
      reviews: "id, card_id",
      card_flags: "id",
      change_requests: "id, card_id",
      outbox: "[table+record_id]",
      sync_meta: "key",
      preferences: "key",
    });
  }
}

export const db = new FlashcardDatabase();
