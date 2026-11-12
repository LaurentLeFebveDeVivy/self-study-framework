import { useState } from "react";
import { studyRepo } from "../repos/studyRepo";
import { Button } from "./ui/Button";
import { Sheet } from "./ui/Dialog";

interface ChangeRequestSheetProps {
  cardId: string | null;
  onClose: (sent: boolean) => void;
}

/** Collects a plain-language request, which /update-flashcards later applies to the deck. */
export function ChangeRequestSheet({ cardId, onClose }: ChangeRequestSheetProps) {
  const [text, setText] = useState("");

  async function send(event: React.FormEvent) {
    event.preventDefault();
    if (!cardId || !text.trim()) return;
    await studyRepo.requestChange(cardId, text);
    setText("");
    onClose(true);
  }

  return (
    <Sheet
      open={cardId !== null}
      onOpenChange={(open) => !open && onClose(false)}
      title="Request a change"
      description="Describe what is wrong or unclear. The request reaches the Mac at the next sync."
    >
      <form onSubmit={(event) => void send(event)} className="flex flex-col gap-2">
        <label className="flex flex-col gap-1">
          <span className="sr-only">Requested change</span>
          <textarea
            value={text}
            onChange={(event) => setText(event.target.value)}
            rows={5}
            maxLength={5000}
            autoFocus
            placeholder="For example: the answer should mention why the cache is invalidated."
            className="rounded-lg bg-field p-3"
          />
        </label>
        <Button type="submit" variant="primary" disabled={!text.trim()}>
          Send request
        </Button>
        <Button onClick={() => onClose(false)}>Cancel</Button>
      </form>
    </Sheet>
  );
}
