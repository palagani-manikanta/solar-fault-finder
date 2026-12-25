export type System = { id: string; name: string; created_at: string };

export type Analysis = {
  id: string;
  system_id: string;
  filename: string;
  healthy_from: string;
  healthy_to: string;
  status: "queued" | "running" | "done" | "failed";
  error: string | null;
  created_at: string;
};

export type Verdict = "fault" | "cannot tell" | "healthy" | "too little sun";

export type Day = {
  day: string;
  verdict: Verdict;
  sun_hours: number;
  power_ratio: number | null;
  low_share: number | null;
  symptom: string | null;
  unit: string | null;
  lost_kwh: number;
  low_from: string | null;
  low_to: string | null;
};

export type AnalysisDetail = Analysis & { days: Day[] };

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

/** The API explains problems as a sentence, or as a list when a form field is wrong. */
export function errorMessage(body: unknown): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail[0]?.msg) return detail.map((item) => item.msg).join(". ");
  return "Something went wrong. Please try again.";
}

export async function api<T>(path: string, options?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, options);
  } catch {
    throw new ApiError(0, "Cannot reach the server. Check your connection and try again.");
  }
  if (!response.ok) throw new ApiError(response.status, errorMessage(await response.json().catch(() => null)));
  return response.status === 204 ? (undefined as T) : response.json();
}

export function postJson<T>(path: string, body: unknown): Promise<T> {
  return api<T>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export const isUnfinished = ({ status }: Analysis) => status === "queued" || status === "running";
