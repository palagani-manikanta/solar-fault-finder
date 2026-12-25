import { describe, expect, it } from "vitest";

import { errorMessage, type Day, type Verdict } from "../lib/api";
import { calendarSlots, countVerdicts, formatDay, headline, mainSymptom, possibleCauses, repeatedTime } from "../lib/days";

function day(name: string, verdict: Verdict, symptom: string | null = null): Day {
  return { day: name, verdict, symptom, sun_hours: 6, power_ratio: 1, low_share: 0, unit: null, lost_kwh: 0, low_from: null, low_to: null };
}

describe("headline", () => {
  it.each([
    [[], "There was too little sun to judge any day"],
    [[day("2026-01-01", "too little sun")], "There was too little sun to judge any day"],
    [[day("2026-01-01", "healthy"), day("2026-01-02", "healthy")], "All 2 sunny days look healthy"],
    [[day("2026-01-01", "healthy"), day("2026-01-02", "cannot tell")], "No clear fault, but 1 of 2 sunny days is uncertain"],
    [[day("2026-01-01", "fault"), day("2026-01-02", "too little sun")], "1 of 1 sunny days looks faulty"],
  ])("describes the period", (days, expected) => expect(headline(days)).toBe(expected));
});

it("counts every verdict", () => {
  expect(countVerdicts([day("2026-01-01", "fault"), day("2026-01-02", "fault"), day("2026-01-03", "healthy")])).toEqual({
    fault: 2,
    healthy: 1,
    "cannot tell": 0,
    "too little sun": 0,
  });
});

it("finds the most common symptom", () => {
  const days = [day("2026-01-01", "fault", "no current"), day("2026-01-02", "fault", "low voltage"), day("2026-01-03", "fault", "low voltage")];
  expect(mainSymptom(days)).toBe("low voltage");
  expect(mainSymptom([day("2026-01-01", "healthy")])).toBeNull();
});

it("always offers possible causes", () => {
  expect(possibleCauses("no current")).toContain("cable");
  expect(possibleCauses(null)).toContain("wiring");
});

describe("repeatedTime", () => {
  const drops = (...times: [string, string][]) =>
    times.map(([from, to], index): Day => ({ ...day(`2026-01-0${index + 1}`, "fault"), low_from: `${from}:00`, low_to: `${to}:00` }));

  it("finds a drop at the same time each day", () => {
    const days = drops(["13:15", "14:15"], ["13:00", "14:00"], ["13:00", "14:00"], ["09:00", "14:15"], ["13:15", "14:15"]);
    expect(repeatedTime([...days, day("2026-01-08", "healthy")])).toEqual({ from: "13:00", to: "14:15" });
  });

  it.each([
    ["too few days", drops(["13:00", "14:00"], ["13:00", "14:00"])],
    ["different times", drops(["08:00", "09:00"], ["09:30", "10:00"], ["11:00", "12:00"], ["13:00", "14:00"], ["15:00", "15:30"])],
    ["all day", drops(...Array.from({ length: 5 }, (): [string, string] => ["09:00", "15:00"]))],
  ])("says nothing for %s", (_, days) => expect(repeatedTime(days)).toBeNull());
});

describe("calendarSlots", () => {
  it("shows missing days as gaps", () => {
    const slots = calendarSlots([day("2026-03-01", "healthy"), day("2026-02-27", "fault")]);
    expect(slots.map((slot) => [slot.day, slot.result?.verdict])).toEqual([
      ["2026-02-27", "fault"],
      ["2026-02-28", undefined],
      ["2026-03-01", "healthy"],
    ]);
  });

  it("does not fill a gap of many years", () => {
    expect(calendarSlots([day("1970-01-01", "healthy"), day("2026-01-01", "healthy")])).toHaveLength(2);
  });
});

it("shows dates as written", () => expect(formatDay("2026-01-31")).toBe("31 Jan 2026"));

describe("errorMessage", () => {
  it.each([
    [{ detail: "Wrong email or password." }, "Wrong email or password."],
    [{ detail: [{ msg: "Too short" }, { msg: "Not an email" }] }, "Too short. Not an email"],
    [null, "Something went wrong. Please try again."],
  ])("reads the API's answer", (body, expected) => expect(errorMessage(body)).toBe(expected));
});
