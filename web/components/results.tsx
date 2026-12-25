import type { Day } from "@/lib/api";
import {
  countVerdicts,
  describeSymptom,
  formatKwh,
  headline,
  mainSymptom,
  possibleCauses,
  repeatedTime,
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
  const repeated = repeatedTime(days);

  return (
    <>
      <h1>{headline(days)}</h1>
      {counts.fault > 0 && (
        <p className="lead">
          About {formatKwh(lost)} lost on {counts.fault === 1 ? "that day" : "those days"}. The most common symptom is{" "}
          {describeSymptom(symptom)}
          {!repeated && <>, which can come from {possibleCauses(symptom)}</>}. The readings alone cannot say what causes it,
          so have the panels checked.
        </p>
      )}
      {repeated && (
        <p>
          <strong>Power usually drops at the same time of day, about {repeated.from} to {repeated.to}.</strong> This often
          means shade from something nearby, such as a tree, a wall or a chimney. Look at the panels at that time.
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
        Expect some false alarms. We tested this method on six working systems it had never seen, and it called 0.4% to 16% of
        their days a fault, 6% on average. Some of those days may be real shade. Energy lost is an estimate measured before the
        inverter, counted on fault days only.
      </p>
    </>
  );
}
