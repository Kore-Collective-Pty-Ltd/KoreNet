import React, { useCallback, useEffect, useState } from 'react';
import { Award, RefreshCw, Shield, AlertTriangle, CheckCircle, XCircle, Clock } from 'lucide-react';

interface User {
  id: string;
  username: string;
  email: string;
  role: string;
  permissions: string[];
  koreId?: string;
  vipAddress?: string;
}

interface OmegaCertificationMatrixProps {
  user: User;
  token?: string | null;
  onUserAction?: (action: string) => void;
}

interface OmegaMatrixRowData {
  capabilityId: string;
  name: string;
  version: string;
  currentStatus: string;
  qualityScore: string | null;
  dimensionsPassing: number;
  gatesPassing: number;
  openCriticalDrift: number;
  openWorkItems: number;
  lastEvaluatedAt: string | null;
  latestAuditVerdict?: string | null;
  openAuditBlockers?: number;
}

interface OmegaMatrixResponse {
  scope: string;
  certifiedCount: number;
  totalCount: number;
  generatedAtUtc: string;
  rows: OmegaMatrixRowData[];
}

// The certification matrix feed served by korenet-azuresql-host. Reachable via
// the API gateway path or an explicit override where the host is exposed.
const MATRIX_URL =
  (import.meta.env.VITE_OMEGA_MATRIX_URL as string | undefined) ??
  `${import.meta.env.VITE_API_BASE_URL || 'https://api.korenet.cloud'}`;

const STATUS_TONE: Record<string, 'good' | 'warn' | 'bad' | 'idle'> = {
  CERTIFIED_PRODUCTION: 'good',
  PRODUCTION_VERIFIED: 'good',
  CERTIFICATION_PENDING: 'warn',
  DEPLOYED_UNVERIFIED: 'warn',
  DEPLOYMENT_PENDING: 'warn',
  IMPLEMENTED_UNVERIFIED: 'warn',
  TESTING: 'warn',
  PARTIALLY_IMPLEMENTED: 'warn',
  DISCOVERED: 'idle',
  NOT_DISCOVERED: 'idle',
  NOT_IMPLEMENTED: 'idle',
  REMEDIATION_REQUIRED: 'bad',
  BLOCKED_EXTERNAL_DEPENDENCY: 'bad',
  CERTIFICATION_SUSPENDED: 'bad',
  CERTIFICATION_REVOKED: 'bad',
  FAILED: 'bad',
};

const toneColor = (tone: 'good' | 'warn' | 'bad' | 'idle') =>
  ({ good: '#1a7f37', warn: '#9a6700', bad: '#cf222e', idle: '#57606a' })[tone];

export const OmegaCertificationMatrix: React.FC<OmegaCertificationMatrixProps> = ({
  token,
  onUserAction,
}) => {
  const [matrix, setMatrix] = useState<OmegaMatrixResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [lastRefresh, setLastRefresh] = useState<Date | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const authToken = token ?? localStorage.getItem('korenet_admin_token');
      const response = await fetch(`${MATRIX_URL}/api/v1/omega-matrix?scope=OMEGA`, {
        headers: authToken ? { Authorization: `Bearer ${authToken}` } : undefined,
      });
      if (!response.ok) {
        throw new Error(`matrix feed returned ${response.status}`);
      }
      const data = (await response.json()) as OmegaMatrixResponse;
      setMatrix(data);
      setError(null);
      setLastRefresh(new Date());
      onUserAction?.('omega-matrix-refreshed');
    } catch (e) {
      // An unreachable feed shows nothing rather than fabricated rows — the
      // matrix exists to report verified state, not to appear complete.
      setError(e instanceof Error ? e.message : 'matrix feed unreachable');
    } finally {
      setLoading(false);
    }
  }, [token, onUserAction]);

  useEffect(() => {
    load();
    const interval = setInterval(load, 30_000);
    return () => clearInterval(interval);
  }, [load]);

  const statusCell = (row: OmegaMatrixRowData) => {
    const tone = STATUS_TONE[row.currentStatus] ?? 'idle';
    const Icon = tone === 'good' ? CheckCircle : tone === 'bad' ? XCircle : tone === 'warn' ? AlertTriangle : Clock;
    return (
      <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6, color: toneColor(tone), fontWeight: 600 }}>
        <Icon size={14} />
        {row.currentStatus}
      </span>
    );
  };

  return (
    <div style={{ padding: 24, color: '#1f2328' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 16 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <Award size={22} />
          <h1 style={{ margin: 0, fontSize: 20 }}>Omega 20/20 Production Certification Matrix</h1>
        </div>
        <button
          onClick={load}
          disabled={loading}
          style={{ display: 'inline-flex', alignItems: 'center', gap: 6, padding: '6px 12px', cursor: 'pointer' }}
        >
          <RefreshCw size={14} className={loading ? 'spin' : undefined} />
          Refresh
        </button>
      </div>

      {error && (
        <div style={{ border: '1px solid #cf222e', borderRadius: 6, padding: 12, marginBottom: 16, color: '#cf222e' }}>
          Certification matrix feed unreachable: {error}. No data is shown — an
          absent feed is reported, never replaced with assumed status.
        </div>
      )}

      {matrix && (
        <>
          <div style={{ display: 'flex', gap: 24, marginBottom: 16 }}>
            <div>
              <div style={{ fontSize: 12, color: '#57606a' }}>Certification Coverage</div>
              <div style={{ fontSize: 24, fontWeight: 700 }}>
                {matrix.certifiedCount}/{matrix.totalCount}
              </div>
            </div>
            <div>
              <div style={{ fontSize: 12, color: '#57606a' }}>Scope</div>
              <div style={{ fontSize: 24, fontWeight: 700 }}>{matrix.scope}</div>
            </div>
            <div>
              <div style={{ fontSize: 12, color: '#57606a' }}>Feed generated</div>
              <div style={{ fontSize: 24, fontWeight: 700 }}>
                {new Date(matrix.generatedAtUtc).toLocaleTimeString()}
              </div>
            </div>
            {lastRefresh && (
              <div>
                <div style={{ fontSize: 12, color: '#57606a' }}>Last refresh</div>
                <div style={{ fontSize: 24, fontWeight: 700 }}>{lastRefresh.toLocaleTimeString()}</div>
              </div>
            )}
          </div>

          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
            <thead>
              <tr style={{ textAlign: 'left', borderBottom: '2px solid #d0d7de' }}>
                <th style={{ padding: '8px 6px' }}>Capability</th>
                <th style={{ padding: '8px 6px' }}>Version</th>
                <th style={{ padding: '8px 6px' }}>Status</th>
                <th style={{ padding: '8px 6px' }}>Quality</th>
                <th style={{ padding: '8px 6px' }}>Dimensions</th>
                <th style={{ padding: '8px 6px' }}>Gates</th>
                <th style={{ padding: '8px 6px' }}>MQSGA audit</th>
                <th style={{ padding: '8px 6px' }}>Audit blockers</th>
                <th style={{ padding: '8px 6px' }}>Critical drift</th>
                <th style={{ padding: '8px 6px' }}>Open work items</th>
                <th style={{ padding: '8px 6px' }}>Last evaluated</th>
              </tr>
            </thead>
            <tbody>
              {matrix.rows.map((row) => (
                <tr key={row.capabilityId} style={{ borderBottom: '1px solid #eaeef2' }}>
                  <td style={{ padding: '8px 6px' }}>
                    <div style={{ fontWeight: 600 }}>{row.name}</div>
                    <div style={{ fontSize: 11, color: '#57606a' }}>{row.capabilityId}</div>
                  </td>
                  <td style={{ padding: '8px 6px' }}>{row.version}</td>
                  <td style={{ padding: '8px 6px' }}>{statusCell(row)}</td>
                  <td style={{ padding: '8px 6px' }}>{row.qualityScore ?? '—'}</td>
                  <td style={{ padding: '8px 6px' }}>{row.dimensionsPassing}/16</td>
                  <td style={{ padding: '8px 6px' }}>{row.gatesPassing}/8</td>
                  <td style={{ padding: '8px 6px', color: row.latestAuditVerdict === 'ADVERSE' ? '#cf222e' : row.latestAuditVerdict === 'ASSURED' ? '#1a7f37' : '#57606a' }}>
                    {row.latestAuditVerdict ?? '—'}
                  </td>
                  <td style={{ padding: '8px 6px', color: (row.openAuditBlockers ?? 0) > 0 ? '#cf222e' : undefined }}>
                    {row.openAuditBlockers ?? 0}
                  </td>
                  <td style={{ padding: '8px 6px', color: row.openCriticalDrift > 0 ? '#cf222e' : undefined }}>
                    {row.openCriticalDrift}
                  </td>
                  <td style={{ padding: '8px 6px' }}>{row.openWorkItems}</td>
                  <td style={{ padding: '8px 6px' }}>
                    {row.lastEvaluatedAt ? new Date(row.lastEvaluatedAt).toLocaleString() : 'never'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>

          <p style={{ marginTop: 16, fontSize: 12, color: '#57606a', display: 'flex', alignItems: 'center', gap: 6 }}>
            <Shield size={14} />
            Status is derived from recorded evidence by the certification engine.
            It cannot be set from this console — certification requires every
            mandatory gate to pass and an authorised independent signature.
          </p>
        </>
      )}
    </div>
  );
};
