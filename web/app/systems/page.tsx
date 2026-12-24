"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { LoadState, Shell } from "@/components/shell";
import { postJson, type System } from "@/lib/api";
import { useLoad } from "@/lib/use-load";

export default function SystemsPage() {
  const router = useRouter();
  const { data: systems, error, reload } = useLoad<System[]>("/systems");
  const [formError, setFormError] = useState<string>();
  const [busy, setBusy] = useState(false);

  async function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const name = new FormData(event.currentTarget).get("name");
    setBusy(true);
    setFormError(undefined);
    try {
      const system = await postJson<System>("/systems", { name });
      router.push(`/systems/${system.id}`);
    } catch (problem) {
      setFormError((problem as Error).message);
      setBusy(false);
    }
  }

  return (
    <Shell>
      <h1>Your solar systems</h1>
      {!systems || error ? (
        <LoadState error={error} retry={reload} />
      ) : (
        <>
          {systems.length === 0 ? (
            <p>Add your first system, then upload its readings.</p>
          ) : (
            <ul className="rows">
              {systems.map((system) => (
                <li key={system.id}>
                  <Link href={`/systems/${system.id}`}>{system.name}</Link>
                </li>
              ))}
            </ul>
          )}
          <form className="inline" onSubmit={add}>
            <label>
              New system name
              <input name="name" maxLength={100} placeholder="Home rooftop" pattern=".*\S.*" title="Give the system a name" required />
            </label>
            <button className="primary" disabled={busy}>Add system</button>
          </form>
          {formError && <p role="alert" className="error">{formError}</p>}
        </>
      )}
    </Shell>
  );
}
