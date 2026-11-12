import { useState } from "react";
import { Link } from "react-router";
import { formatDateTime } from "../domain/time";
import { useSyncState } from "../hooks";
import { syncNow } from "../sync/engine";
import { STATUS_LABEL, type SyncStatus } from "../sync/status";
import { Button } from "./ui/Button";
import { Sheet } from "./ui/Dialog";

const DOT: Record<SyncStatus, string> = {
  not_paired: "bg-muted",
  syncing: "bg-accent animate-pulse",
  error: "bg-danger",
  pending: "bg-amber-500",
  synced: "bg-done",
};

export function SyncDetails({ onNavigate }: { onNavigate?: () => void }) {
  const sync = useSyncState();
  return (
    <div className="flex flex-col gap-3">
      <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">
        <dt className="text-muted">Status</dt>
        <dd data-testid="sync-status">{STATUS_LABEL[sync.status]}</dd>
        <dt className="text-muted">Waiting to send</dt>
        <dd data-testid="sync-pending">{sync.outboxCount}</dd>
        <dt className="text-muted">Last sync</dt>
        <dd>{sync.lastSuccessAt ? formatDateTime(sync.lastSuccessAt) : "Never"}</dd>
      </dl>
      {sync.lastError && (
        <p role="alert" className="rounded-lg bg-danger-soft p-3 text-danger">
          {sync.lastError.message}
        </p>
      )}
      {sync.rejected.length > 0 && (
        <div role="alert" className="rounded-lg bg-danger-soft p-3 text-danger">
          <p className="font-medium">
            The server refused {sync.rejected.length} change
            {sync.rejected.length === 1 ? "" : "s"}. They are kept on this device.
          </p>
          <p className="mt-1 text-sm break-words">{sync.rejected[0]?.error}</p>
        </div>
      )}
      {sync.deckErrors.length > 0 && (
        <div className="rounded-lg bg-danger-soft p-3 text-danger">
          <p className="font-medium">
            Some decks on the Mac could not be read. Their cards are unchanged until they are fixed.
            Run <code>make lint</code> on the Mac.
          </p>
          <ul className="mt-1 list-disc pl-5 text-sm break-words">
            {sync.deckErrors.map((error) => (
              <li key={error}>{error}</li>
            ))}
          </ul>
        </div>
      )}
      {sync.paired ? (
        <Button variant="primary" onClick={() => void syncNow()}>
          Sync
        </Button>
      ) : (
        <Link
          to="/settings"
          onClick={onNavigate}
          className="flex min-h-11 items-center justify-center rounded-lg bg-accent font-semibold text-on-accent"
        >
          Pair this device
        </Link>
      )}
    </div>
  );
}

export function SyncStatusIndicator() {
  const { status } = useSyncState();
  const [open, setOpen] = useState(false);
  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        aria-label={`Sync status: ${STATUS_LABEL[status]}`}
        className="flex min-h-11 shrink-0 items-center gap-2 rounded-lg px-2 text-sm text-muted"
      >
        <span aria-hidden="true" className={`size-2.5 rounded-full ${DOT[status]}`} />
        {STATUS_LABEL[status]}
      </button>
      <Sheet open={open} onOpenChange={setOpen} title="Sync">
        <SyncDetails onNavigate={() => setOpen(false)} />
      </Sheet>
    </>
  );
}
