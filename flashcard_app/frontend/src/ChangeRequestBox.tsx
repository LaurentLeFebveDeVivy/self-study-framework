import { useState } from "react";
import { api } from "./api";
import type { Card } from "./types";

/**
 * "Request changes" button for a card. Opens a text field; on save the request
 * is appended to content/flashcards/change_requests.jsonl, where the
 * /update-flashcards skill picks it up.
 */
export function ChangeRequestBox({ card, onSaved }: { card: Card; onSaved?: () => void }) {
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  const [state, setState] = useState<{ kind: "idle" } | { kind: "saving" } | { kind: "saved"; id: string } | { kind: "error"; msg: string }>({ kind: "idle" });

  const save = async () => {
    if (!text.trim()) return;
    setState({ kind: "saving" });
    try {
      const entry = await api.changeRequest(card.id, text.trim());
      setState({ kind: "saved", id: entry.request_id });
      setText("");
      setOpen(false);
      onSaved?.();
    } catch (e) {
      setState({ kind: "error", msg: String(e) });
    }
  };

  return (
    <div className="change-request" onKeyDown={(e) => e.stopPropagation()}>
      {!open ? (
        <span className="change-request-row">
          <button className="link" onClick={() => { setOpen(true); setState({ kind: "idle" }); }}>
            ✎ request changes
          </button>
          {state.kind === "saved" && <span className="muted">saved as {state.id}</span>}
          {state.kind === "error" && <span className="error">{state.msg}</span>}
        </span>
      ) : (
        <div className="change-request-form">
          <textarea
            autoFocus
            rows={3}
            placeholder="Describe what should change on this card (answer wrong, add an example, split it, …)"
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
          <div className="change-request-actions">
            <button onClick={save} disabled={state.kind === "saving" || !text.trim()}>
              {state.kind === "saving" ? "Saving…" : "Save"}
            </button>
            <button className="link" onClick={() => { setOpen(false); setText(""); }}>cancel</button>
            {state.kind === "error" && <span className="error">{state.msg}</span>}
          </div>
        </div>
      )}
    </div>
  );
}
