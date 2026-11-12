import { useLiveQuery } from "dexie-react-hooks";
import { useState } from "react";
import { useParams } from "react-router";
import { ScreenHeader } from "../components/AppShell";
import { CardContent } from "../components/CardContent";
import { ChangeRequestSheet } from "../components/ChangeRequestSheet";
import { Button } from "../components/ui/Button";
import { db } from "../db/schema";
import type { Grade } from "../db/types";
import { cardStatus } from "../domain/schedule";
import { formatDate, formatDateTime } from "../domain/time";
import { useStudyData } from "../hooks";
import { studyRepo } from "../repos/studyRepo";

const GRADE_LABEL: Record<Grade, string> = { 1: "Again", 2: "Hard", 3: "Good", 4: "Easy" };
const STATUS_LABEL = { new: "New", learning: "Learning", review: "In review" };

export function CardScreen() {
  const { id = "" } = useParams();
  const data = useStudyData();
  const [revealed, setRevealed] = useState(true);
  const [requesting, setRequesting] = useState(false);
  const card = useLiveQuery(() => db.cards.get(id), [id]);
  const history = useLiveQuery(
    async () =>
      (await studyRepo.reviewsOf(id))
        .filter((review) => review.deleted_at === null)
        .sort((a, b) => b.reviewed_at.localeCompare(a.reviewed_at)),
    [id],
  );
  const requests = useLiveQuery(() => studyRepo.changeRequestsOf(id), [id]);

  if (card === undefined || !data) {
    return <ScreenHeader title="Card" back="history" />;
  }
  if (card === null) {
    return <ScreenHeader title="Card not found" back="history" />;
  }

  const progress = data.model.progress.get(card.id);
  const suspended = data.model.suspended.has(card.id);

  return (
    <>
      <ScreenHeader title="Card" back="history" />
      <main className="flex flex-col gap-3 px-3">
        {card.deleted_at && (
          <p className="rounded-lg bg-field p-3 text-muted">
            This card was removed from its deck. Its history is kept.
          </p>
        )}
        <section className="rounded-xl border border-line bg-surface p-4">
          <CardContent card={card} revealed={revealed} />
          <Button variant="ghost" className="mt-2" onClick={() => setRevealed(!revealed)}>
            {revealed ? "Hide answer" : "Show answer"}
          </Button>
        </section>

        <section className="rounded-xl border border-line bg-surface p-4">
          <h2 className="mb-2 font-semibold">Progress</h2>
          <dl className="tabular grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">
            <dt className="text-muted">Status</dt>
            <dd data-testid="card-status">
              {suspended ? "Suspended" : STATUS_LABEL[cardStatus(progress)]}
            </dd>
            {progress && (
              <>
                <dt className="text-muted">Due</dt>
                <dd>{formatDateTime(progress.memory.dueAt.toISOString())}</dd>
                <dt className="text-muted">Reviews</dt>
                <dd>{progress.reviewCount}</dd>
                <dt className="text-muted">Lapses</dt>
                <dd>{progress.memory.lapses}</dd>
                <dt className="text-muted">Stability</dt>
                <dd>{progress.memory.stability.toFixed(1)} days</dd>
                <dt className="text-muted">Difficulty</dt>
                <dd>{progress.memory.difficulty.toFixed(1)} of 10</dd>
              </>
            )}
            <dt className="text-muted">Deck</dt>
            <dd className="break-all">{card.deck_file}</dd>
          </dl>
          <div className="mt-3 flex flex-col gap-2">
            <Button onClick={() => setRequesting(true)}>Request a change</Button>
            <Button
              variant={suspended ? "secondary" : "danger"}
              onClick={() => void studyRepo.setSuspended(card.id, !suspended)}
            >
              {suspended ? "Unsuspend card" : "Suspend card"}
            </Button>
          </div>
        </section>

        {requests && requests.length > 0 && (
          <section className="rounded-xl border border-line bg-surface p-4">
            <h2 className="mb-2 font-semibold">Change requests from this device</h2>
            <ul className="flex flex-col gap-2">
              {requests.map((request) => (
                <li key={request.id}>
                  <p className="text-sm text-muted">{formatDate(request.created_at)}</p>
                  <p className="whitespace-pre-wrap">{request.request}</p>
                </li>
              ))}
            </ul>
          </section>
        )}

        <section className="rounded-xl border border-line bg-surface p-4">
          <h2 className="mb-2 font-semibold">History</h2>
          {history && history.length > 0 ? (
            <ul className="tabular flex flex-col gap-1" data-testid="review-history">
              {history.map((review) => (
                <li key={review.id} className="flex justify-between gap-2">
                  <span>{formatDateTime(review.reviewed_at)}</span>
                  <span className="font-medium">{GRADE_LABEL[review.rating]}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-muted">Not reviewed yet.</p>
          )}
        </section>
      </main>
      <ChangeRequestSheet
        cardId={requesting ? card.id : null}
        onClose={() => setRequesting(false)}
      />
    </>
  );
}
