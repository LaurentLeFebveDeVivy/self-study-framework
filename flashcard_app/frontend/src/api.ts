import type {
  Card, ChangeRequestEntry, ChapterInfo, IngestResult, Rating, Stats, StudyScope,
} from "./types";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, init);
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`${res.status} ${res.statusText}: ${body}`);
  }
  return res.json();
}

const post = <T>(path: string, body: unknown) =>
  request<T>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });

function scopeParams(scope: { course?: string; chapter?: string; section?: string }) {
  const params = new URLSearchParams();
  if (scope.course) params.set("course", scope.course);
  if (scope.chapter) params.set("chapter", scope.chapter);
  if (scope.section) params.set("section", scope.section);
  return params;
}

export const api = {
  chapters: () => request<ChapterInfo[]>("/api/chapters"),

  stats: () => request<Stats>("/api/stats"),

  cards: (filter: { course?: string; chapter?: string; section?: string; search?: string }) => {
    const params = scopeParams(filter);
    if (filter.search) params.set("search", filter.search);
    return request<Card[]>(`/api/cards?${params}`);
  },

  studyQueue: (scope: StudyScope, limit = 30) => {
    const params = scopeParams(scope);
    params.set("mode", scope.mode);
    params.set("limit", String(limit));
    return request<Card[]>(`/api/study/queue?${params}`);
  },

  review: (cardId: number, rating: Rating) =>
    post<{ due_at: string; interval_days: number }>("/api/review", { card_id: cardId, rating }),

  suspend: (cardId: number, suspended: boolean) =>
    post<{ suspended: boolean }>(`/api/cards/${cardId}/suspend`, { suspended }),

  changeRequest: (cardId: number, text: string) =>
    post<ChangeRequestEntry>(`/api/cards/${cardId}/change_request`, { request: text }),

  changeRequests: (status = "open") =>
    request<ChangeRequestEntry[]>(`/api/change_requests?status=${status}`),

  ingest: () => post<IngestResult>("/api/ingest", {}),
};
