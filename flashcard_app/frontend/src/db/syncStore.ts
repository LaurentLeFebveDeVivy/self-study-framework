import { Dexie, type Table } from "dexie";
import { v4 as uuidv4 } from "uuid";
import { db } from "./schema";
import {
  PUSHED_TABLES,
  type OutboxEntry,
  type PushedRecords,
  type PushedTableName,
  type RecordFields,
} from "./types";

const WRITE_TABLES = [...PUSHED_TABLES.map((name) => db.table(name)), db.outbox];

type LocalWriteListener = () => void;
const listeners = new Set<LocalWriteListener>();

export function onLocalWrite(listener: LocalWriteListener): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

/**
 * Runs a transaction that changes pushed tables. Every record and its outbox entry commit
 * or fail as one, so no change can escape sync.
 */
export async function syncedTransaction<T>(work: () => Promise<T>): Promise<T> {
  const result = await db.transaction("rw", WRITE_TABLES, work);
  listeners.forEach((listener) => listener());
  return result;
}

function tableOf<T extends PushedTableName>(table: T): Table<PushedRecords[T], string> {
  return db.table(table);
}

function sendableFields(record: object): Record<string, unknown> {
  const { id, updated_at, deleted_at, server_seq, ...fields } = record as Record<string, unknown>;
  void id;
  void updated_at;
  void deleted_at;
  void server_seq;
  return fields;
}

async function write<T extends PushedTableName>(
  table: T,
  id: string,
  changes: Partial<RecordFields<T>>,
  deletedAt: string | null | undefined,
  now: string,
): Promise<void> {
  if (!Dexie.currentTransaction) {
    throw new Error("Synced records must be written inside syncedTransaction");
  }
  const existing = (await tableOf(table).get(id)) as PushedRecords[T] | undefined;
  const record = {
    ...existing,
    ...changes,
    id,
    updated_at: now,
    deleted_at: deletedAt !== undefined ? deletedAt : (existing?.deleted_at ?? null),
    server_seq: existing?.server_seq ?? 0,
  } as PushedRecords[T];
  await tableOf(table).put(record);

  // One pending entry per record. A further edit replaces it.
  const pending = await db.outbox.get([table, id]);
  const entry: OutboxEntry = {
    table,
    record_id: id,
    change_id: uuidv4(),
    local_rev: (pending?.local_rev ?? 0) + 1,
    updated_at: now,
    deleted_at: record.deleted_at,
    fields: sendableFields(record),
    rejected_error: null,
  };
  await db.outbox.put(entry);
}

export function putRecord<T extends PushedTableName>(
  table: T,
  id: string,
  fields: Partial<RecordFields<T>>,
  now: string,
): Promise<void> {
  return write(table, id, fields, undefined, now);
}

export function deleteRecord(table: PushedTableName, id: string, now: string): Promise<void> {
  return write(table, id, {}, now, now);
}

export function isAlive<T extends { deleted_at: string | null }>(record: T): boolean {
  return record.deleted_at === null;
}
