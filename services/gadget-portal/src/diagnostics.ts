import { authHeaders } from "./session";

// Client-side source failures are reported to the infrastructure error topic
// through nginx (/telemetry/error), which builds the event body server-side.
export type ReportState =
  | { kind: "idle" }
  | { kind: "reported"; source: string; correlationId: string; at: Date }
  | { kind: "failed"; source: string; correlationId: string; status: number | null; at: Date };

let state: ReportState = { kind: "idle" };
const listeners = new Set<(s: ReportState) => void>();

export function diagnosticState(): ReportState {
  return state;
}

export function subscribeDiagnostics(listener: (s: ReportState) => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

function publish(next: ReportState): void {
  state = next;
  listeners.forEach((l) => l(next));
}

export async function reportClientError(source: string): Promise<ReportState> {
  const correlationId = crypto.randomUUID();
  try {
    const res = await fetch("/telemetry/error", {
      method: "POST",
      headers: { "content-type": "application/json", "x-correlation-id": correlationId, ...(await authHeaders()) },
      body: JSON.stringify({ source }),
      signal: AbortSignal.timeout(10_000),
    });
    publish(
      res.ok
        ? { kind: "reported", source, correlationId, at: new Date() }
        : { kind: "failed", source, correlationId, status: res.status, at: new Date() },
    );
  } catch {
    publish({ kind: "failed", source, correlationId, status: null, at: new Date() });
  }
  return state;
}
