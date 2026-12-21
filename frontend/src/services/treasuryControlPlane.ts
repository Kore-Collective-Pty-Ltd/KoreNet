/**
 * KCM1 -> KoreNet Treasury Token Control Plane client.
 *
 * Read-only classification surfaces plus the authorized release workflow
 * functions, per handoff KORENET-DLT-VAULT-KCM-DEPLOYMENT-001. All release
 * logic lives in the control plane; KCM1 never mutates authoritative
 * balances and KCM2-style oversight cannot create value here either.
 */

export const TREASURY_CP_URL =
  process.env.REACT_APP_TREASURY_CONTROL_PLANE_URL || 'https://treasury.korenet.cloud';

export interface FundsAggregate {
  classification: string;
  currency: string;
  description?: string;
  tokenizable?: boolean | string;
  mint_rule?: string;
  source_ledger?: string;
  authoritative_underlying_balance: string;
  eligible_backing: string;
  encumbered_balance: string;
  reserved_balance: string;
  available_balance: string;
  tokenized_amount: string;
  redeemed_amount: string;
  backing_ratio: string;
  reconciliation_variance: string;
  last_reconciled_at?: string;
  reconciliation_status: string;
  minting_frozen?: boolean;
  redemptions_frozen?: boolean;
}

export interface ReleaseRequest {
  request_id: string;
  correlation_id: string;
  state: string;
  asset: string;
  token_contract: string;
  blockchain_network: string;
  transfer_amount: string;
  destination_wallet: string;
  beneficiary_id: string;
  legal_entity_id: string;
  tx_hash?: string;
  failure_reason?: string;
}

export interface ReconciliationException {
  exception_id: string;
  error_code: string;
  severity: string;
  detail: string;
  state: string;
  classification?: string;
  created_at: string;
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  token?: string,
): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string>),
  };
  if (token) headers['Authorization'] = `Bearer ${token}`;
  const resp = await fetch(`${TREASURY_CP_URL}${path}`, { ...options, headers });
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    throw new Error(data.message || data.error || `HTTP ${resp.status}`);
  }
  return data as T;
}

export const treasuryControlPlane = {
  fundsAggregates: (token?: string) =>
    request<{ aggregates: FundsAggregate[] }>(
      '/v1/funds/aggregates', {}, token,
    ),
  fundsAggregate: (classification: string, token?: string) =>
    request<FundsAggregate>(
      `/v1/funds/aggregates/${classification}`, {}, token,
    ),
  reconciliationExceptions: (token?: string) =>
    request<{ exceptions: ReconciliationException[] }>(
      '/v1/reconciliation/exceptions', {}, token,
    ),
  listReleases: (state?: string, token?: string) =>
    request<ReleaseRequest[]>(
      `/v1/vault/releases${state ? `?state=${state}` : ''}`, {}, token,
    ),
  getRelease: (requestId: string, token?: string) =>
    request<ReleaseRequest>(`/v1/vault/releases/${requestId}`, {}, token),
  releaseAudit: (requestId: string, token?: string) =>
    request<{ request_id: string; events: unknown[] }>(
      `/v1/vault/releases/${requestId}/audit`, {}, token,
    ),
  createRelease: (payload: Record<string, unknown>, token?: string) =>
    request<ReleaseRequest>('/v1/vault/releases', {
      method: 'POST',
      body: JSON.stringify(payload),
    }, token),
  approveRelease: (
    requestId: string,
    approvalType: string,
    approver: string,
    token?: string,
  ) =>
    request<ReleaseRequest>(`/v1/vault/releases/${requestId}/approve`, {
      method: 'POST',
      body: JSON.stringify({ approval_type: approvalType, approver }),
    }, token),
  rejectRelease: (
    requestId: string,
    reason: string,
    actor: string,
    token?: string,
  ) =>
    request<ReleaseRequest>(`/v1/vault/releases/${requestId}/reject`, {
      method: 'POST',
      body: JSON.stringify({ reason, actor }),
    }, token),
  broadcastRelease: (requestId: string, token?: string) =>
    request<ReleaseRequest>(`/v1/vault/releases/${requestId}/broadcast`, {
      method: 'POST',
    }, token),
  reconcileRelease: (requestId: string, token?: string) =>
    request<ReleaseRequest>(`/v1/vault/releases/${requestId}/reconcile`, {
      method: 'POST',
    }, token),
};
