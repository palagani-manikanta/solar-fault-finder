"use client";

import { useMemo, useState, type KeyboardEvent } from "react";

import type { Day } from "@/lib/api";
import { calendarSlots, describeSymptom, formatDay, formatKwh, formatShare, VERDICTS } from "@/lib/days";

const GRID = [1, 0.75, 0.5, 0.25, 0];
const FAULT_LIMIT = 0.25;
const MIN_SLOT_PX = 6;
const LONG_PERIOD = 120; // days that no longer fit on the screen

function describe(day: string, result: Day | null): string {
  if (!result) return `${formatDay(day)}: no readings`;
  const parts = [`${formatDay(day)}: ${VERDICTS[result.verdict].label.toLowerCase()}`];
  if (result.low_share !== null) parts.push(`power was low for ${formatShare(result.low_share)} of the sunny time`);
  if (result.verdict === "fault") parts.push(`${describeSymptom(result.symptom)}, about ${formatKwh(result.lost_kwh)} lost`);
  return parts.join(", ");
}

/** One bar per day. The table below the chart holds the same numbers. */
export function DayChart({ days }: { days: Day[] }) {
  const slots = useMemo(() => calendarSlots(days), [days]);
  const [chosen, setChosen] = useState<number>();
  if (slots.length === 0) return null;

  function move(event: KeyboardEvent) {
    const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
    if (!step) return;
    event.preventDefault();
    setChosen((now) => (now === undefined ? 0 : Math.min(slots.length - 1, Math.max(0, now + step))));
  }

  const selected = chosen === undefined ? undefined : slots[chosen];
  const minWidth = slots.length * MIN_SLOT_PX;
  return (
    <figure className="chart">
      <figcaption>
        <h2>Share of sunny time with low power</h2>
        <p aria-live="polite">
          {selected
            ? describe(selected.day, selected.result)
            : `Point at a day for details. At 25% or more, the day counts as a fault.${slots.length > LONG_PERIOD ? " Scroll sideways to see later days." : ""}`}
        </p>
      </figcaption>
      <div className="plot">
        <div className="axis" aria-hidden>
          {GRID.map((share) => <span key={share} style={{ bottom: `${share * 100}%` }}>{formatShare(share)}</span>)}
        </div>
        <div className="scroll">
          <div
            className="bars"
            style={{ minWidth }}
            role="group"
            tabIndex={0}
            aria-label="Bars by day. Use the left and right arrow keys."
            onKeyDown={move}
            onPointerLeave={() => setChosen(undefined)}
          >
            {GRID.map((share) => (
              <i key={share} className={share === FAULT_LIMIT ? "limit" : "grid"} style={{ bottom: `${share * 100}%` }} />
            ))}
            {slots.map(({ day, result }, index) => (
              <div
                key={day}
                className={index === chosen ? "slot chosen" : "slot"}
                onPointerEnter={() => setChosen(index)}
                onPointerDown={() => setChosen(index)}
              >
                {result && (
                  <div
                    className={`bar ${VERDICTS[result.verdict].tone}`}
                    style={{ height: `${(result.low_share ?? 0) * 100}%` }}
                  />
                )}
              </div>
            ))}
          </div>
          <div className="ends" style={{ minWidth }} aria-hidden>
            <span>{formatDay(slots[0].day)}</span>
            {slots.length > 1 && <span>{formatDay(slots[slots.length - 1].day)}</span>}
          </div>
        </div>
      </div>
    </figure>
  );
}
