import { z } from 'zod';

// Read-only retrieval of FNB's EFT unpaids status report.
//
// This is the inbound leg the reconciler has never had: FNB returns a per-transaction
// status keyed by the endToEndId we submitted, which is our pacs.002 equivalent. It is a
// PULL, so it does not require FNB to register a callback endpoint against us.
//
// Only this operation is implemented from KORE_COLLECTIVE.yaml. retrieveStatement and
// retrieveReport document no 200 response schema there (`description: ''`), so a parser
// for them would be invented rather than derived — request samples are needed from FNB
// before either can be written honestly.
//
// Nothing here moves money. There is deliberately no *_ALLOW_SEND gate, because there is
// nothing to gate: the only verbs are a token exchange and a status read.

const GATEWAY = 'https://api.p.fnb.co.za/apigateway';
const TOKEN_URL = `${GATEWAY}/oauth2/token/v2`;
const UNPAIDS_URL = `${GATEWAY}/paymentExecution/retrieveFilteredUnpaids/v1`;

export type RequestFn = typeof fetch;

// Shape taken verbatim from the documented 200 response. Numeric-looking fields are
// declared as strings because the spec types them `type: string` even where the example
// shows <integer>/<float>; coercing here would hide a contract change.
const statusReason = z.object({
  reason: z.string().optional(),
  additionalInformation: z.string().optional(),
}).passthrough();

const transactionInfoAndStatus = z.object({
  creditorAccount: z.string().optional(),
  originalEndToEndId: z.string().optional(),
  transactionStatus: z.string().optional(),
  statusReasonInformation: z.array(statusReason).default([]),
}).passthrough();

const originalPaymentInformation = z.object({
  debtorAccount: z.string().optional(),
  originalPaymentInformationId: z.string().optional(),
  paymentInformationStatus: z.string().optional(),
  transactionInfoAndStatus: z.array(transactionInfoAndStatus).default([]),
}).passthrough();

const statusReport = z.object({
  instructionId: z.string().optional(),
  groupStatus: z.string().optional(),
  originalPaymentInformation: z.array(originalPaymentInformation).default([]),
}).passthrough();

const pagination = z.object({
  lastPageIndicator: z.union([z.boolean(), z.string()]).optional(),
  currentPageNumber: z.union([z.number(), z.string()]).optional(),
  totalNumberOfPages: z.union([z.number(), z.string()]).optional(),
}).passthrough();

export const unpaidsResponseSchema = z.object({
  groupHeader: z.object({
    instructionId: z.string().optional(),
    creationDateTime: z.string().optional(),
    messagePagination: pagination.optional(),
  }).passthrough().optional(),
  customerUnpaidsPaymentStatusReportList: z.array(statusReport).default([]),
}).passthrough();

export type UnpaidsResponse = z.infer<typeof unpaidsResponseSchema>;

export interface UnpaidTransaction {
  instructionId?: string;
  groupStatus?: string;
  debtorAccount?: string;
  creditorAccount?: string;
  originalEndToEndId?: string;
  transactionStatus?: string;
  reasons: { reason?: string; additionalInformation?: string }[];
}

/** Flattens the nested report into one row per transaction, which is how it reconciles. */
export function flattenUnpaids(response: UnpaidsResponse): UnpaidTransaction[] {
  const rows: UnpaidTransaction[] = [];
  for (const report of response.customerUnpaidsPaymentStatusReportList) {
    for (const payment of report.originalPaymentInformation) {
      for (const transaction of payment.transactionInfoAndStatus) {
        rows.push({
          instructionId: report.instructionId,
          groupStatus: report.groupStatus,
          debtorAccount: payment.debtorAccount,
          creditorAccount: transaction.creditorAccount,
          originalEndToEndId: transaction.originalEndToEndId,
          transactionStatus: transaction.transactionStatus,
          reasons: transaction.statusReasonInformation,
        });
      }
    }
  }
  return rows;
}

/** `true` only when FNB positively says this is the last page; absent means keep going. */
export function isLastPage(response: UnpaidsResponse): boolean {
  const indicator = response.groupHeader?.messagePagination?.lastPageIndicator;
  if (typeof indicator === 'boolean') return indicator;
  if (typeof indicator === 'string') return indicator.trim().toLowerCase() === 'true';
  return false;
}

function requiredEnv(env: NodeJS.ProcessEnv, name: string): string {
  const value = env[name];
  if (!value) throw new Error(`${name} is not configured`);
  return value;
}

export async function acquireFnbToken(options: {
  env: NodeJS.ProcessEnv;
  environment: 'QA' | 'LIVE';
  correlationId: string;
  request?: RequestFn;
}): Promise<string> {
  const { env, environment, correlationId } = options;
  const request = options.request ?? fetch;
  // Same prefix rule as the EFT runbook: the credential profile, not the URL, is what
  // separates QA from LIVE on this gateway.
  const prefix = environment === 'LIVE' ? 'FNB_R1' : 'FNB_QA';
  const form = new URLSearchParams({
    grant_type: 'client_credentials',
    client_id: requiredEnv(env, `${prefix}_CLIENT_ID`),
    client_secret: requiredEnv(env, `${prefix}_CLIENT_SECRET`),
  });
  if (env[`${prefix}_SCOPE`]) form.set('scope', env[`${prefix}_SCOPE`]!);

  const response = await request(TOKEN_URL, {
    method: 'POST',
    redirect: 'error',
    signal: AbortSignal.timeout(30_000),
    headers: { 'content-type': 'application/x-www-form-urlencoded', 'x-correlation-id': correlationId },
    body: form.toString(),
  });
  if (!response.ok) throw new Error(`FNB OAuth failed: HTTP ${response.status}`);
  return z.object({ access_token: z.string().min(1) }).parse(await response.json()).access_token;
}

export interface UnpaidsPage {
  raw: string;
  parsed: UnpaidsResponse;
  transactions: UnpaidTransaction[];
  lastPage: boolean;
}

export async function retrieveFilteredUnpaids(options: {
  env: NodeJS.ProcessEnv;
  environment: 'QA' | 'LIVE';
  correlationId: string;
  body: Record<string, unknown>;
  token?: string;
  request?: RequestFn;
}): Promise<UnpaidsPage> {
  const { env, environment, correlationId, body } = options;
  const request = options.request ?? fetch;
  const token = options.token ?? await acquireFnbToken({ env, environment, correlationId, request });
  const prefix = environment === 'LIVE' ? 'FNB_R1' : 'FNB_QA';

  const headers: Record<string, string> = {
    authorization: `Bearer ${token}`,
    'content-type': 'application/json',
    accept: 'application/json',
    'X-Correlation-Id': correlationId,
  };
  if (env[`${prefix}_AUTH_CODE`]) headers['Auth_Code'] = env[`${prefix}_AUTH_CODE`]!;

  const response = await request(UNPAIDS_URL, {
    method: 'POST',
    redirect: 'error',
    signal: AbortSignal.timeout(30_000),
    headers,
    body: JSON.stringify(body),
  });

  // 400/403/500 carry {code,text}; surface both so the caller never sees a bare status.
  const raw = await response.text();
  if (!response.ok) {
    const error = z.object({ code: z.string().optional(), text: z.string().optional() })
      .safeParse(safeJson(raw));
    const detail = error.success && (error.data.code || error.data.text)
      ? ` (${error.data.code ?? ''} ${error.data.text ?? ''})`.replace(/\s+/g, ' ').trimEnd()
      : '';
    throw new Error(`FNB unpaids retrieval failed: HTTP ${response.status}${detail}`);
  }

  const parsed = unpaidsResponseSchema.parse(safeJson(raw));
  return { raw, parsed, transactions: flattenUnpaids(parsed), lastPage: isLastPage(parsed) };
}

function safeJson(raw: string): unknown {
  try {
    return JSON.parse(raw);
  } catch {
    throw new Error('FNB returned a non-JSON body');
  }
}
