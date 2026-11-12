import { db } from "../db/schema";
import { DEFAULT_NEW_PER_DAY } from "../domain/schedule";
import { studyDayStart } from "../domain/time";

const KEYS = {
  newPerDay: "new_per_day",
  extraNew: "extra_new",
} as const;

interface ExtraNew {
  day: string;
  count: number;
}

export interface Preferences {
  newPerDay: number;
  /** New cards added on top of the limit, for the current study day only. */
  extraNewToday: number;
}

/** Preferences belong to this device. Study history, which they act on, is synced. */
export async function readPreferences(now: Date): Promise<Preferences> {
  const [newPerDay, extra] = await Promise.all([
    db.preferences.get(KEYS.newPerDay),
    db.preferences.get(KEYS.extraNew),
  ]);
  const extraValue = extra?.value as ExtraNew | undefined;
  const today = studyDayStart(now).toISOString();
  return {
    newPerDay: typeof newPerDay?.value === "number" ? newPerDay.value : DEFAULT_NEW_PER_DAY,
    extraNewToday: extraValue?.day === today ? extraValue.count : 0,
  };
}

export async function setNewPerDay(value: number): Promise<void> {
  await db.preferences.put({ key: KEYS.newPerDay, value: Math.max(0, Math.round(value)) });
}

export async function addExtraNewToday(count: number, now: Date): Promise<void> {
  const today = studyDayStart(now).toISOString();
  await db.transaction("rw", db.preferences, async () => {
    const current = (await db.preferences.get(KEYS.extraNew))?.value as ExtraNew | undefined;
    const base = current?.day === today ? current.count : 0;
    await db.preferences.put({ key: KEYS.extraNew, value: { day: today, count: base + count } });
  });
}
