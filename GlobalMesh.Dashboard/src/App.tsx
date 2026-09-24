import React, { useEffect, useMemo, useState } from "react";
import "./App.css";

type NodeState = "ACTIVE" | "DEGRADED" | "OFFLINE" | string;

type MeshNode = {
  nodeId?: string;
  name?: string;
  region?: string | null;
  state?: NodeState;
  latencyMs?: number;
};

type MeshRoute = {
  from?: string;
  to?: string;
  type?: string;
  enabled?: boolean;
};

type EndpointStatus = {
  name: string;
  path: string;
  ok: boolean;
  message: string;
};

type OverviewResponse = {
  totalNodes?: number;
  activeNodes?: number;
  regions?: number;
  latencyP99Ms?: number;
  packetLossPct?: number;
};

type StatusResponse = {
  meshState?: string;
  nodesConnected?: number;
  corridorsMeshed?: number;
  partitionsActive?: number;
};

type MetricsResponse = {
  throughputMbps?: number;
  activeConnections?: number;
  routingTableSize?: number;
  syncLagMs?: number;
};

type NodesResponse = {
  nodes?: MeshNode[];
  total?: number;
  active?: number;
  degraded?: number;
  offline?: number;
};

type RoutesResponse = {
  routes?: MeshRoute[];
  total?: number;
  activeRoutes?: number;
};

type ServiceDiscoveryResponse = {
  sdState?: string;
  servicesRegistered?: number;
  healthyEndpoints?: number;
};

type DistributedSyncResponse = {
  syncState?: string;
  lagMs?: number;
  lastSyncAt?: string;
};

type SatelliteResponse = {
  satelliteNodes?: number;
  groundStations?: number;
  quantumRelays?: number;
  orbitState?: string;
};

type NetworkSummaryResponse = {
  date?: string;
  uptimePct?: number;
  avgLatencyMs?: number;
  peakThroughputMbps?: number;
};

type CrossSyncResponse = {
  synced?: boolean;
  targets?: string[];
};

const API_BASE = (import.meta.env.VITE_API_BASE || "").replace(/\/$/, "");

const meshEndpoints: ReadonlyArray<{ name: string; path: string }> = [
  { name: "Health", path: "/api/globalmesh-dashboard/health" },
  { name: "Readiness", path: "/api/globalmesh-dashboard/readiness" },
  { name: "Status", path: "/api/globalmesh-dashboard/status" },
  { name: "Overview", path: "/api/globalmesh-dashboard/overview" },
  { name: "Metrics", path: "/api/globalmesh-dashboard/metrics" },
  { name: "Nodes", path: "/api/globalmesh-dashboard/nodes" },
  { name: "Routes", path: "/api/globalmesh-dashboard/routes" },
  { name: "Service Discovery", path: "/api/globalmesh-dashboard/service-discovery/status" },
  { name: "Distributed Sync", path: "/api/globalmesh-dashboard/distributed-state/sync" },
  { name: "Satellite Mesh", path: "/api/globalmesh-dashboard/satellite/mesh" },
  { name: "Network Summary", path: "/api/globalmesh-dashboard/reporting/network-summary" },
];

function Badge({ ok, label }: { ok: boolean; label: string }) {
  const className = ok ? "gm-badge gm-badge-ok" : "gm-badge gm-badge-fail";
  return (
    <span className={className}>{label}</span>
  );
}

function StatCard({ label, value }: { label: string; value: number | string }) {
  return (
    <div className="gm-card">
      <div className="gm-card-subtitle">{label}</div>
      <div className="gm-stat-value">{value}</div>
    </div>
  );
}

async function fetchJson<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { Accept: "application/json" },
  });

  if (!response.ok) {
    throw new Error(`${path} returned HTTP ${response.status}`);
  }

  return (await response.json()) as T;
}

export default function App() {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [overview, setOverview] = useState<OverviewResponse>({});
  const [status, setStatus] = useState<StatusResponse>({});
  const [metrics, setMetrics] = useState<MetricsResponse>({});
  const [nodes, setNodes] = useState<NodesResponse>({ nodes: [] });
  const [routes, setRoutes] = useState<RoutesResponse>({ routes: [] });
  const [serviceDiscovery, setServiceDiscovery] = useState<ServiceDiscoveryResponse>({});
  const [distributedSync, setDistributedSync] = useState<DistributedSyncResponse>({});
  const [satellite, setSatellite] = useState<SatelliteResponse>({});
  const [networkSummary, setNetworkSummary] = useState<NetworkSummaryResponse>({});
  const [endpointStatuses, setEndpointStatuses] = useState<EndpointStatus[]>([]);

  const [syncMessage, setSyncMessage] = useState<string>("");
  const [syncRunning, setSyncRunning] = useState(false);
  const [reconnectingNode, setReconnectingNode] = useState<string | null>(null);

  const omegaUltraProfile = useMemo(
    () => ({
      mode: "OMEGA_ULTRA_SOVEREIGN_QUANTUM",
      lineage: "SOCVEREIGN_QUANTUM",
      automation: "ENABLED",
      crossIntegration: "LIVE",
    }),
    []
  );

  const loadData = async () => {
    setLoading(true);
    setError(null);

    const checks = await Promise.all(
      meshEndpoints.map(async (ep) => {
        try {
          await fetchJson<Record<string, unknown>>(ep.path);
          return { name: ep.name, path: ep.path, ok: true, message: "OK" } as EndpointStatus;
        } catch (err) {
          return {
            name: ep.name,
            path: ep.path,
            ok: false,
            message: err instanceof Error ? err.message : "Request failed",
          } as EndpointStatus;
        }
      })
    );
    setEndpointStatuses(checks);

    const [
      overviewRes,
      statusRes,
      metricsRes,
      nodesRes,
      routesRes,
      serviceRes,
      syncRes,
      satelliteRes,
      summaryRes,
    ] = await Promise.allSettled([
      fetchJson<OverviewResponse>("/api/globalmesh-dashboard/overview"),
      fetchJson<StatusResponse>("/api/globalmesh-dashboard/status"),
      fetchJson<MetricsResponse>("/api/globalmesh-dashboard/metrics"),
      fetchJson<NodesResponse>("/api/globalmesh-dashboard/nodes"),
      fetchJson<RoutesResponse>("/api/globalmesh-dashboard/routes"),
      fetchJson<ServiceDiscoveryResponse>("/api/globalmesh-dashboard/service-discovery/status"),
      fetchJson<DistributedSyncResponse>("/api/globalmesh-dashboard/distributed-state/sync"),
      fetchJson<SatelliteResponse>("/api/globalmesh-dashboard/satellite/mesh"),
      fetchJson<NetworkSummaryResponse>("/api/globalmesh-dashboard/reporting/network-summary"),
    ]);

    if (overviewRes.status === "fulfilled") setOverview(overviewRes.value);
    if (statusRes.status === "fulfilled") setStatus(statusRes.value);
    if (metricsRes.status === "fulfilled") setMetrics(metricsRes.value);
    if (nodesRes.status === "fulfilled") setNodes(nodesRes.value);
    if (routesRes.status === "fulfilled") setRoutes(routesRes.value);
    if (serviceRes.status === "fulfilled") setServiceDiscovery(serviceRes.value);
    if (syncRes.status === "fulfilled") setDistributedSync(syncRes.value);
    if (satelliteRes.status === "fulfilled") setSatellite(satelliteRes.value);
    if (summaryRes.status === "fulfilled") setNetworkSummary(summaryRes.value);

    const failedCount = [
      overviewRes,
      statusRes,
      metricsRes,
      nodesRes,
      routesRes,
      serviceRes,
      syncRes,
      satelliteRes,
      summaryRes,
    ].filter((x) => x.status === "rejected").length;

    if (failedCount > 0) {
      setError(`Partial data load: ${failedCount} endpoint(s) failed.`);
    }

    setLoading(false);
  };

  useEffect(() => {
    loadData().catch((err) => {
      setError(err instanceof Error ? err.message : "Failed to load dashboard");
      setLoading(false);
    });
  }, []);

  const runCrossIntegrationSync = async () => {
    setSyncRunning(true);
    setSyncMessage("");
    try {
      const response = await fetch(`${API_BASE}/api/globalmesh-dashboard/cross-integration/sync`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          operation: "manual-dashboard-sync",
          profile: omegaUltraProfile,
          requestedAt: new Date().toISOString(),
        }),
      });

      if (!response.ok) {
        throw new Error(`Sync failed with HTTP ${response.status}`);
      }

      const payload = (await response.json()) as CrossSyncResponse;
      const targets = payload.targets?.join(", ") || "No targets returned";
      setSyncMessage(`Cross-integration sync completed. Targets: ${targets}`);
      await loadData();
    } catch (err) {
      setSyncMessage(err instanceof Error ? err.message : "Cross-integration sync failed");
    } finally {
      setSyncRunning(false);
    }
  };

  const reconnectNode = async (nodeId: string) => {
    setReconnectingNode(nodeId);
    try {
      const response = await fetch(`${API_BASE}/api/globalmesh-dashboard/node/${encodeURIComponent(nodeId)}/reconnect`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          operation: "node-reconnect",
          profile: omegaUltraProfile,
          requestedAt: new Date().toISOString(),
        }),
      });
      if (!response.ok) {
        throw new Error(`Node reconnect failed (${response.status})`);
      }
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Node reconnect failed");
    } finally {
      setReconnectingNode(null);
    }
  };

  return (
    <div className="gm-page">
      <h1>Global Mesh Dashboard</h1>
      <div className="gm-row-gap">
        <strong>Profile:</strong> {omegaUltraProfile.mode} • <strong>Lineage:</strong> {omegaUltraProfile.lineage}
      </div>

      <div className="gm-row-gap">
        <Badge ok={status.meshState === "ACTIVE"} label={`Mesh ${status.meshState || "UNKNOWN"}`} />
        <Badge ok={(nodes.active ?? 0) >= 0} label={`Active Nodes ${nodes.active ?? 0}`} />
        <Badge ok={(serviceDiscovery.healthyEndpoints ?? 0) >= 0} label={`Healthy Endpoints ${serviceDiscovery.healthyEndpoints ?? 0}`} />
        <Badge ok={(networkSummary.uptimePct ?? 0) >= 99} label={`Uptime ${networkSummary.uptimePct ?? 0}%`} />
      </div>

      <div className="gm-stat-grid">
        <StatCard label="Total Nodes" value={overview.totalNodes ?? 0} />
        <StatCard label="Connected Nodes" value={status.nodesConnected ?? 0} />
        <StatCard label="Throughput (Mbps)" value={metrics.throughputMbps ?? 0} />
        <StatCard label="P99 Latency (ms)" value={overview.latencyP99Ms ?? 0} />
        <StatCard label="Sync Lag (ms)" value={metrics.syncLagMs ?? 0} />
        <StatCard label="Quantum Relays" value={satellite.quantumRelays ?? 0} />
      </div>

      <section className="gm-section">
        <h2>Endpoint Health</h2>
        <div className="gm-endpoint-grid">
          {endpointStatuses.map((ep) => (
            <div key={ep.path} className="gm-card">
              <div className="gm-card-title">{ep.name}</div>
              <div className="gm-card-subtitle">{ep.path}</div>
              <div className={ep.ok ? "gm-status-ok" : "gm-status-fail"}>{ep.ok ? "OPERATIONAL" : ep.message}</div>
            </div>
          ))}
        </div>
      </section>

      <section className="gm-section">
        <h2>Omega Ultra Sovereign Quantum Actions</h2>
        <div className="gm-action-row">
          <button
            type="button"
            onClick={runCrossIntegrationSync}
            disabled={syncRunning}
            className={syncRunning ? "gm-btn gm-btn-primary gm-btn-disabled" : "gm-btn gm-btn-primary"}
          >
            {syncRunning ? "Syncing..." : "Run Cross-Integration Sync"}
          </button>
          <button
            type="button"
            onClick={() => loadData()}
            className="gm-btn gm-btn-secondary"
          >
            Refresh Telemetry
          </button>
        </div>
        {syncMessage && <div className="gm-inline-message">{syncMessage}</div>}
      </section>

      <section className="gm-section">
        <h2>Nodes</h2>
        {(nodes.nodes || []).length === 0 ? (
          <div className="gm-muted">No nodes currently reported by the GlobalMesh API.</div>
        ) : (
          <div className="gm-node-grid">
            {(nodes.nodes || []).map((node, idx) => {
              const nodeId = node.nodeId || node.name || `node-${idx}`;
              return (
                <div key={nodeId} className="gm-card">
                  <div className="gm-card-title">{node.name || node.nodeId || "Unnamed Node"}</div>
                  <div className="gm-card-subtitle">Region: {node.region || "unknown"}</div>
                  <div className="gm-small-gap">State: {node.state || "UNKNOWN"}</div>
                  <div>Latency: {node.latencyMs ?? 0} ms</div>
                  <button
                    type="button"
                    onClick={() => reconnectNode(nodeId)}
                    disabled={reconnectingNode === nodeId}
                    className={reconnectingNode === nodeId ? "gm-btn gm-btn-dark gm-btn-disabled gm-top-gap" : "gm-btn gm-btn-dark gm-top-gap"}
                  >
                    {reconnectingNode === nodeId ? "Reconnecting..." : "Reconnect Node"}
                  </button>
                </div>
              );
            })}
          </div>
        )}
      </section>

      <section className="gm-section">
        <h2>Routes</h2>
        {(routes.routes || []).length === 0 ? (
          <div className="gm-muted">No mesh routes currently returned.</div>
        ) : (
          <ul>
            {(routes.routes || []).map((route, idx) => (
              <li key={`${route.from || "unknown"}-${route.to || "unknown"}-${idx}`}>
                {route.from || "?"} → {route.to || "?"} [{route.type || "unknown"}] — {route.enabled ? "Enabled" : "Disabled"}
              </li>
            ))}
          </ul>
        )}
      </section>

      {(loading || error) && (
        <div className={error ? "gm-inline-error" : "gm-muted gm-top-gap"}>
          {loading ? "Loading dashboard data..." : error}
        </div>
      )}

      <footer className="gm-footer">
        Service discovery: {serviceDiscovery.sdState || "UNKNOWN"} • Distributed sync: {distributedSync.syncState || "UNKNOWN"} • Last sync: {distributedSync.lastSyncAt || "n/a"}
      </footer>
    </div>
  );
}
