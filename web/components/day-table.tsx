import type { Day } from "@/lib/api";
import { describeSymptom, formatDay, formatKwh, formatPeriod, formatShare } from "@/lib/days";

import { VerdictMark } from "./verdict-mark";

export function DayTable({ days }: { days: Day[] }) {
  const hasStrings = days.some((day) => day.unit?.startsWith("string"));
  return (
    <section>
      <h2>Every day</h2>
      <div className="scroll" tabIndex={0} role="region" aria-label="Every day">
        <table>
          <thead>
            <tr>
              <th>Day</th>
              <th>Verdict</th>
              <th>Symptom</th>
              {hasStrings && <th>Weakest string</th>}
              <th className="number">Time with low power</th>
              <th className="number">Mostly between</th>
              <th className="number">Good sun</th>
              <th className="number">Energy lost</th>
            </tr>
          </thead>
          <tbody>
            {days.map((day) => (
              <tr key={day.day}>
                <td>{formatDay(day.day)}</td>
                <td><VerdictMark verdict={day.verdict} /></td>
                <td>{day.verdict === "fault" ? describeSymptom(day.symptom) : "–"}</td>
                {hasStrings && <td>{day.unit ?? "–"}</td>}
                <td className="number">{formatShare(day.low_share)}</td>
                <td className="number">{formatPeriod(day)}</td>
                <td className="number">{day.sun_hours.toFixed(1)} h</td>
                <td className="number">{day.verdict === "fault" ? formatKwh(day.lost_kwh) : "–"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
