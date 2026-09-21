import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Network, RefreshCw, Server, Plus, AlertTriangle, ShieldAlert } from 'lucide-react';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'https://api.korenet.cloud';

interface NodeControlHubProps {
  user: { id: string; username: string; role: string; koreId?: string };
  token?: string | null;
}

interface MeshNode {
  serviceName: string;
  nodeType: string;
  region: string;
  healthy: boolean;
  status: string;
  circuitBreaker: string;
}

interface Topology {
  nodes: number;
  healthyNodes: number;
  unhealthyNodes: number;
}

// The mesh register/unregister operations are real, authenticated infra
// actions against KoreMeshController. They do NOT move money, but they DO
// mutate the live service mesh, so every write is gated behind a typed
// in-browser confirmation phrase; the API additionally enforces auth
// server-side. No action is ever taken without the operator confirming.
const REGISTER_PHRASE = 'REGISTER MESH NODE';
const DRAIN_PHRASE_PREFIX = 'DRAIN NODE ';

function authHeaders(token?: string | null): Record<string, string> {
  const t = token || localStorage.getItem('korenet_admin_token') || '';
  const headers: Record<string, string> = { 'Content-Type': 'application/json' };
  if (t) headers.Authorization = `Bearer ${t}`;
  return headers;
}

export const NodeControlHub: React.FC<NodeControlHubProps> = ({ token }) => {
  const [nodes, setNodes] = useState<MeshNode[]>([]);
  const [topology, setTopology] = useState<Topology | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [regionFilter, setRegionFilter] = useState('');

  // Gated register modal state.
  const [showRegister, setShowRegister] = useState(false);
  const [newNodeName, setNewNodeName] = useState('');
  const [newNodeType, setNewNodeType] = useState('STANDARD');
  const [confirmPhrase, setConfirmPhrase] = useState('');
  const [actionError, setActionError] = useState('');
  const [actionBusy, setActionBusy] = useState(false);

  const reload = useCallback(async () => {
    setIsLoading(true);
    setLoadError('');
    try {
      const q = regionFilter.trim() ? `?region=${encodeURIComponent(regionFilter.trim())}` : '';
      const [nodesRes, topoRes] = await Promise.all([
        fetch(`${API_BASE_URL}/api/KoreMesh/nodes${q}`, { headers: authHeaders(token) }),
        fetch(`${API_BASE_URL}/api/KoreMesh/topology`, { headers: authHeaders(token) }),
      ]);

      if (!nodesRes.ok) {
        throw new Error(`Live mesh node registry is not available (HTTP ${nodesRes.status})`);
      }
      const nodesPayload = await nodesRes.json();
      const raw = Array.isArray(nodesPayload) ? nodesPayload : nodesPayload.nodes;
      if (!Array.isArray(raw)) {
        throw new Error('Mesh node registry returned an invalid payload');
      }
      setNodes(
        raw.map((n: any) => ({
          serviceName: String(n.serviceName ?? n.nodeName ?? n.name ?? 'unknown'),
          nodeType: String(n.nodeType ?? n.version ?? n.type ?? 'STANDARD'),
          region: String(n.region ?? n.location ?? '—'),
          healthy: Boolean(n.healthy ?? (String(n.status ?? '').toLowerCase() === 'healthy')),
          status: String(n.status ?? (n.healthy ? 'HEALTHY' : 'UNKNOWN')),
          circuitBreaker: String(n.circuitBreaker ?? n.circuitBreakerState ?? '—'),
        })),
      );

      // Topology is best-effort context; a failure here does not blank the page.
      if (topoRes.ok) {
        const t = await topoRes.json();
        setTopology({
          nodes: Number(t.nodes ?? raw.length),
          healthyNodes: Number(t.healthyNodes ?? 0),
          unhealthyNodes: Number(t.unhealthyNodes ?? 0),
        });
      } else {
        setTopology(null);
      }
    } catch (error) {
      console.error('Failed to load live mesh nodes:', error);
      setNodes([]);
      setTopology(null);
      setLoadError(error instanceof Error ? error.message : 'Failed to load live mesh nodes');
    } finally {
      setIsLoading(false);
    }
  }, [regionFilter, token]);

  useEffect(() => {
    reload();
  }, [reload]);

  const registerNode = useCallback(async () => {
    setActionError('');
    if (!newNodeName.trim()) {
      setActionError('Node name is required.');
      return;
    }
    if (confirmPhrase.trim() !== REGISTER_PHRASE) {
      setActionError(`Type "${REGISTER_PHRASE}" exactly to confirm this mesh mutation.`);
      return;
    }
    setActionBusy(true);
    try {
      const res = await fetch(`${API_BASE_URL}/api/KoreMesh/node/register`, {
        method: 'POST',
        headers: authHeaders(token),
        body: JSON.stringify({ nodeName: newNodeName.trim(), nodeType: newNodeType.trim() || 'STANDARD' }),
      });
      if (!res.ok) {
        throw new Error(`Registration rejected by the mesh API (HTTP ${res.status})`);
      }
      setShowRegister(false);
      setNewNodeName('');
      setNewNodeType('STANDARD');
      setConfirmPhrase('');
      await reload();
    } catch (error) {
      setActionError(error instanceof Error ? error.message : 'Registration failed');
    } finally {
      setActionBusy(false);
    }
  }, [newNodeName, newNodeType, confirmPhrase, token, reload]);

  const drainNode = useCallback(
    async (serviceName: string) => {
      const phrase = window.prompt(
        `This will UNREGISTER "${serviceName}" from the live service mesh.\n` +
          `Type "${DRAIN_PHRASE_PREFIX}${serviceName}" exactly to confirm:`,
      );
      if (phrase !== `${DRAIN_PHRASE_PREFIX}${serviceName}`) {
        return; // not confirmed — no action
      }
      try {
        const res = await fetch(`${API_BASE_URL}/api/KoreMesh/node/${encodeURIComponent(serviceName)}`, {
          method: 'DELETE',
          headers: authHeaders(token),
        });
        if (!res.ok) {
          throw new Error(`Unregister rejected by the mesh API (HTTP ${res.status})`);
        }
        await reload();
      } catch (error) {
        setLoadError(error instanceof Error ? error.message : 'Unregister failed');
      }
    },
    [token, reload],
  );

  const summary = useMemo(() => {
    if (topology) return topology;
    const healthy = nodes.filter((n) => n.healthy).length;
    return { nodes: nodes.length, healthyNodes: healthy, unhealthyNodes: nodes.length - healthy };
  }, [topology, nodes]);

  return (
    <div style={{ padding: 24, color: '#e6eefc' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 20 }}>
        <Network size={26} />
        <div>
          <h1 style={{ margin: 0, fontSize: 22 }}>Nodes &amp; Supernodes</h1>
          <p style={{ margin: '2px 0 0', fontSize: 13, opacity: 0.7 }}>
            Live KoreMesh service-node registry &amp; topology · api/KoreMesh
          </p>
        </div>
        <button
          onClick={() => reload()}
          style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: 6, padding: '8px 14px', cursor: 'pointer' }}
        >
          <RefreshCw size={15} /> Refresh
        </button>
        <button
          onClick={() => {
            setActionError('');
            setShowRegister(true);
          }}
          style={{ display: 'flex', alignItems: 'center', gap: 6, padding: '8px 14px', cursor: 'pointer' }}
        >
          <Plus size={15} /> Register node
        </button>
      </div>

      {/* Topology summary */}
      <div style={{ display: 'flex', gap: 16, marginBottom: 20, flexWrap: 'wrap' }}>
        {[
          { label: 'Total nodes', value: summary.nodes },
          { label: 'Healthy', value: summary.healthyNodes },
          { label: 'Unhealthy', value: summary.unhealthyNodes },
        ].map((c) => (
          <div
            key={c.label}
            style={{ minWidth: 150, padding: 16, borderRadius: 8, background: 'rgba(255,255,255,0.05)', border: '1px solid rgba(255,255,255,0.1)' }}
          >
            <div style={{ fontSize: 12, opacity: 0.7 }}>{c.label}</div>
            <div style={{ fontSize: 26, fontWeight: 700 }}>{isLoading ? '…' : c.value}</div>
          </div>
        ))}
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginLeft: 'auto' }}>
          <input
            placeholder="Filter by region"
            value={regionFilter}
            onChange={(e) => setRegionFilter(e.target.value)}
            style={{ padding: '8px 12px', borderRadius: 6, border: '1px solid rgba(255,255,255,0.15)', background: 'rgba(0,0,0,0.2)', color: 'inherit' }}
          />
        </div>
      </div>

      {loadError && (
        <div
          style={{ display: 'flex', alignItems: 'center', gap: 10, padding: 14, marginBottom: 18, borderRadius: 8, background: 'rgba(220,60,60,0.12)', border: '1px solid rgba(220,60,60,0.4)' }}
        >
          <AlertTriangle size={18} />
          <span>{loadError} — live data unavailable; no values are shown rather than placeholder figures.</span>
        </div>
      )}

      {/* Node table */}
      <div style={{ borderRadius: 8, background: 'rgba(255,255,255,0.03)', border: '1px solid rgba(255,255,255,0.1)', overflow: 'hidden' }}>
        <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
          <thead>
            <tr style={{ textAlign: 'left', background: 'rgba(255,255,255,0.05)' }}>
              <th style={{ padding: 12 }}>Node</th>
              <th style={{ padding: 12 }}>Type</th>
              <th style={{ padding: 12 }}>Region</th>
              <th style={{ padding: 12 }}>Status</th>
              <th style={{ padding: 12 }}>Circuit breaker</th>
              <th style={{ padding: 12 }} />
            </tr>
          </thead>
          <tbody>
            {isLoading ? (
              <tr>
                <td colSpan={6} style={{ padding: 24, textAlign: 'center', opacity: 0.6 }}>
                  Loading live mesh nodes…
                </td>
              </tr>
            ) : nodes.length === 0 ? (
              <tr>
                <td colSpan={6} style={{ padding: 24, textAlign: 'center', opacity: 0.6 }}>
                  {loadError ? 'No data (endpoint unavailable).' : 'No mesh nodes registered.'}
                </td>
              </tr>
            ) : (
              nodes.map((n) => (
                <tr key={n.serviceName} style={{ borderTop: '1px solid rgba(255,255,255,0.06)' }}>
                  <td style={{ padding: 12, display: 'flex', alignItems: 'center', gap: 8 }}>
                    <Server size={14} /> {n.serviceName}
                  </td>
                  <td style={{ padding: 12 }}>{n.nodeType}</td>
                  <td style={{ padding: 12 }}>{n.region}</td>
                  <td style={{ padding: 12 }}>
                    <span
                      style={{ padding: '2px 8px', borderRadius: 12, fontSize: 11, background: n.healthy ? 'rgba(60,200,120,0.18)' : 'rgba(220,120,60,0.18)' }}
                    >
                      {n.status}
                    </span>
                  </td>
                  <td style={{ padding: 12 }}>{n.circuitBreaker}</td>
                  <td style={{ padding: 12, textAlign: 'right' }}>
                    <button onClick={() => drainNode(n.serviceName)} style={{ cursor: 'pointer', fontSize: 12 }}>
                      Drain / Unregister
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Supernodes — honest posture: not a managed registry today */}
      <div
        style={{ marginTop: 24, padding: 16, borderRadius: 8, background: 'rgba(255,255,255,0.03)', border: '1px solid rgba(255,255,255,0.1)' }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8 }}>
          <ShieldAlert size={18} />
          <h2 style={{ margin: 0, fontSize: 16 }}>Supernodes</h2>
        </div>
        <p style={{ margin: 0, fontSize: 13, opacity: 0.8, lineHeight: 1.6 }}>
          Supernodes (e.g. <code>BarclaysSupernode</code>) are not a managed mesh resource today — they exist as
          KoreOrchestrator personas / bridges (<code>PersonaIntegrationService</code>) and as cert-scoped roles in
          superadmin identity metadata. There is no supernode registry endpoint, so no supernode records are shown
          here rather than fabricated placeholders. Wire an orchestrator persona/bridge read endpoint to make this
          panel live.
        </p>
      </div>

      {/* Gated register modal */}
      {showRegister && (
        <div
          style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.6)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 1000 }}
          onClick={() => !actionBusy && setShowRegister(false)}
        >
          <div
            onClick={(e) => e.stopPropagation()}
            style={{ width: 420, maxWidth: '90vw', padding: 24, borderRadius: 10, background: '#0f1b34', border: '1px solid rgba(255,255,255,0.15)' }}
          >
            <h2 style={{ marginTop: 0, fontSize: 18 }}>Register mesh node</h2>
            <p style={{ fontSize: 12, opacity: 0.7 }}>
              This mutates the live service mesh. It does not move money. Confirm to proceed.
            </p>
            <label style={{ display: 'block', fontSize: 12, marginTop: 12 }}>Node name</label>
            <input
              value={newNodeName}
              onChange={(e) => setNewNodeName(e.target.value)}
              style={{ width: '100%', padding: '8px 12px', marginTop: 4, borderRadius: 6, border: '1px solid rgba(255,255,255,0.15)', background: 'rgba(0,0,0,0.25)', color: 'inherit' }}
            />
            <label style={{ display: 'block', fontSize: 12, marginTop: 12 }}>Node type</label>
            <input
              value={newNodeType}
              onChange={(e) => setNewNodeType(e.target.value)}
              style={{ width: '100%', padding: '8px 12px', marginTop: 4, borderRadius: 6, border: '1px solid rgba(255,255,255,0.15)', background: 'rgba(0,0,0,0.25)', color: 'inherit' }}
            />
            <label style={{ display: 'block', fontSize: 12, marginTop: 12 }}>
              Type <strong>{REGISTER_PHRASE}</strong> to confirm
            </label>
            <input
              value={confirmPhrase}
              onChange={(e) => setConfirmPhrase(e.target.value)}
              style={{ width: '100%', padding: '8px 12px', marginTop: 4, borderRadius: 6, border: '1px solid rgba(255,255,255,0.15)', background: 'rgba(0,0,0,0.25)', color: 'inherit' }}
            />
            {actionError && <div style={{ color: '#ff9a7a', fontSize: 12, marginTop: 10 }}>{actionError}</div>}
            <div style={{ display: 'flex', gap: 10, marginTop: 18, justifyContent: 'flex-end' }}>
              <button onClick={() => setShowRegister(false)} disabled={actionBusy} style={{ padding: '8px 14px', cursor: 'pointer' }}>
                Cancel
              </button>
              <button onClick={registerNode} disabled={actionBusy} style={{ padding: '8px 14px', cursor: 'pointer' }}>
                {actionBusy ? 'Registering…' : 'Confirm & register'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
