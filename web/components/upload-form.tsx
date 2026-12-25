"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { api, type Analysis } from "@/lib/api";

const EXAMPLE = { path: "/example.csv", from: "2022-01-25", to: "2022-02-07" };

export function UploadForm({ systemId }: { systemId: string }) {
  const router = useRouter();
  const [error, setError] = useState<string>();
  const [busy, setBusy] = useState(false);

  async function send(body: FormData) {
    setBusy(true);
    setError(undefined);
    try {
      const analysis = await api<Analysis>(`/systems/${systemId}/analyses`, { method: "POST", body });
      router.push(`/analyses/${analysis.id}`);
    } catch (problem) {
      setError((problem as Error).message);
      setBusy(false);
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const body = new FormData(event.currentTarget);
    if (String(body.get("healthy_from")) > String(body.get("healthy_to"))) {
      setError("The healthy period ends before it starts.");
      return;
    }
    void send(body);
  }

  async function tryExample() {
    const response = await fetch(EXAMPLE.path).catch(() => null);
    if (!response?.ok) {
      setError("The example file could not be loaded. Please try again.");
      return;
    }
    const body = new FormData();
    body.set("file", await response.blob(), "example.csv");
    body.set("healthy_from", EXAMPLE.from);
    body.set("healthy_to", EXAMPLE.to);
    await send(body);
  }

  return (
    <section className="card stack">
      <h2>Upload readings</h2>
      <form className="stack" onSubmit={submit}>
        <label>
          CSV file
          <input name="file" type="file" accept=".csv,text/csv" required />
          <small>
            Columns: timestamp, irradiance, voltage and current. For several strings, use voltage_1, current_1 and so on.
            If you have it, add panel_temperature or air_temperature in °C. It gives fewer false alarms.
          </small>
        </label>
        <fieldset>
          <legend>A period when the system worked well</legend>
          <div className="pair">
            <label>First day<input name="healthy_from" type="date" required /></label>
            <label>Last day<input name="healthy_to" type="date" required /></label>
          </div>
          <small>
            Everything is compared with this period, so pick days you trust. It needs at least 10 hours of good sun.
          </small>
        </fieldset>
        <label>
          Power lost for each °C of heat, in %
          <input name="heat_loss_percent" type="number" min="0" max="1" step="any" defaultValue="0.4" required />
          <small>
            The panel&apos;s datasheet lists it as the temperature coefficient of Pmax, for example −0.35%/°C. Enter it without the
            minus sign. Keep 0.4 if you do not know it. Only used when the file has a temperature.
          </small>
        </label>
        {error && <p role="alert" className="error">{error}</p>}
        <div className="buttons">
          <button className="primary" disabled={busy}>Check for faults</button>
          <button type="button" disabled={busy} onClick={tryExample}>Try the example</button>
        </div>
        <small>
          The example holds real readings from a roof in La Réunion, partly shaded on purpose by researchers. Averaged to
          15 minutes from <a href="https://zenodo.org/records/7157425">this dataset</a>, CC BY 4.0.
        </small>
      </form>
    </section>
  );
}
