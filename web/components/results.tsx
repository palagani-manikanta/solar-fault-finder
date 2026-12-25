import type { Day } from "@/lib/api";
import {
  countVerdicts,
  describeSymptom,
  formatKwh,
  headline,
  mainSymptom,
  possibleCauses,
  VERDICT_ORDER,
  VERDICTS,
} from "@/lib/days";

import { DayChart } from "./day-chart";
import { DayTable } from "./day-table";
import { VerdictMark } from "./verdict-mark";

export function Results({ days }: { days: Day[] }) {
  const counts = countVerdicts(days);
  const lost = days.reduce((sum, day) => sum + day.lost_kwh, 0);
  const symptom = mainSymptom(days);

  return (
    <>
      <h1>{headline(days)}</h1>
      {counts.fault > 0 && (
        <p className="lead">
          About {formatKwh(lost)} lost on {counts.fault === 1 ? "that day" : "those days"}. The most common symptom is{" "}
          {describeSymptom(symptom)}, which can come from {possibleCauses(symptom)}. The readings alone cannot say which,
          so have the panels checked.
        </p>
      )}
      <dl className="counts">
        {VERDICT_ORDER.map((verdict) => (
          <div key={verdict}>
            <dt><VerdictMark verdict={verdict} /></dt>
            <dd className="count">{counts[verdict]} <span>{counts[verdict] === 1 ? "day" : "days"}</span></dd>
            <dd className="muted">{VERDICTS[verdict].meaning}</dd>
          </div>
        ))}
      </dl>
      <DayChart days={days} />
      <DayTable days={days} />
      <p className="muted">
        Expect some false alarms. On one real roof this method found 22 of 23 days with staged shade, with 2 false alarms
        in 108 other days. At a second place it flagged 7% to 27% of days, although nothing was known to have changed. Energy lost is an estimate measured before the inverter, counted on fault days only.
      </p>
    </>
  );
}
