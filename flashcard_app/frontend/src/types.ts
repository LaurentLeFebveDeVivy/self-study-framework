export type CardKind = "recall" | "explain";

export interface Card {
  id: number;
  card_uid: string | null;
  course: string;
  chapter_no: number;
  chapter: string;
  section: string;
  source: string;
  kind: CardKind;
  question: string;
  answer: string;
  tags: string[];
  source_file: string;
  created_at: string;
  updated_at: string;
  ease: number;
  interval_days: number;
  repetitions: number;
  lapses: number;
  due_at: string;
  last_reviewed_at: string | null;
  last_correct: boolean | null;
  suspended: boolean;
}

export interface Counts {
  total: number;
  new: number;
  due: number;
  wrong: number;
}

export interface SectionInfo extends Counts {
  section: string;
}

export interface ChapterInfo extends Counts {
  course: string;
  chapter_no: number;
  chapter: string;
  sections: SectionInfo[];
}

export interface Stats extends Counts {
  suspended: number;
  reviews_today: number;
  correct_today: number;
  open_change_requests: number;
}

export interface IngestResult {
  added: number;
  updated: number;
  unchanged: number;
  errors: string[];
}

export interface ChangeRequestEntry {
  request_id: string;
  card_id: string;
  source_file: string;
  request: string;
  created_at: string;
  status: "open" | "applied" | "rejected";
  applied_at: string | null;
  note: string | null;
}

export type StudyMode = "due" | "new" | "wrong" | "all";
export type Rating = 0 | 1 | 2 | 3;

export interface StudyScope {
  mode: StudyMode;
  course?: string;
  chapter?: string;
  section?: string;
}
