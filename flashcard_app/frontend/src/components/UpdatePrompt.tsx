import { useRegisterSW } from "virtual:pwa-register/react";
import { Button } from "./ui/Button";

/** Offers a new version. It lives in the app shell, so it never interrupts a study session. */
export function UpdatePrompt() {
  const {
    needRefresh: [needRefresh],
    updateServiceWorker,
  } = useRegisterSW();

  if (!needRefresh) return null;
  return (
    <div className="mx-3 my-3 flex items-center justify-between gap-3 rounded-xl border border-line bg-surface p-3">
      <p>A new version is available.</p>
      <Button variant="primary" onClick={() => void updateServiceWorker(true)}>
        Update
      </Button>
    </div>
  );
}
