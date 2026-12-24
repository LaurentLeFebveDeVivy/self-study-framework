import { expect, test } from "@playwright/test";
import {
  changeRequests,
  deviceToken,
  openCourse,
  pair,
  question,
  QUESTIONS,
  rate,
  reveal,
  startStudy,
  syncNow,
  uniqueCourse,
  waitForOfflineReady,
  writeBrokenDeck,
  writeDeck,
} from "./helpers";

test("studies offline, then the reviews reach another device", async ({ page, browser }) => {
  const course = uniqueCourse("offline");
  writeDeck(course);
  await page.goto("/");
  await waitForOfflineReady(page);
  await pair(page, deviceToken("phone"));

  await page.context().setOffline(true);
  await page.reload();
  await startStudy(page, course);
  await expect(page.getByTestId("queue-counts")).toHaveText("3 new · 0 learning · 0 review");
  for (const text of QUESTIONS) {
    await expect(question(page)).toContainText(text);
    await reveal(page);
    await rate(page, "Easy");
  }
  await expect(page.getByRole("heading", { name: "All done for now" })).toBeVisible();
  await expect(page.getByTestId("session-summary")).toHaveText(
    "You reviewed 3 cards in this session.",
  );

  await page.context().setOffline(false);
  await page.goto("/settings");
  await syncNow(page);

  const laptop = await browser.newPage();
  await pair(laptop, deviceToken("laptop"));
  await openCourse(laptop, course);
  await expect(laptop.getByTestId("due-count")).toHaveText("0");
  await expect(laptop.getByTestId("new-count")).toHaveText("0");
  await laptop.goto(`/cards/${course}-01-0001`);
  await expect(laptop.getByTestId("review-history")).toContainText("Easy");
  await laptop.close();
});

test("renders math and code, and undo brings a card back", async ({ page }) => {
  const course = uniqueCourse("undo");
  writeDeck(course);
  await pair(page, deviceToken("phone"));
  await startStudy(page, course);

  await reveal(page);
  await rate(page, "Good");
  await reveal(page);
  await rate(page, "Good");
  await expect(question(page)).toContainText(QUESTIONS[2]!);
  await expect(page.locator("article pre code")).toContainText("print(sum(range(4)))");
  await reveal(page);
  await expect(page.locator("article .katex").first()).toBeVisible();

  await page.getByRole("button", { name: "Undo last rating" }).click();
  await expect(question(page)).toContainText(QUESTIONS[1]!);
  await expect(page.getByRole("button", { name: "Show answer" })).toBeVisible();
  await expect(page.getByTestId("queue-counts")).toHaveText("2 new · 0 learning · 0 review");
});

test("a card rated Again comes back in the same session", async ({ page }) => {
  const course = uniqueCourse("again");
  writeDeck(course);
  await pair(page, deviceToken("phone"));
  await startStudy(page, course);

  await reveal(page);
  await rate(page, "Again");
  await expect(page.getByTestId("queue-counts")).toHaveText("2 new · 0 learning · 0 review");
  for (let index = 0; index < 2; index += 1) {
    await reveal(page);
    await rate(page, "Easy");
  }
  // Due in a minute: shown early, since nothing else is left.
  await expect(question(page)).toContainText(QUESTIONS[0]!);
});

test("a change request reaches the Mac", async ({ page }) => {
  const course = uniqueCourse("request");
  writeDeck(course);
  await pair(page, deviceToken("phone"));
  await startStudy(page, course);
  await reveal(page);

  await page.getByRole("button", { name: "Card options" }).click();
  await page.getByRole("button", { name: "Request a change" }).click();
  await page.getByRole("textbox").fill("Mention that one is also a unit.");
  await page.getByRole("button", { name: "Send request" }).click();
  await expect(page.getByRole("dialog")).toBeHidden();
  // Still on the same card, with its answer showing.
  await expect(page.getByRole("button", { name: /^Good/ })).toBeVisible();

  await page.goto("/settings");
  await syncNow(page);
  const request = changeRequests().find((entry) => entry.card_id === `${course}-01-0001`);
  expect(request).toMatchObject({
    request: "Mention that one is also a unit.",
    source_file: `content/flashcards/${course}/01_basics.md`,
    status: "open",
  });
});

test("a course grouped under a topic is studied like any other", async ({ page }) => {
  const course = uniqueCourse("nested");
  writeDeck(course, "One.", "some_topic");
  await pair(page, deviceToken("phone"));

  await page.goto("/");
  const label = course.replaceAll("_", " ");
  const courseLink = page.getByRole("link", { name: new RegExp(`^Some topic ${label} `, "i") });
  await expect(courseLink).toBeVisible();
  await page.getByRole("button", { name: /^Sync status/ }).click();
  await expect(page.getByRole("dialog", { name: "Sync" })).not.toContainText("raw");
  await page.keyboard.press("Escape");

  await courseLink.click();
  await page.getByRole("button", { name: "Study", exact: true }).click();
  await expect(page.getByTestId("queue-counts")).toHaveText("3 new · 0 learning · 0 review");
  await reveal(page);
  await page.getByRole("button", { name: "Card options" }).click();
  await page.getByRole("button", { name: "Request a change" }).click();
  await page.getByRole("textbox").fill("Nested request.");
  await page.getByRole("button", { name: "Send request" }).click();
  await expect(page.getByRole("dialog")).toBeHidden();

  await page.goto("/settings");
  await syncNow(page);
  const request = changeRequests().find((entry) => entry.card_id === `${course}-01-0001`);
  expect(request).toMatchObject({
    source_file: `content/flashcards/some_topic/${course}/01_basics.md`,
  });
});

test("a suspended card leaves the queue on every device", async ({ page, browser }) => {
  const course = uniqueCourse("suspend");
  writeDeck(course);
  await pair(page, deviceToken("phone"));
  await startStudy(page, course);

  await page.getByRole("button", { name: "Card options" }).click();
  await page.getByRole("button", { name: "Suspend card" }).click();
  await expect(question(page)).toContainText(QUESTIONS[1]!);
  await expect(page.getByTestId("queue-counts")).toHaveText("2 new · 0 learning · 0 review");
  await page.goto("/settings");
  await syncNow(page);

  const laptop = await browser.newPage();
  await pair(laptop, deviceToken("laptop"));
  await laptop.goto(`/cards/${course}-01-0001`);
  await expect(laptop.getByTestId("card-status")).toHaveText("Suspended");
  await laptop.getByRole("button", { name: "Unsuspend card" }).click();
  await expect(laptop.getByTestId("card-status")).toHaveText("New");
  await laptop.close();
});

test("deck edits on the Mac reach the phone at the next sync", async ({ page }) => {
  const course = uniqueCourse("edit");
  writeDeck(course);
  await pair(page, deviceToken("phone"));

  writeDeck(course, "One, the smallest positive odd integer.");
  await syncNow(page);
  await page.goto(`/cards/${course}-01-0001`);
  await expect(page.locator("article")).toContainText("the smallest positive odd integer");

  writeBrokenDeck(course);
  await syncNow(page);
  await page.getByRole("button", { name: /^Sync status/ }).click();
  const sheet = page.getByRole("dialog", { name: "Sync" });
  await expect(sheet.getByText("Some decks on the Mac could not be read.")).toBeVisible();
  await expect(sheet.getByText(`${course}/01_basics.md`)).toBeVisible();
  await page.keyboard.press("Escape");
  // The cards of a broken deck stay as they were.
  await expect(page.locator("article")).toContainText("the smallest positive odd integer");
});

test("practice leaves the schedule unchanged", async ({ page }) => {
  const course = uniqueCourse("practice");
  writeDeck(course);
  await pair(page, deviceToken("phone"));
  await openCourse(page, course);

  await page.getByRole("button", { name: "More" }).click();
  await page.getByRole("button", { name: "Practice all 3 cards" }).click();
  await expect(page.getByTestId("queue-counts")).toHaveText("Practice · 3 left");
  for (let index = 0; index < 3; index += 1) {
    await reveal(page);
    await page.getByRole("button", { name: "Got it" }).click();
  }
  await expect(page.getByRole("heading", { name: "Practice complete" })).toBeVisible();

  await openCourse(page, course);
  await expect(page.getByTestId("new-count")).toHaveText("3");
});

test("browse finds cards by text", async ({ page }) => {
  const course = uniqueCourse("browse");
  writeDeck(course);
  await pair(page, deviceToken("phone"));
  await page.goto("/browse");

  await page.getByLabel("Search cards").fill(`${course} prime`);
  await expect(page.getByTestId("browse-count")).toHaveText("1 card");
  await page.getByRole("link", { name: /Explain why two is prime/ }).click();
  await expect(page.locator("article")).toContainText("It is the only even prime.");
});
