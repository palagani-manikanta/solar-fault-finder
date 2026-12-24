"use client";

import Link from "next/link";
import { useParams } from "next/navigation";

import { Results } from "@/components/results";
import { LoadState, Shell } from "@/components/shell";
import { isUnfinished, type AnalysisDetail } from "@/lib/api";
import { formatDay } from "@/lib/days";
import { useLoad } from "@/lib/use-load";

export default function AnalysisPage() {
  const { id } = useParams<{ id: string }>();
  const { data, error, reload } = useLoad<AnalysisDetail>(`/analyses/${id}`, isUnfinished);
  if (!data || error) return <Shell><LoadState error={error} retry={reload} /></Shell>;

  return (
    <Shell>
      <nav><Link href={`/systems/${data.system_id}`}>Back to the system</Link></nav>
      {isUnfinished(data) && (
        <div role="status">
          <h1>Checking your readings</h1>
          <p>This usually takes a few seconds. The page updates by itself.</p>
        </div>
      )}
      {data.status === "failed" && (
        <>
          <h1>This file could not be checked</h1>
          <p role="alert" className="error">{data.error}</p>
        </>
      )}
      {data.status === "done" && <Results days={data.days} />}
      <p className="muted">
        {data.filename}, compared with {formatDay(data.healthy_from)} to {formatDay(data.healthy_to)}
      </p>
    </Shell>
  );
}
