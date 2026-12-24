import type { Verdict } from "@/lib/api";
import { VERDICTS } from "@/lib/days";

export function VerdictMark({ verdict }: { verdict: Verdict }) {
  const { icon, label, tone } = VERDICTS[verdict];
  return (
    <span className="verdict">
      <span className={`mark ${tone}`} aria-hidden>{icon}</span>
      {label}
    </span>
  );
}
