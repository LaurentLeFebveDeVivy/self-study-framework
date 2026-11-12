import { useLiveQuery } from "dexie-react-hooks";
import { useState } from "react";
import { ScreenHeader } from "../components/AppShell";
import { SyncDetails } from "../components/SyncStatusIndicator";
import { Button } from "../components/ui/Button";
import { useSyncState } from "../hooks";
import { readPreferences, setNewPerDay } from "../repos/preferences";
import { getDevice, SyncHttpError } from "../sync/client";
import { syncMeta, syncNow } from "../sync/engine";

function PairingForm({ paired }: { paired: boolean }) {
  const [token, setToken] = useState("");
  const [message, setMessage] = useState<{ error: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  async function pair(event: React.FormEvent) {
    event.preventDefault();
    const trimmed = token.trim();
    if (!trimmed) return;
    setBusy(true);
    setMessage(null);
    try {
      const device = await getDevice(trimmed);
      await syncMeta.setPairing(trimmed, device.name);
      setToken("");
      setMessage({ error: false, text: `Paired as "${device.name}".` });
      void syncNow();
    } catch (error) {
      setMessage({
        error: true,
        text:
          error instanceof SyncHttpError && error.status === 401
            ? "The server did not accept this token."
            : "The Mac could not be reached. Check that it is awake and on the same network.",
      });
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={(event) => void pair(event)} className="flex flex-col gap-2">
      <label className="flex flex-col gap-1">
        <span className="font-medium">{paired ? "Replace device token" : "Device token"}</span>
        <input
          value={token}
          onChange={(event) => setToken(event.target.value)}
          autoCapitalize="none"
          autoCorrect="off"
          autoComplete="off"
          spellCheck={false}
          placeholder="Paste the token from the Mac"
          className="min-h-11 rounded-lg bg-field px-3"
        />
      </label>
      <p className="text-sm text-muted">
        On the Mac, run <code>make device name=iphone</code> and paste the token here.
      </p>
      {message && (
        <p role="alert" className={message.error ? "text-danger" : "text-done"}>
          {message.text}
        </p>
      )}
      <Button type="submit" variant="primary" disabled={busy || !token.trim()}>
        {busy ? "Checking..." : "Pair device"}
      </Button>
    </form>
  );
}

function NewCardsSetting() {
  const preferences = useLiveQuery(() => readPreferences(new Date()));
  const [draft, setDraft] = useState<string | null>(null);
  if (!preferences) return null;
  const value = draft ?? String(preferences.newPerDay);

  function save() {
    const parsed = Number.parseInt(value, 10);
    if (Number.isFinite(parsed) && parsed >= 0) void setNewPerDay(Math.min(parsed, 999));
    setDraft(null);
  }

  return (
    <label className="flex items-center justify-between gap-3">
      <span>
        <span className="block font-medium">New cards per day</span>
        <span className="text-sm text-muted">Counted across all your devices.</span>
      </span>
      <input
        inputMode="numeric"
        pattern="[0-9]*"
        value={value}
        onChange={(event) => setDraft(event.target.value.replace(/\D/g, ""))}
        onBlur={save}
        onKeyDown={(event) => event.key === "Enter" && save()}
        aria-label="New cards per day"
        className="tabular min-h-11 w-20 rounded-lg bg-field px-3 text-right"
      />
    </label>
  );
}

export function SettingsScreen() {
  const sync = useSyncState();
  return (
    <>
      <ScreenHeader title="Settings" />
      <main className="flex flex-col gap-3 px-3">
        <section className="rounded-xl border border-line bg-surface p-3">
          <h2 className="mb-2 font-semibold">Study</h2>
          <NewCardsSetting />
        </section>
        <section className="rounded-xl border border-line bg-surface p-3">
          <h2 className="mb-2 font-semibold">Sync</h2>
          {sync.deviceName && (
            <p className="mb-2 text-muted">This device is paired as "{sync.deviceName}".</p>
          )}
          <SyncDetails />
        </section>
        <section className="rounded-xl border border-line bg-surface p-3">
          <h2 className="mb-2 font-semibold">Pairing</h2>
          <PairingForm paired={sync.paired} />
        </section>
        <section className="rounded-xl border border-line bg-surface p-3">
          <h2 className="mb-1 font-semibold">App</h2>
          <p className="text-muted">Version {__APP_VERSION__}</p>
        </section>
      </main>
    </>
  );
}
