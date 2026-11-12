/** Tables this device writes and pushes. Cards come only from the server. */
export const PUSHED_TABLES = ["reviews", "card_flags", "change_requests"] as const;
export type PushedTableName = (typeof PUSHED_TABLES)[number];

export const PULLED_TABLES = ["cards", "reviews", "card_flags"] as const;
export type PulledTableName = (typeof PULLED_TABLES)[number];

export type CardKind = "recall" | "explain";

/** 1 = Again, 2 = Hard, 3 = Good, 4 = Easy, as in FSRS. */
export type Grade = 1 | 2 | 3 | 4;

interface Versioned {
  id: string;
  updated_at: string;
  deleted_at: string | null;
  /** 0 until the server has acknowledged this version. */
  server_seq: number;
}

/** deleted_at marks a card that was removed from its deck. Its reviews are kept. */
export interface CardRecord extends Versioned {
  course: string;
  chapter_no: number;
  chapter_title: string;
  section: string;
  source: string;
  kind: CardKind;
  question: string;
  answer: string;
  tags: string[];
  position: number;
  deck_file: string;
}

/** Created once and never edited. deleted_at is set by an undo. */
export interface ReviewRecord extends Versioned {
  card_id: string;
  rating: Grade;
  reviewed_at: string;
  duration_ms: number | null;
}

/** Keyed by card id. The latest edit on any device wins. */
export interface CardFlagRecord extends Versioned {
  suspended: boolean;
}

export interface ChangeRequestRecord extends Versioned {
  card_id: string;
  request: string;
  created_at: string;
}

export interface PushedRecords {
  reviews: ReviewRecord;
  card_flags: CardFlagRecord;
  change_requests: ChangeRequestRecord;
}

export type RecordFields<T extends PushedTableName> = Omit<
  PushedRecords[T],
  "id" | "updated_at" | "deleted_at" | "server_seq"
>;

export interface OutboxEntry {
  table: PushedTableName;
  record_id: string;
  change_id: string;
  /** Incremented on each local edit, so an acknowledgement for an older edit is ignored. */
  local_rev: number;
  updated_at: string;
  deleted_at: string | null;
  fields: Record<string, unknown>;
  rejected_error: string | null;
}

export interface KeyValueRow {
  key: string;
  value: unknown;
}
