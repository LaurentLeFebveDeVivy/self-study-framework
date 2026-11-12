import { useEffect, useState, useSyncExternalStore } from "react";
import { useLiveQuery } from "dexie-react-hooks";
import { db } from "./db/schema";
import { buildStudyModel, getScheduler, type Scheduler, type StudyModel } from "./domain/schedule";
import { readPreferences, type Preferences } from "./repos/preferences";
import { syncingStore, syncMeta } from "./sync/engine";
import { deriveSyncStatus, type SyncErrorInfo, type SyncStatus } from "./sync/status";

/** The current time, refreshed on an interval and when the app returns from the background. */
export function useNow(intervalMs: number): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const tick = () => setNow(Date.now());
    const timer = setInterval(tick, intervalMs);
    document.addEventListener("visibilitychange", tick);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", tick);
    };
  }, [intervalMs]);
  return now;
}

let loadedScheduler: Scheduler | undefined;

function useScheduler(): Scheduler | undefined {
  const [scheduler, setScheduler] = useState(loadedScheduler);
  useEffect(() => {
    if (scheduler) return;
    let cancelled = false;
    void getScheduler().then((value) => {
      loadedScheduler = value;
      if (!cancelled) setScheduler(value);
    });
    return () => {
      cancelled = true;
    };
  }, [scheduler]);
  return scheduler;
}

export interface StudyData {
  model: StudyModel;
  scheduler: Scheduler;
  preferences: Preferences;
  /** The time the model was derived for. */
  now: Date;
}

/**
 * Everything the study screens need, derived from the local database. It updates when a
 * review is recorded or undone, when sync brings data from another device, and over time.
 */
export function useStudyData(refreshMs = 30_000): StudyData | undefined {
  const scheduler = useScheduler();
  const tick = useNow(refreshMs);
  return useLiveQuery(async () => {
    if (!scheduler) return undefined;
    const now = new Date();
    const [cards, reviews, flags, preferences] = await Promise.all([
      db.cards.toArray(),
      db.reviews.toArray(),
      db.card_flags.toArray(),
      readPreferences(now),
    ]);
    return {
      model: buildStudyModel(scheduler, cards, reviews, flags, now),
      scheduler,
      preferences,
      now,
    };
  }, [scheduler, tick]);
}

export interface SyncState {
  status: SyncStatus;
  outboxCount: number;
  rejected: { table: string; error: string }[];
  lastSuccessAt: string | null;
  lastError: SyncErrorInfo | null;
  deckErrors: string[];
  deviceName: string | null;
  paired: boolean;
}

interface SyncData {
  outboxCount: number;
  rejected: { table: string; error: string }[];
  token: string | null;
  deviceName: string | null;
  lastSuccessAt: string | null;
  lastError: SyncErrorInfo | null;
  deckErrors: string[];
}

// Kept between screens, so the indicator does not flash "Not paired" while a screen mounts.
let latestSyncData: SyncData | undefined;

async function readSyncData(): Promise<SyncData> {
  const outbox = await db.outbox.toArray();
  latestSyncData = {
    outboxCount: outbox.length,
    rejected: outbox
      .filter((entry) => entry.rejected_error)
      .map((entry) => ({ table: entry.table, error: entry.rejected_error! })),
    token: await syncMeta.token(),
    deviceName: await syncMeta.deviceName(),
    lastSuccessAt: await syncMeta.lastSuccessAt(),
    lastError: await syncMeta.lastError(),
    deckErrors: await syncMeta.deckErrors(),
  };
  return latestSyncData;
}

export function useSyncState(): SyncState {
  const syncing = useSyncExternalStore(syncingStore.subscribe, syncingStore.getSnapshot);
  const data = useLiveQuery(readSyncData, [], latestSyncData);

  const paired = Boolean(data?.token);
  return {
    status: deriveSyncStatus({
      paired,
      syncing,
      outboxCount: data?.outboxCount ?? 0,
      rejectedCount: data?.rejected.length ?? 0,
      lastError: data?.lastError ?? null,
      lastSuccessAt: data?.lastSuccessAt ?? null,
    }),
    outboxCount: data?.outboxCount ?? 0,
    rejected: data?.rejected ?? [],
    lastSuccessAt: data?.lastSuccessAt ?? null,
    lastError: data?.lastError ?? null,
    deckErrors: data?.deckErrors ?? [],
    deviceName: data?.deviceName ?? null,
    paired,
  };
}
