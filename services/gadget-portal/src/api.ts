import type {
  GraphSearchResult,
  Health,
  Overview,
  Posture,
} from "./types";
import { authHeaders, sessionHeaders } from "./session";

// Same-origin by default (nginx proxies /api + /health to korenet-prime);
// override with VITE_API_BASE for split deployments.
const API_BASE = (import.meta.env?.VITE_API_BASE ?? "").replace(/\/$/, "");

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly correlationId: string = crypto.randomUUID(),
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export async function getJson<T>(path: string): Promise<T> {
  const correlationId = crypto.randomUUID();
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { accept: "application/json", "x-correlation-id": correlationId, ...(await authHeaders()) },
    signal: AbortSignal.timeout(15_000),
    cache: "no-store",
  });
  if (!res.ok) {
    throw new ApiError(`GET ${path} failed`, res.status, correlationId);
  }
  return (await res.json()) as T;
}

async function postJson<T>(path: string, body: unknown, headers?: Record<string, string>): Promise<T> {
  const correlationId = crypto.randomUUID();
  const res = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: { "content-type": "application/json", accept: "application/json", "x-correlation-id": correlationId, ...(headers ?? (await authHeaders())) },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(15_000),
  });
  if (!res.ok) {
    throw new ApiError(`POST ${path} failed`, res.status, correlationId);
  }
  return (await res.json()) as T;
}

export const api = {
  login: (username: string, password: string) => postJson<unknown>("/session/login", { username, password }),
  // KoreNet JWT only: the backend can't revoke Entra tokens (they are cleared client-side).
  logout: () => postJson<unknown>("/session/logout", {}, sessionHeaders()),
  health: () => getJson<Health>("/health"),
  overview: () => getJson<Overview>("/api/v1/gadget/overview"),
  graphSearch: (query: string, limit = 10) =>
    postJson<GraphSearchResult>("/api/v1/graph/search", { query, limit }),
};

/**
 * Live overview via Server-Sent Events (`/api/v1/gadget/stream`), with graceful
 * teardown. Returns an unsubscribe function. Callers keep their polling loop as
 * a fallback for browsers/proxies without SSE.
 */
export function subscribeOverview(
  onData: (o: Overview) => void,
  onError?: () => void,
): () => void {
  const base = API_BASE;
  if (sessionHeaders().authorization) return () => undefined;
  const es = new EventSource(`${base}/api/v1/gadget/stream`);
  es.onmessage = (ev) => {
    try {
      onData(JSON.parse(ev.data) as Overview);
    } catch {
      onError?.();
    }
  };
  es.onerror = () => {
    onError?.();
  };
  return () => es.close();
}

// -- pure, unit-tested presentation helpers ---------------------------------
export function postureColor(posture: Posture): string {
  switch (posture) {
    case "GREEN":
      return "#1a7f37";
    case "AMBER":
      return "#bf8700";
    case "RED":
      return "#cf222e";
    default:
      return "#57606a";
  }
}

export function postureLabel(posture: Posture): string {
  switch (posture) {
    case "GREEN":
      return "All systems nominal";
    case "AMBER":
      return "Degraded — attention required";
    case "RED":
      return "Critical — immediate action";
    default:
      return "Unknown";
  }
}

/** Total count across a `{level: count}` map for headline badges. */
export function sumCounts(map: Record<string, number>): number {
  return Object.values(map).reduce((a, b) => a + b, 0);
}
