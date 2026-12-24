import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { expect, type Locator, type Page } from "@playwright/test";

const DATA_DIR = fileURLToPath(new URL("../../.e2e-data/", import.meta.url));

export function deviceToken(name: "phone" | "laptop"): string {
  return readFileSync(`${DATA_DIR}${name}.token`, "utf8").trim();
}

export function changeRequests(): Record<string, unknown>[] {
  try {
    return readFileSync(`${DATA_DIR}decks/change_requests.jsonl`, "utf8")
      .split("\n")
      .filter(Boolean)
      .map((line) => JSON.parse(line) as Record<string, unknown>);
  } catch {
    return [];
  }
}

/** A course name of its own, so tests sharing one server do not see each other's cards. */
export function uniqueCourse(label: string): string {
  return `${label}_${Date.now().toString(36)}${Math.floor(Math.random() * 1000)}`;
}

export const QUESTIONS = [
  "What is the first odd number?",
  "Explain why two is prime.",
  "What does this print?",
];

/** Writes a deck on the "Mac", as /create-flashcards would, optionally in a topic directory. */
export function writeDeck(course: string, answerOne = "One.", topic = ""): void {
  const deck = readFileSync(
    fileURLToPath(new URL("./fixtures/decks/demo/01_basics.md", import.meta.url)),
    "utf8",
  )
    .replace("course: demo", `course: ${course}`)
    .replaceAll("id: demo-", `id: ${course}-`)
    .replace("\nOne.\n", `\n${answerOne}\n`);
  const dir = `${DATA_DIR}decks/${topic ? `${topic}/` : ""}${course}`;
  mkdirSync(`${dir}/raw`, { recursive: true });
  writeFileSync(`${dir}/01_basics.md`, deck);
  // The learner's raw questions sit next to the deck and must not be read as a deck.
  writeFileSync(`${dir}/raw/01_basics.md`, `- Q: ${QUESTIONS[0]}\n`);
}

export function writeBrokenDeck(course: string): void {
  writeFileSync(`${DATA_DIR}decks/${course}/01_basics.md`, "---\ncourse: x\n---\nno heading\n");
}

/** Waits for the service worker, so the app can launch with no connection afterwards. */
export async function waitForOfflineReady(page: Page): Promise<void> {
  await page.evaluate(async () => {
    const registration = await navigator.serviceWorker.ready;
    if (registration.active?.state === "activated") return;
    await new Promise<void>((resolve) => {
      registration.active?.addEventListener("statechange", () => resolve());
    });
  });
  // Claiming happens after activation, on the next load.
  await page.reload();
  await expect(page.getByRole("link", { name: "Study" })).toBeVisible();
}

export async function pair(page: Page, token: string): Promise<void> {
  await page.goto("/settings");
  await page.getByLabel("Device token").fill(token);
  await page.getByRole("button", { name: "Pair device" }).click();
  await expect(page.getByText(/Paired as/)).toBeVisible();
  // Tests share one server, so new cards reviewed by earlier tests count toward the limit.
  await page.getByLabel("New cards per day").fill("999");
  await page.getByLabel("New cards per day").blur();
  await expectSynced(page);
}

/** Checks the sync details on the page, or in the given part of it. */
export async function expectSynced(scope: Page | Locator): Promise<void> {
  await expect(scope.getByTestId("sync-status")).toHaveText("Synced", { timeout: 15_000 });
  await expect(scope.getByTestId("sync-pending")).toHaveText("0");
}

/** Syncs from the status indicator, which every screen but a study session shows. */
export async function syncNow(page: Page): Promise<void> {
  await page.getByRole("button", { name: /^Sync status/ }).click();
  const sheet = page.getByRole("dialog", { name: "Sync" });
  await sheet.getByRole("button", { name: "Sync", exact: true }).click();
  await expectSynced(sheet);
  await page.keyboard.press("Escape");
  await expect(sheet).toBeHidden();
}

export async function openCourse(page: Page, course: string): Promise<void> {
  await page.goto(`/decks/${course}`);
  await expect(page.getByTestId("due-count")).toBeVisible();
}

export async function startStudy(page: Page, course: string): Promise<void> {
  await openCourse(page, course);
  await page.getByRole("button", { name: "Study", exact: true }).click();
  await expect(page.getByTestId("queue-counts")).toBeVisible();
}

export async function reveal(page: Page): Promise<void> {
  await page.getByRole("button", { name: "Show answer" }).click();
}

export async function rate(page: Page, grade: "Again" | "Hard" | "Good" | "Easy"): Promise<void> {
  await page.getByRole("button", { name: new RegExp(`^${grade}`) }).click();
}

export function question(page: Page) {
  return page.locator("article .markdown").first();
}
