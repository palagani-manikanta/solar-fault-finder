import type { Day, Verdict } from "./api";

export const VERDICTS: Record<Verdict, { label: string; icon: string; tone: string; meaning: string }> = {
  fault: { label: "Fault", icon: "✕", tone: "fault", meaning: "Power was clearly low for a quarter of the sunny time or more." },
  "cannot tell": { label: "Cannot tell", icon: "?", tone: "unsure", meaning: "Some readings were low, but too few to call it a fault." },
  healthy: { label: "Healthy", icon: "✓", tone: "healthy", meaning: "Power was normal for nearly all of the sunny time." },
  "too little sun": { label: "Too little sun", icon: "–", tone: "dark", meaning: "Less than 3 hours of good sun, so no verdict." },
};

export const VERDICT_ORDER = Object.keys(VERDICTS) as Verdict[];

const CAUSES: Record<string, string> = {
  "no current": "a disconnected cable, a blown fuse or a switch left off",
  "low current": "shade, dirt or ageing panels",
  "low voltage": "shade on part of the panels, a failed panel or a short circuit",
  "low voltage and current": "heavy shade, or more than one problem at once",
};

export function possibleCauses(symptom: string | null): string {
  return (symptom && CAUSES[symptom]) || "shade, dirt, wiring or a failed panel";
}

/** The detector's wording for a loss too small to blame on voltage or current. */
export function describeSymptom(symptom: string | null): string {
  return symptom === null || symptom === "no clear drop" ? "slightly low power" : symptom;
}

export function countVerdicts(days: Day[]): Record<Verdict, number> {
  const counts = { fault: 0, "cannot tell": 0, healthy: 0, "too little sun": 0 };
  for (const day of days) counts[day.verdict] += 1;
  return counts;
}

export function headline(days: Day[]): string {
  const { fault, healthy, "cannot tell": unsure } = countVerdicts(days);
  const judged = fault + healthy + unsure;
  if (judged === 0) return "There was too little sun to judge any day";
  if (fault > 0) return `${fault} of ${judged} sunny days ${fault === 1 ? "looks" : "look"} faulty`;
  if (unsure > 0) return `No clear fault, but ${unsure} of ${judged} sunny days ${unsure === 1 ? "is" : "are"} uncertain`;
  return `All ${judged} sunny days look healthy`;
}

/** The symptom seen on the most fault days. */
export function mainSymptom(days: Day[]): string | null {
  const counts = new Map<string, number>();
  for (const { verdict, symptom } of days)
    if (verdict === "fault" && symptom) counts.set(symptom, (counts.get(symptom) ?? 0) + 1);
  return [...counts].sort((a, b) => b[1] - a[1])[0]?.[0] ?? null;
}

const MIN_REPEATS = 5;
const SAME_TIME_MINUTES = 60;

const toMinutes = (time: string) => Number(time.slice(0, 2)) * 60 + Number(time.slice(3, 5));
const toTime = (minutes: number) =>
  `${String(Math.floor(minutes / 60)).padStart(2, "0")}:${String(Math.round(minutes) % 60).padStart(2, "0")}`;

function at(sorted: number[], share: number): number {
  return sorted[Math.round((sorted.length - 1) * share)];
}

/**
 * The time of day when power keeps dropping, if there is one. The middle half of the fault days must
 * start and end within an hour of each other, and the drop must cover at most half of the good sun.
 */
export function repeatedTime(days: Day[]): { from: string; to: string } | null {
  const drops = days.flatMap(({ low_from, low_to, sun_hours }) =>
    low_from && low_to ? [{ from: toMinutes(low_from), to: toMinutes(low_to), sun: sun_hours * 60 }] : [],
  );
  if (drops.length < MIN_REPEATS) return null;
  const sorted = (values: number[]) => values.sort((a, b) => a - b);
  const starts = sorted(drops.map((drop) => drop.from));
  const ends = sorted(drops.map((drop) => drop.to));
  const together = [starts, ends].every((times) => at(times, 0.75) - at(times, 0.25) <= SAME_TIME_MINUTES);
  const partOfDay = at(sorted(drops.map((drop) => (drop.to - drop.from) / drop.sun)), 0.5) <= 0.5;
  return together && partOfDay ? { from: toTime(at(starts, 0.5)), to: toTime(at(ends, 0.5)) } : null;
}

export const formatPeriod = ({ low_from, low_to }: Day) =>
  low_from && low_to ? `${low_from.slice(0, 5)}–${low_to.slice(0, 5)}` : "–";

const MAX_SLOTS = 800;

/** One slot per calendar day, so missing days show as gaps. */
export function calendarSlots(days: Day[]): { day: string; result: Day | null }[] {
  if (days.length === 0) return [];
  const byDay = new Map(days.map((result) => [result.day, result]));
  const names = [...byDay.keys()].sort();
  const end = Date.parse(names[names.length - 1]);
  const dayMs = 86_400_000;
  if ((end - Date.parse(names[0])) / dayMs > MAX_SLOTS) return names.map((day) => ({ day, result: byDay.get(day)! }));
  const slots = [];
  for (let time = Date.parse(names[0]); time <= end; time += dayMs) {
    const day = new Date(time).toISOString().slice(0, 10);
    slots.push({ day, result: byDay.get(day) ?? null });
  }
  return slots;
}

// Days arrive as plain dates, so they are always shown as written, whatever the reader's time zone.
const dayFormat = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
export const formatDay = (day: string) => dayFormat.format(new Date(day));
export const formatShare = (share: number | null) => (share === null ? "–" : `${Math.round(share * 100)}%`);
export const formatKwh = (kwh: number) => `${kwh.toFixed(1)} kWh`;
