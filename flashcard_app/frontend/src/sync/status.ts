export type SyncStatus = "not_paired" | "syncing" | "error" | "pending" | "synced";

export type SyncErrorKind = "auth" | "update_required" | "server";

export interface SyncErrorInfo {
  kind: SyncErrorKind;
  message: string;
}

export interface StatusInputs {
  paired: boolean;
  syncing: boolean;
  outboxCount: number;
  rejectedCount: number;
  lastError: SyncErrorInfo | null;
  lastSuccessAt: string | null;
}

/** An unreachable Mac is normal away from home, so it reads as pending rather than an error. */
export function deriveSyncStatus(inputs: StatusInputs): SyncStatus {
  if (!inputs.paired) return "not_paired";
  if (inputs.syncing) return "syncing";
  if (inputs.lastError || inputs.rejectedCount > 0) return "error";
  if (inputs.outboxCount > 0 || !inputs.lastSuccessAt) return "pending";
  return "synced";
}

export const STATUS_LABEL: Record<SyncStatus, string> = {
  not_paired: "Not paired",
  syncing: "Syncing",
  error: "Error",
  pending: "Pending",
  synced: "Synced",
};
