import "fake-indexeddb/auto";
import { beforeEach } from "vitest";
import { db } from "../db/schema";

beforeEach(async () => {
  await db.delete();
  await db.open();
});
