"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useState } from "react";

import { LoadState, Shell } from "@/components/shell";
import { UploadForm } from "@/components/upload-form";
import { api, isUnfinished, type Analysis, type System } from "@/lib/api";
import { formatDay } from "@/lib/days";
import { useLoad } from "@/lib/use-load";

const STATUS = { queued: "Waiting", running: "Checking", done: "Ready", failed: "Could not be read" };

export default function SystemPage() {
  const { id } = useParams<{ id: string }>();
  const system = useLoad<System>(`/systems/${id}`);
  const uploads = useLoad<Analysis[]>(`/systems/${id}/analyses`, (all) => all.some(isUnfinished));
  const error = system.error ?? uploads.error;

  if (error || !system.data || !uploads.data) {
    return (
      <Shell>
        <LoadState
          error={error}
          retry={() => {
            system.reload();
            uploads.reload();
          }}
        />
      </Shell>
    );
  }

  return (
    <Shell>
      <nav><Link href="/systems">All systems</Link></nav>
      <h1>{system.data.name}</h1>
      {uploads.data.length > 0 && (
        <section>
          <h2>Results</h2>
          <ul className="rows">
            {uploads.data.map((analysis) => (
              <li key={analysis.id}>
                <Link href={`/analyses/${analysis.id}`}>{analysis.filename}</Link>
                <span className="muted">Uploaded {formatDay(analysis.created_at)}</span>
                <span>{STATUS[analysis.status]}</span>
              </li>
            ))}
          </ul>
        </section>
      )}
      <UploadForm systemId={id} />
      <DeleteSystem id={id} name={system.data.name} />
    </Shell>
  );
}

function DeleteSystem({ id, name }: { id: string; name: string }) {
  const router = useRouter();
  const [asking, setAsking] = useState(false);
  const [error, setError] = useState<string>();

  async function remove() {
    try {
      await api(`/systems/${id}`, { method: "DELETE" });
      router.push("/systems");
    } catch (problem) {
      setError((problem as Error).message);
    }
  }

  if (!asking) return <button className="link" onClick={() => setAsking(true)}>Delete this system</button>;
  return (
    <div className="stack">
      <p>Delete {name} and all its results? This cannot be undone.</p>
      {error && <p role="alert" className="error">{error}</p>}
      <div className="buttons">
        <button className="danger" onClick={remove}>Delete system</button>
        <button onClick={() => setAsking(false)}>Keep it</button>
      </div>
    </div>
  );
}
