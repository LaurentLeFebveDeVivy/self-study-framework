import { beforeEach, describe, expect, it, vi } from "vitest";
import { db } from "../db/schema";
import { studyRepo } from "../repos/studyRepo";
import type { PulledRecord, SyncRequest, SyncResponse } from "./client";
import { runSync, syncMeta } from "./engine";

const EPOCH = "11111111-1111-4111-8111-111111111111";

type Handler = (
  body: SyncRequest,
) => Partial<SyncResponse> | Response | Promise<Partial<SyncResponse> | Response>;

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status });
}

function installServer(handler: Handler) {
  const requests: SyncRequest[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (_url: string, init: RequestInit) => {
      const body = JSON.parse(init.body as string) as SyncRequest;
      requests.push(structuredClone(body));
      const reply = await handler(body);
      if (reply instanceof Response) return reply;
      return jsonResponse({
        epoch: EPOCH,
        results: [],
        changes: [],
        next_cursor: body.cursor,
        has_more: false,
        deck_errors: [],
        ...reply,
      });
    }),
  );
  return requests;
}

function ackAll(body: SyncRequest, startSeq = 10): Partial<SyncResponse> {
  return {
    results: body.changes.map((change, index) => ({
      change_id: change.change_id,
      status: "applied",
      server_seq: startSeq + index,
    })),
    next_cursor: startSeq + body.changes.length,
  };
}

function pulledCard(id: string, seq: number, answer = "An answer"): PulledRecord {
  return {
    table: "cards",
    record_id: id,
    server_seq: seq,
    updated_at: "2026-01-01T00:00:00.000Z",
    deleted_at: null,
    fields: {
      course: "demo",
      chapter_no: 1,
      chapter_title: "Basics",
      section: "1. First",
      source: "1.1",
      kind: "recall",
      question: "A question",
      answer,
      tags: ["numbers"],
      position: 0,
      deck_file: "demo/01_basics.md",
    },
  };
}

beforeEach(async () => {
  vi.unstubAllGlobals();
  await syncMeta.setPairing("token", "phone");
});

describe("runSync", () => {
  it("does nothing until paired", async () => {
    await db.sync_meta.clear();
    expect(await runSync()).toBe("not_paired");
  });

  it("pulls cards and stores the cursor and deck errors", async () => {
    installServer(() => ({
      changes: [pulledCard("demo-01-0001", 3)],
      next_cursor: 3,
      deck_errors: ["demo/02.md: broken"],
    }));

    expect(await runSync()).toBe("success");

    expect(await db.cards.get("demo-01-0001")).toMatchObject({
      answer: "An answer",
      tags: ["numbers"],
      server_seq: 3,
      deleted_at: null,
    });
    expect((await db.sync_meta.get("cursor"))?.value).toBe(3);
    expect(await syncMeta.deckErrors()).toEqual(["demo/02.md: broken"]);
  });

  it("pushes a review, then clears it from the outbox", async () => {
    const requests = installServer((body) => ackAll(body));
    const reviewId = await studyRepo.recordReview("demo-01-0001", 3, 4200);

    expect(await runSync()).toBe("success");

    expect(requests[0]?.changes).toHaveLength(1);
    expect(requests[0]?.changes[0]).toMatchObject({
      table: "reviews",
      record_id: reviewId,
      deleted_at: null,
      fields: { card_id: "demo-01-0001", rating: 3, duration_ms: 4200 },
    });
    expect(await db.outbox.count()).toBe(0);
    expect((await db.reviews.get(reviewId))?.server_seq).toBe(10);
  });

  it("sends an undo as a deletion of the review", async () => {
    const requests = installServer((body) => ackAll(body));
    const reviewId = await studyRepo.recordReview("demo-01-0001", 1, 1000);
    await runSync();
    await studyRepo.undoReview(reviewId);

    await runSync();

    expect(requests[1]?.changes[0]).toMatchObject({ record_id: reviewId });
    expect(requests[1]?.changes[0]?.deleted_at).not.toBeNull();
  });

  it("keeps an edit made while the request was in flight", async () => {
    let edited = false;
    const requests = installServer(async (body) => {
      if (!edited) {
        edited = true;
        await studyRepo.setSuspended("demo-01-0001", false);
      }
      return ackAll(body);
    });
    await studyRepo.setSuspended("demo-01-0001", true);

    await runSync();

    // The second round sends the newer edit.
    expect(requests).toHaveLength(2);
    expect(requests[1]?.changes[0]?.fields).toEqual({ suspended: false });
    expect(await db.outbox.count()).toBe(0);
  });

  it("does not let a pulled record overwrite a pending local edit", async () => {
    await studyRepo.setSuspended("demo-01-0001", true);
    installServer(() => ({
      changes: [
        {
          table: "card_flags",
          record_id: "demo-01-0001",
          server_seq: 5,
          updated_at: "2026-01-01T00:00:00.000Z",
          deleted_at: null,
          fields: { suspended: false },
        },
      ],
      next_cursor: 5,
    }));

    await runSync();

    expect((await db.card_flags.get("demo-01-0001"))?.suspended).toBe(true);
  });

  it("stores the winning version when a flag edit is superseded", async () => {
    installServer((body) => ({
      results: body.changes.map((change) => ({
        change_id: change.change_id,
        status: "superseded",
        server_seq: 8,
        record: {
          table: "card_flags",
          record_id: change.record_id,
          server_seq: 8,
          updated_at: "2026-02-01T00:00:00.000Z",
          deleted_at: null,
          fields: { suspended: false },
        },
      })),
    }));
    await studyRepo.setSuspended("demo-01-0001", true);

    await runSync();

    expect(await db.card_flags.get("demo-01-0001")).toMatchObject({
      suspended: false,
      server_seq: 8,
    });
    expect(await db.outbox.count()).toBe(0);
  });

  it("keeps a rejected change and reports an error", async () => {
    installServer((body) => ({
      results: body.changes.map((change) => ({
        change_id: change.change_id,
        status: "rejected",
        error: "Invalid fields",
      })),
    }));
    await studyRepo.requestChange("demo-01-0001", "Fix it");

    expect(await runSync()).toBe("success");

    const [entry] = await db.outbox.toArray();
    expect(entry?.rejected_error).toBe("Invalid fields");
  });

  it("re-sends everything after the server was restored", async () => {
    const requests = installServer((body) => ackAll(body));
    const reviewId = await studyRepo.recordReview("demo-01-0001", 3, 1000);
    await runSync();
    await db.sync_meta.put({ key: "cursor", value: 50 });

    const restored = "22222222-2222-4222-8222-222222222222";
    // The first request still carries the old epoch, so the server answers with the new one.
    const after = installServer((body) =>
      body.epoch === EPOCH
        ? { epoch: restored, next_cursor: 0 }
        : { ...ackAll(body, 1), epoch: restored },
    );

    expect(await runSync()).toBe("success");

    expect(requests).toHaveLength(1);
    expect(after).toHaveLength(2);
    expect(after[1]).toMatchObject({ epoch: restored, cursor: 0 });
    expect(after[1]?.changes.map((change) => change.record_id)).toEqual([reviewId]);
    expect((await db.sync_meta.get("epoch"))?.value).toBe(restored);
  });

  it("treats a missing server as unreachable and an expired token as an error", async () => {
    await studyRepo.recordReview("demo-01-0001", 3, 1000);
    vi.stubGlobal(
      "fetch",
      vi.fn(() => Promise.reject(new TypeError("Load failed"))),
    );
    expect(await runSync()).toBe("unreachable");
    expect(await syncMeta.lastError()).toBeNull();

    installServer(() => jsonResponse({ detail: "no" }, 401));
    expect(await runSync()).toBe("failed");
    expect((await syncMeta.lastError())?.kind).toBe("auth");
    expect(await db.outbox.count()).toBe(1);
  });
});
