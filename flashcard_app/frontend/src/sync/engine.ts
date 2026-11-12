import { v4 as uuidv4 } from "uuid";
import { db } from "../db/schema";
import { onLocalWrite } from "../db/syncStore";
import {
  PULLED_TABLES,
  PUSHED_TABLES,
  type OutboxEntry,
  type PulledTableName,
  type PushedTableName,
} from "../db/types";
import { nowIso } from "../domain/time";
import {
  PROTOCOL_VERSION,
  postSync,
  SyncHttpError,
  type PulledRecord,
  type SyncResponse,
} from "./client";
import type { SyncErrorInfo } from "./status";

const LOCK_NAME = "flashcards-sync";
const BATCH_SIZE = 500;
const MAX_ROUNDS = 1000;
const WRITE_DELAY_MS = 2_000;
const INTERVAL_MS = 60_000;
const BACKOFF_BASE_MS = 5_000;
const BACKOFF_MAX_MS = 5 * 60_000;

const META = {
  token: "token",
  deviceName: "device_name",
  epoch: "epoch",
  cursor: "cursor",
  lastSuccessAt: "last_success_at",
  lastError: "last_error",
  deckErrors: "deck_errors",
} as const;

const ALL_TABLES = [
  db.cards,
  ...PUSHED_TABLES.map((name) => db.table(name)),
  db.outbox,
  db.sync_meta,
];

export type SyncOutcome = "success" | "unreachable" | "failed" | "not_paired" | "busy";

async function readMeta<T>(key: string): Promise<T | null> {
  return ((await db.sync_meta.get(key))?.value as T | undefined) ?? null;
}

function writeMeta(key: string, value: unknown): Promise<unknown> {
  return db.sync_meta.put({ key, value });
}

export const syncMeta = {
  token: () => readMeta<string>(META.token),
  deviceName: () => readMeta<string>(META.deviceName),
  lastSuccessAt: () => readMeta<string>(META.lastSuccessAt),
  lastError: () => readMeta<SyncErrorInfo>(META.lastError),
  deckErrors: async () => (await readMeta<string[]>(META.deckErrors)) ?? [],
  async setPairing(token: string, deviceName: string): Promise<void> {
    await db.transaction("rw", db.sync_meta, async () => {
      await writeMeta(META.token, token);
      await writeMeta(META.deviceName, deviceName);
      await db.sync_meta.delete(META.lastError);
    });
  },
};

let syncing = false;
const syncingListeners = new Set<() => void>();

function setSyncing(value: boolean): void {
  syncing = value;
  syncingListeners.forEach((listener) => listener());
}

export const syncingStore = {
  subscribe(listener: () => void): () => void {
    syncingListeners.add(listener);
    return () => syncingListeners.delete(listener);
  },
  getSnapshot: () => syncing,
};

function isPulledTable(table: string): table is PulledTableName {
  return (PULLED_TABLES as readonly string[]).includes(table);
}

async function storePulled(record: PulledRecord): Promise<void> {
  // Skipped rather than fatal: a newer server must not stop an older app from syncing.
  if (!isPulledTable(record.table)) return;
  const table = db.table(record.table);
  const existing = await table.get(record.record_id);
  if (existing && existing.server_seq >= record.server_seq) return;
  // Unknown fields are kept, so a newer server's data survives in an older app.
  await table.put({
    ...existing,
    ...record.fields,
    id: record.record_id,
    updated_at: record.updated_at,
    deleted_at: record.deleted_at ?? null,
    server_seq: record.server_seq,
  });
}

async function applyResponse(batch: OutboxEntry[], response: SyncResponse): Promise<void> {
  const sentByChange = new Map(batch.map((entry) => [entry.change_id, entry]));

  await db.transaction("rw", ALL_TABLES, async () => {
    for (const result of response.results) {
      const sent = sentByChange.get(result.change_id);
      if (!sent) continue;
      const key: [string, string] = [sent.table, sent.record_id];
      const current = await db.outbox.get(key);
      const unchanged = current?.local_rev === sent.local_rev;

      if (result.status === "rejected") {
        if (unchanged) await db.outbox.update(key, { rejected_error: result.error ?? "Rejected" });
        continue;
      }
      // An edit made while the request was in flight stays queued.
      if (!unchanged) continue;
      await db.outbox.delete(key);
      if (result.record) {
        await storePulled(result.record);
      } else if (result.server_seq !== null && result.server_seq !== undefined) {
        await db.table(sent.table).update(sent.record_id, { server_seq: result.server_seq });
      }
    }

    for (const record of response.changes) {
      // A pending local edit wins until the server has seen it.
      if (await db.outbox.get([record.table, record.record_id])) continue;
      await storePulled(record);
    }

    await writeMeta(META.epoch, response.epoch);
    await writeMeta(META.cursor, response.next_cursor);
    await writeMeta(META.deckErrors, response.deck_errors);
  });
}

/** After a server restore, re-send everything so the server recovers newer data. */
async function resetForNewEpoch(epoch: string): Promise<void> {
  await db.transaction("rw", ALL_TABLES, async () => {
    for (const table of PUSHED_TABLES as readonly PushedTableName[]) {
      const records = await db.table(table).toArray();
      for (const record of records) {
        const { id, updated_at, deleted_at, server_seq, ...fields } = record;
        void server_seq;
        const pending = await db.outbox.get([table, id]);
        await db.outbox.put({
          table,
          record_id: id,
          change_id: uuidv4(),
          local_rev: (pending?.local_rev ?? 0) + 1,
          updated_at: pending?.updated_at ?? updated_at,
          deleted_at: pending?.deleted_at ?? deleted_at,
          fields: pending?.fields ?? fields,
          rejected_error: null,
        });
        await db.table(table).update(id, { server_seq: 0 });
      }
    }
    await db.cards.toCollection().modify({ server_seq: 0 });
    await writeMeta(META.epoch, epoch);
    await writeMeta(META.cursor, 0);
  });
}

async function hasSendableChanges(): Promise<boolean> {
  return (await db.outbox.filter((entry) => !entry.rejected_error).count()) > 0;
}

async function exchangeUntilDone(token: string, retryRejected: boolean): Promise<void> {
  let includeRejected = retryRejected;
  for (let round = 0; round < MAX_ROUNDS; round += 1) {
    const batch = await db.outbox
      .filter((entry) => includeRejected || !entry.rejected_error)
      .limit(BATCH_SIZE)
      .toArray();
    includeRejected = false;

    const epoch = await readMeta<string>(META.epoch);
    const response = await postSync(token, {
      protocol_version: PROTOCOL_VERSION,
      epoch,
      cursor: (await readMeta<number>(META.cursor)) ?? 0,
      changes: batch.map((entry) => ({
        change_id: entry.change_id,
        table: entry.table,
        record_id: entry.record_id,
        updated_at: entry.updated_at,
        deleted_at: entry.deleted_at,
        fields: entry.fields,
      })),
    });

    if (epoch !== null && response.epoch !== epoch) {
      await resetForNewEpoch(response.epoch);
      continue;
    }

    await applyResponse(batch, response);
    if (!response.has_more && !(await hasSendableChanges())) return;
  }
  throw new Error("Sync did not finish");
}

function describeFailure(error: unknown): SyncErrorInfo | null {
  if (error instanceof SyncHttpError) {
    if (error.status === 401) {
      return { kind: "auth", message: "The server no longer accepts this device's token." };
    }
    if (error.status === 426) {
      return { kind: "update_required", message: "Update the app to continue syncing." };
    }
    return { kind: "server", message: error.message };
  }
  return null;
}

async function runLocked(retryRejected: boolean): Promise<SyncOutcome> {
  const token = await syncMeta.token();
  if (!token) return "not_paired";

  setSyncing(true);
  try {
    await exchangeUntilDone(token, retryRejected);
    await writeMeta(META.lastSuccessAt, nowIso());
    await db.sync_meta.delete(META.lastError);
    return "success";
  } catch (error) {
    const failure = describeFailure(error);
    if (failure) {
      await writeMeta(META.lastError, failure);
      return "failed";
    }
    // No answer at all: a sleeping Mac, or a phone away from home. Changes simply wait.
    return "unreachable";
  } finally {
    setSyncing(false);
  }
}

/** Runs one sync. The Web Locks API keeps it to a single flight across tabs. */
export function runSync(options: { retryRejected?: boolean } = {}): Promise<SyncOutcome> {
  const retryRejected = options.retryRejected ?? false;
  return navigator.locks.request(LOCK_NAME, { ifAvailable: true }, (lock) =>
    lock ? runLocked(retryRejected) : "busy",
  ) as Promise<SyncOutcome>;
}

let failures = 0;
let nextAllowedAt = 0;
let writeTimer: ReturnType<typeof setTimeout> | undefined;

async function attempt(options: { force?: boolean; retryRejected?: boolean } = {}) {
  if (!options.force && Date.now() < nextAllowedAt) return;
  const outcome = await runSync(options);
  if (outcome === "unreachable") {
    failures += 1;
    nextAllowedAt = Date.now() + Math.min(BACKOFF_BASE_MS * 2 ** (failures - 1), BACKOFF_MAX_MS);
  } else if (outcome !== "busy") {
    failures = 0;
    nextAllowedAt = 0;
  }
}

/** A manual sync bypasses the backoff and gives rejected changes another try. */
export function syncNow(): Promise<void> {
  return attempt({ force: true, retryRejected: true });
}

/** Installs the sync triggers from design doc 0001, section 5.5. Returns a cleanup function. */
export function startSyncTriggers(): () => void {
  // Opening or returning to the app bypasses backoff, as the Mac may have just woken.
  const onVisible = () => {
    if (document.visibilityState === "visible") void attempt({ force: true });
  };
  const onOnline = () => void attempt({ force: true });
  const stopWrites = onLocalWrite(() => {
    clearTimeout(writeTimer);
    writeTimer = setTimeout(() => void attempt(), WRITE_DELAY_MS);
  });
  const interval = setInterval(() => {
    if (document.visibilityState === "visible") void attempt();
  }, INTERVAL_MS);

  document.addEventListener("visibilitychange", onVisible);
  window.addEventListener("online", onOnline);
  void attempt({ force: true });

  return () => {
    document.removeEventListener("visibilitychange", onVisible);
    window.removeEventListener("online", onOnline);
    stopWrites();
    clearInterval(interval);
    clearTimeout(writeTimer);
  };
}
