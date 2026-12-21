// Connectivity wiring for the dashboards unit.
//
// Provides a real HTTP data path for <SovereignControlPlaneDashboard>: the
// component renders caller-supplied props by default, but when an `endpoint`
// (or a deployed `window.__KORENET_API_BASE__`) is provided it polls the
// KoreNet control-plane API and renders live state.
//
// Convention: same fetch()-based client surface used by the estate's other
// JS/TS service clients — AbortController timeout, bearer token, and
// correlation-id propagation on every call.

import { useEffect, useRef, useState } from "react";

export const DEFAULT_CONTROL_PLANE_BASE_URL = "https://api.korenet.cloud";

export function resolveControlPlaneBaseUrl(explicit) {
  if (explicit) return String(explicit).replace(/\/+$/, "");
  if (typeof window !== "undefined" && window.__KORENET_API_BASE__) {
    return String(window.__KORENET_API_BASE__).replace(/\/+$/, "");
  }
  return DEFAULT_CONTROL_PLANE_BASE_URL;
}

// GET {baseUrl}/api/control-plane/state
// Expected shape: { cards: [], controls: [], correlationId, mode, title }
export async function fetchControlPlaneState({
  baseUrl,
  token,
  correlationId,
  timeoutMs = 10000,
  signal,
} = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  if (signal) {
    if (signal.aborted) {
      controller.abort();
    } else {
      signal.addEventListener("abort", () => controller.abort(), {
        once: true,
      });
    }
  }

  const headers = { Accept: "application/json" };
  if (token) headers["Authorization"] = `Bearer ${token}`;
  if (correlationId) headers["X-Correlation-Id"] = correlationId;

  try {
    const response = await fetch(
      `${resolveControlPlaneBaseUrl(baseUrl)}/api/control-plane/state`,
      { method: "GET", headers, signal: controller.signal }
    );
    if (!response.ok) {
      throw new Error(
        `control-plane state request failed: HTTP ${response.status}`
      );
    }
    return await response.json();
  } finally {
    clearTimeout(timer);
  }
}

// React hook — polls the control-plane API while `enabled` is true.
// Returns { cards, controls, correlationId, mode, title, state, lastError,
//           lastFetchedAt } where state is IDLE|CONNECTING|LIVE|DEGRADED.
export function useControlPlaneData({
  endpoint,
  token,
  correlationId,
  refreshMs = 30000,
  enabled = true,
} = {}) {
  const [data, setData] = useState({
    cards: null,
    controls: null,
    correlationId: null,
    mode: null,
    title: null,
    state: enabled ? "CONNECTING" : "IDLE",
    lastError: null,
    lastFetchedAt: null,
  });
  const timerRef = useRef(null);

  useEffect(() => {
    if (!enabled) {
      setData((d) => ({ ...d, state: "IDLE" }));
      return undefined;
    }

    let cancelled = false;
    const controller = new AbortController();

    const tick = async () => {
      try {
        const payload = await fetchControlPlaneState({
          baseUrl: endpoint,
          token,
          correlationId,
          signal: controller.signal,
        });
        if (cancelled) return;
        setData({
          cards: Array.isArray(payload.cards) ? payload.cards : null,
          controls: Array.isArray(payload.controls) ? payload.controls : null,
          correlationId: payload.correlationId || null,
          mode: payload.mode || null,
          title: payload.title || null,
          state: "LIVE",
          lastError: null,
          lastFetchedAt: new Date().toISOString(),
        });
      } catch (err) {
        if (cancelled || err.name === "AbortError") return;
        setData((d) => ({
          ...d,
          state: "DEGRADED",
          lastError: String(err && err.message ? err.message : err),
        }));
      }
      if (!cancelled && refreshMs > 0) {
        timerRef.current = setTimeout(tick, refreshMs);
      }
    };

    tick();
    return () => {
      cancelled = true;
      controller.abort();
      if (timerRef.current) clearTimeout(timerRef.current);
    };
  }, [endpoint, token, correlationId, refreshMs, enabled]);

  return data;
}
