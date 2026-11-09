import type { BankRecord, SettlementResult, TxEvent } from "./types";
import { BANKS } from "./data/registry";

const FEE_BPS = 0.001; // 0.001% per spec routing examples
// Same-origin proxy prefix (vite.config.ts → https://api.korenet.cloud) so
// browser fetches don't trip the production CORS policy. Override the field
// with a full URL if the dashboard is served from a korenet.cloud origin.
export const LIVE_API_DEFAULT = "/korenet-api";
const MIN_COLLATERAL_RATIO = 1.05;

const bySwift = (swift: string): BankRecord | undefined =>
  BANKS.find((b) => b.swift === swift);

async function sha256Hex(input: string): Promise<string> {
  const bytes = new TextEncoder().encode(input);
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(digest))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}

/** Client-side port of engine/korenet_engine.py — same pipeline order:
 *  resolve path -> screen -> lock -> settle. Latency is measured, never 0ms.
 *  With a paymentReference the tx id is anchored to the reference (settle-
 *  by-reference mode), matching KORE-REF-* derivation in the engine. */
export async function simulateSettlement(
  senderSwift: string,
  receiverSwift: string,
  amount: number,
  collateralAmount: number,
  beneficiaryAccount?: string,
  paymentReference?: string,
): Promise<SettlementResult> {
  const started = performance.now();
  const events: TxEvent[] = [];
  const ref = paymentReference?.trim();
  const beneficiary = beneficiaryAccount?.trim() || undefined;
  const txId = ref
    ? "KORE-REF-" + (await sha256Hex(ref)).slice(0, 16).toUpperCase()
    : "KORE-SIM-" +
      (
        await sha256Hex(
          `${senderSwift}|${receiverSwift}|${amount}|${beneficiary ?? ""}`,
        )
      )
        .slice(0, 16)
        .toUpperCase();

  const sender = bySwift(senderSwift);
  const receiver = bySwift(receiverSwift);
  if (!sender || !receiver) {
    return {
      txId,
      state: "FAILED",
      path: [],
      beneficiaryAccount: beneficiary,
      paymentReference: ref || undefined,
      fee: "0",
      latencyMs: performance.now() - started,
      travelRuleRequired: false,
      collateralFilingRequired: false,
      failureReason: "unknown bank in chain",
      events: [{ step: "ROUTE_FAILED" }],
    };
  }

  const path = [sender.swift, receiver.swift];
  events.push({
    step: "ROUTE_RESOLVED",
    detail:
      path.join(" -> ") + (beneficiary ? ` (acct: ${beneficiary})` : "") +
      (ref ? ` [ref: ${ref}]` : ""),
  });

  const travelRuleRequired = sender.region !== receiver.region && amount >= 1000;
  const collateralFilingRequired = amount >= 1_000_000;
  events.push({
    step: "COMPLIANCE_SCREENED",
    detail: `${path.join(", ")} | travelRule=${travelRuleRequired} | filing=${collateralFilingRequired}`,
  });

  if (collateralAmount < amount * MIN_COLLATERAL_RATIO) {
    return {
      txId,
      state: "FAILED",
      path,
      beneficiaryAccount: beneficiary,
      paymentReference: ref || undefined,
      fee: "0",
      latencyMs: performance.now() - started,
      travelRuleRequired,
      collateralFilingRequired,
      failureReason: `collateral ${collateralAmount} < 105% of ${amount}`,
      events,
    };
  }
  events.push({ step: "VAULT_LOCKED", detail: `${collateralAmount} USDC sealed` });
  events.push({ step: "SETTLED" });

  return {
    txId,
    state: "SETTLED",
    path,
    beneficiaryAccount: beneficiary,
    paymentReference: ref || undefined,
    fee: (amount * (FEE_BPS / 100)).toFixed(8),
    latencyMs: performance.now() - started,
    travelRuleRequired,
    collateralFilingRequired,
    events,
  };
}

export interface LivePaymentRequest {
  sourceVaultId: string;
  beneficiaryName: string;
  beneficiaryAccount: string;
  amount: number;
  currency: string;
  paymentType: string;
  reference?: string;
  signers: string[];
}

export interface LivePaymentResponse {
  status: number;
  body: unknown;
}

export interface VaultInfo {
  vaultId: string;
  vaultName?: string;
  balance?: number;
  currency?: string;
  owner?: string;
}

export interface LiveTransaction {
  id: string;
  paymentId?: string;
  uetr?: string;
  trn?: string;
  amount?: number;
  currency?: string;
  status?: string;
  settled?: boolean;
  bankName?: string;
  bankSwift?: string;
  sendingBankCode?: string;
  accountNumber?: string;
  vaultId?: string;
  createdAt?: string;
  settledAt?: string;
}

async function fetchJson(
  baseUrl: string,
  path: string,
  bearerToken?: string,
): Promise<LivePaymentResponse> {
  const headers: Record<string, string> = {};
  if (bearerToken) headers.Authorization = `Bearer ${bearerToken}`;
  const res = await fetch(`${baseUrl.replace(/\/+$/, "")}${path}`, { headers });
  const text = await res.text();
  let body: unknown = null;
  try {
    body = text ? JSON.parse(text) : null;
  } catch {
    body = text;
  }
  return { status: res.status, body };
}

/** GET /api/Vault/list — production vault inventory from fabric-data. */
export async function fetchVaults(
  baseUrl: string,
  bearerToken: string,
): Promise<{ status: number; vaults: VaultInfo[] }> {
  const res = await fetchJson(baseUrl, "/api/Vault/list", bearerToken);
  const vaults = Array.isArray((res.body as { vaults?: unknown[] })?.vaults)
    ? ((res.body as { vaults: VaultInfo[] }).vaults)
    : [];
  return { status: res.status, vaults };
}

/** GET /api/v1/ledger/transactions — settlement ledger, up to 1000 rows. */
export async function fetchTransactions(
  baseUrl: string,
  bearerToken: string,
): Promise<{ status: number; transactions: LiveTransaction[] }> {
  let res = await fetchJson(
    baseUrl,
    "/api/v1/ledger/transactions",
    bearerToken,
  );
  // Failover: some deployments serve the ledger surface at /ledger/* rather
  // than /api/v1/ledger/* — retry the canonical path on 4xx/5xx, never fake data.
  if (res.status >= 400) {
    res = await fetchJson(baseUrl, "/ledger/transactions", bearerToken);
  }
  const raw = (res.body as { transactions?: Record<string, unknown>[] })
    ?.transactions;
  const transactions: LiveTransaction[] = Array.isArray(raw)
    ? raw.map((t) => ({
        id: String(t.id ?? t.transaction_id ?? ""),
        paymentId: t.payment_id ? String(t.payment_id) : undefined,
        uetr: t.uetr ? String(t.uetr) : undefined,
        trn: t.trn ? String(t.trn) : undefined,
        amount: typeof t.amount === "number" ? t.amount : undefined,
        currency: t.currency ? String(t.currency) : undefined,
        status: t.status ? String(t.status) : undefined,
        settled: Boolean(t.settled),
        bankName: t.receiving_bank_name
          ? String(t.receiving_bank_name)
          : undefined,
        bankSwift: t.receiving_bank_code
          ? String(t.receiving_bank_code)
          : undefined,
        sendingBankCode: t.sending_bank_code
          ? String(t.sending_bank_code)
          : undefined,
        accountNumber: t.receiving_account_number
          ? String(t.receiving_account_number)
          : undefined,
        vaultId: t.vault_id ? String(t.vault_id) : undefined,
        createdAt: t.created_at ? String(t.created_at) : undefined,
        settledAt: t.settled_at ? String(t.settled_at) : undefined,
      }))
    : [];
  return { status: res.status, transactions };
}

/** POST /api/v1/payment/settlement — settle an existing payment by id. */
export async function liveSettlePayment(
  baseUrl: string,
  bearerToken: string,
  req: {
    paymentId: string;
    settlementMethod?: string;
    metadata?: Record<string, string>;
  },
): Promise<LivePaymentResponse> {
  const res = await fetch(`${baseUrl.replace(/\/+$/, "")}/api/v1/payment/settlement`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${bearerToken}`,
    },
    body: JSON.stringify({
      PaymentId: req.paymentId,
      SettlementMethod: req.settlementMethod ?? "RTGS",
      Metadata: req.metadata,
    }),
  });
  const text = await res.text();
  let body: unknown = null;
  try {
    body = text ? JSON.parse(text) : null;
  } catch {
    body = text;
  }
  return { status: res.status, body };
}

/** REAL execution — POST /api/v1/payment/execute on korenet-api.
 *  Requires a bearer token carrying the TransfersWrite policy claim.
 *  This moves real funds; the human operating the UI is the gate. */
export async function liveExecutePayment(
  baseUrl: string,
  bearerToken: string,
  req: LivePaymentRequest,
): Promise<LivePaymentResponse> {
  const res = await fetch(`${baseUrl.replace(/\/+$/, "")}/api/v1/payment/execute`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${bearerToken}`,
    },
    body: JSON.stringify({
      SourceVaultId: req.sourceVaultId,
      BeneficiaryName: req.beneficiaryName,
      BeneficiaryAccount: req.beneficiaryAccount,
      Amount: req.amount,
      Currency: req.currency,
      PaymentType: req.paymentType,
      Reference: req.reference,
      Signers: req.signers,
    }),
  });
  let body: unknown = null;
  const text = await res.text();
  try {
    body = text ? JSON.parse(text) : null;
  } catch {
    body = text;
  }
  return { status: res.status, body };
}

/** GET /api/v1/payment/status/{paymentId} — TransfersRead. */
export async function livePaymentStatus(
  baseUrl: string,
  bearerToken: string,
  paymentId: string,
): Promise<LivePaymentResponse> {
  const res = await fetch(
    `${baseUrl.replace(/\/+$/, "")}/api/v1/payment/status/${encodeURIComponent(paymentId)}`,
    { headers: { Authorization: `Bearer ${bearerToken}` } },
  );
  let body: unknown = null;
  const text = await res.text();
  try {
    body = text ? JSON.parse(text) : null;
  } catch {
    body = text;
  }
  return { status: res.status, body };
}
