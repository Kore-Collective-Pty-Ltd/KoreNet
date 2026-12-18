// GlobalPI outbound ledger-sync instructions — JPMorgan treasury payment orders.
//
// One shared, spec-bound handler backs the seven GLOBALPI-OUT-20261007-*
// corridors. Each spec pins the instruction the runbook approves: the
// instructionId, the deterministic UETR the ledger-sync layer registered, the
// amount, the beneficiary suffix, the BIC, the rail and the corridor. Nothing
// outside the pinned values is executable.
//
// The handler submits a payment order to the KoreNet API's JPMorgan treasury
// endpoint. The sender account is NEVER carried through this process — the
// API resolves it from the Key Vault secret reference named in
// senderAccountSecretRef, which is why the manifest marks the sender account
// UNRESOLVED / REQUIRED_BEFORE_EXECUTION and this handler fails closed on any
// placeholder in that field.
//
// Every identifier in the result comes from the bank-facing API response.
// This code mints none, rejects locally-generated reference patterns, rejects
// any response marked synthetic, and treats a non-2xx or an incomplete
// success as UNKNOWN requiring bank inquiry — never as a failed payment and
// never as settlement. creditFinal is always false: settlement is claimed
// only by the ledger reconciler against real bank evidence.

import {
  DEFAULT_API_JWT_SIGNING_KEY_FILE,
  mintKoreNetApiServiceToken,
  resolveApiServiceToken,
} from './apiServiceAuth';

export type GlobalPiOutboundSpec = {
  runbookId: string;
  instructionId: string;
  uetr: string;
  rail: 'BOOK_TRANSFER' | 'FEDWIRE' | 'SWIFT_GPI';
  corridor: string;
  amount: string;
  currency: 'USD';
  purpose: string;
  beneficiaryId: string;
  beneficiaryName: string;
  beneficiaryBank: string;
  beneficiaryBic: string;
  beneficiaryAccountSuffix: string;
  beneficiaryRecordPath: string;
  // Open risk flags on the beneficiary record that the signed approval must
  // enumerate before the order can be submitted. Empty = none required.
  requiredRiskAttestations: readonly string[];
  // The screening status the beneficiary record must carry for this runbook.
  // OWNER_WAIVED is a waiver, not a clearance — the flags above still apply.
  screeningStatus: string;
  // When true, the handler must prepare a treasury reservation on this vault
  // before dispatch and commit it only after bank acceptance. Presence of the
  // vault id pins the exact source liquidity record into the signed approval.
  reserveBeforeInstruction?: boolean;
  sourceVaultId?: string;
};

const SHARED = {
  senderTreasuryId: 'TREASURY-AMERICAS-USD-001',
  senderBank: 'JPMorgan Chase',
  senderBic: 'CHASUS33XXX',
  requestedAction: 'SUBMIT_GLOBALPI_OUTBOUND_PAYMENT',
} as const;

export const GLOBALPI_OUTBOUND_SPECS: readonly GlobalPiOutboundSpec[] = Object.freeze([
  {
    runbookId: 'RB-GLOBALPI-JPM-BOZEMAN-BOOK-USD7777777-001',
    instructionId: 'GLOBALPI-OUT-20261007-001',
    uetr: 'c2fa8b4f-614d-554b-9789-5f80ceaedb7b',
    rail: 'BOOK_TRANSFER',
    corridor: 'JPM-INTERNAL-US',
    amount: '7777777.77',
    currency: 'USD',
    purpose: 'OWNER_DIRECTED_TRANSFER',
    beneficiaryId: 'BOZEMAN-JPM-001',
    beneficiaryName: 'William S Bozeman III',
    beneficiaryBank: 'JPMorgan Chase Bank, N.A.',
    beneficiaryBic: 'CHASUS33XXX',
    beneficiaryAccountSuffix: '0605',
    beneficiaryRecordPath: 'config/beneficiaries/william-bozeman-jpm.yaml',
    requiredRiskAttestations: [],
    screeningStatus: 'UNSPECIFIED',
  },
  {
    runbookId: 'RB-GLOBALPI-JPM-BOFA-FEDWIRE-USD7777777-001',
    instructionId: 'GLOBALPI-OUT-20261007-002',
    uetr: '4cd765ad-4108-5baa-874f-cebc359f31b0',
    rail: 'FEDWIRE',
    corridor: 'JPM-BOFA-US',
    amount: '7777777.77',
    currency: 'USD',
    purpose: 'OWNER_DIRECTED_TRANSFER',
    beneficiaryId: 'DELTA-ENERGIS-BOFA-001',
    beneficiaryName: 'Delta Energis LLC',
    beneficiaryBank: 'Bank of America, N.A.',
    beneficiaryBic: 'BOFAUS3NXXX',
    beneficiaryAccountSuffix: '9851',
    beneficiaryRecordPath: 'config/beneficiaries/delta-energis-bofa.yaml',
    requiredRiskAttestations: [],
    screeningStatus: 'UNSPECIFIED',
  },
  {
    runbookId: 'RB-GLOBALPI-JPM-CFSB-FEDWIRE-USD7777777-001',
    instructionId: 'GLOBALPI-OUT-20261007-003',
    uetr: 'ed111e29-59b0-53c7-9174-17492c82f980',
    rail: 'FEDWIRE',
    corridor: 'JPM-CFSB-US',
    amount: '7777777.77',
    currency: 'USD',
    purpose: 'OWNER_DIRECTED_TRANSFER',
    beneficiaryId: 'VANDAL-WISE-001',
    beneficiaryName: 'Guy R Vandal',
    beneficiaryBank: 'Community Federal Savings Bank (Wise USD)',
    beneficiaryBic: 'CMFGUS33XXX',
    beneficiaryAccountSuffix: '1214',
    beneficiaryRecordPath: 'config/beneficiaries/guy-vandal-wise.yaml',
    requiredRiskAttestations: [],
    screeningStatus: 'UNSPECIFIED',
  },
  {
    runbookId: 'RB-GLOBALPI-JPM-RBC-SWIFT-USD7777777-001',
    instructionId: 'GLOBALPI-OUT-20261007-004',
    uetr: 'd4119b9c-289c-5576-b130-03aeebb0f6d5',
    rail: 'SWIFT_GPI',
    corridor: 'JPM-RBC-CA',
    amount: '7777777.77',
    currency: 'USD',
    purpose: 'OWNER_DIRECTED_TRANSFER',
    beneficiaryId: 'VANDAL-WISE-001',
    beneficiaryName: 'Guy R Vandal',
    beneficiaryBank: 'Royal Bank of Canada',
    beneficiaryBic: 'ROYCCAT2XXX',
    beneficiaryAccountSuffix: '3395',
    beneficiaryRecordPath: 'config/beneficiaries/guy-vandal-wise.yaml#rbc-canada',
    requiredRiskAttestations: [],
    screeningStatus: 'UNSPECIFIED',
  },
  {
    runbookId: 'RB-GLOBALPI-JPM-WF-FEDWIRE-USD7777777-001',
    instructionId: 'GLOBALPI-OUT-20261007-005',
    uetr: 'a3ceae4c-2523-550f-9324-0047311b4eea',
    rail: 'FEDWIRE',
    corridor: 'JPM-WF-US',
    amount: '7777777.77',
    currency: 'USD',
    purpose: 'KORE COLLECTIVE LEGAL FEES AND PROPERTY',
    beneficiaryId: 'MLG-IOLTA-001',
    beneficiaryName: 'Media Law Group Inc IOLTA Attorney Trust Account',
    beneficiaryBank: 'Wells Fargo Bank, N.A.',
    beneficiaryBic: 'WFBIUS6SXXX',
    beneficiaryAccountSuffix: '8850',
    beneficiaryRecordPath: 'config/beneficiaries/mlg-iolta-beneficiary.yaml',
    requiredRiskAttestations: [],
    screeningStatus: 'UNSPECIFIED',
  },
  {
    runbookId: 'RB-GLOBALPI-JPM-EIB-SWIFT-USD477777777-001',
    instructionId: 'GLOBALPI-OUT-20261007-006',
    uetr: 'b00e2331-7e98-5204-9198-1c6808059116',
    rail: 'SWIFT_GPI',
    corridor: 'JPM-EIB-AE',
    amount: '477777777.77',
    currency: 'USD',
    purpose: 'OWNER_DIRECTED_TRANSFER',
    beneficiaryId: 'BEN-MEBL-3708501517102',
    // Registered legal name confirmed 2026-10-09 against the bank-issued CIS
    // account-details sheet; earlier repo artifacts had it shortened.
    beneficiaryName: 'Khadija Islam Perfume Trading L.L.C',
    beneficiaryBank: 'Emirates Islamic Bank',
    beneficiaryBic: 'MEBLAEADXXX',
    beneficiaryAccountSuffix: '7102',
    beneficiaryRecordPath:
      'config/accounts/beneficiaries/emirates-islamic-3708501517102-khadija.yaml',
    requiredRiskAttestations: [],
    screeningStatus: 'CLEARED',
  },
  {
    runbookId: 'RB-GLOBALPI-JPM-BCEY-SWIFT-USD477777777-001',
    instructionId: 'GLOBALPI-OUT-20261007-007',
    uetr: 'ffe7feac-7838-501e-a3f2-d17836f47fca',
    rail: 'SWIFT_GPI',
    corridor: 'JPM-BCEY-MV',
    amount: '477777777.77',
    currency: 'USD',
    purpose: 'OWNER_DIRECTED_TRANSFER',
    beneficiaryId: 'BCEYMVMV-BENEFICIARY-DELTA-RESORTS-001',
    beneficiaryName: 'DELTA RESORTS (PVT) LTD',
    beneficiaryBank: 'Bank of Ceylon, Male',
    beneficiaryBic: 'BCEYMVMV',
    beneficiaryAccountSuffix: '9633',
    beneficiaryRecordPath: 'config/beneficiaries/delta-resorts-maldives-beneficiary.yaml',
    // Screening is OWNER_WAIVED, not cleared. Every flag stays open on the
    // record and must be enumerated in the signed approval parameters.
    requiredRiskAttestations: ['DR-01', 'DR-02', 'DR-03', 'DR-04', 'DR-05'],
    screeningStatus: 'OWNER_WAIVED',
  },
  {
    runbookId: 'RB-GLOBALPI-JPM-BBVA-MX-SWIFT-USD688000-001',
    instructionId: 'GLOBALPI-OUT-20261201-001',
    uetr: '4e0f5407-52d3-5f28-9901-19257bc862f2',
    rail: 'SWIFT_GPI',
    corridor: 'JPM-BBVA-MX',
    amount: '688000.00',
    currency: 'USD',
    purpose: 'OWNER_DIRECTED_TRANSFER',
    beneficiaryId: 'BEN-BCMR-012180001914237546',
    beneficiaryName: 'AGRONEGOCIOS LAAD SA DE CV SOFOM ENR',
    beneficiaryBank: 'BBVA México',
    beneficiaryBic: 'BCMRMXMMXXX',
    // Canonical execution identifier is the 18-digit CLABE, not the shorter
    // local account number highlighted on the statement image.
    beneficiaryAccountSuffix: '7546',
    beneficiaryRecordPath: 'config/beneficiaries/agronegocios-laad-bbva-mx.yaml#bbva-mexico-usd-clabe',
    // Screening is incomplete. Every open flag must be enumerated in the
    // signed approval parameters as explicit owner risk acceptance.
    requiredRiskAttestations: ['BBVA-MX-01', 'BBVA-MX-02', 'BBVA-MX-03', 'BBVA-MX-04', 'BBVA-MX-05'],
    screeningStatus: 'UNSCREENED',
    reserveBeforeInstruction: true,
    sourceVaultId: 'CHASUS33_CORRIDOR',
  },
]);

export const GLOBALPI_OUTBOUND_RUNBOOK_IDS: readonly string[] =
  GLOBALPI_OUTBOUND_SPECS.map((spec) => spec.runbookId);

export function globalPiOutboundSpecFor(runbookId: string): GlobalPiOutboundSpec {
  const spec = GLOBALPI_OUTBOUND_SPECS.find((entry) => entry.runbookId === runbookId);
  if (!spec) throw new Error(`No GlobalPI outbound spec for runbookId=${runbookId}`);
  return spec;
}

export const GLOBALPI_JPM_DEFAULT_ENDPOINT_PATH = 'api/jpmorgan-treasury/payment-orders';

export type GlobalPiOutboundConfig = {
  apiBaseUrl: string;
  endpointPath: string;
  reservationPath: string;
  apiToken?: string;
  allowedHosts: string[];
  timeoutMs: number;
  jwtSigningKeyFile: string;
  tenantId: string;
};

export type GlobalPiOutboundRequest = (
  url: URL,
  init: RequestInit,
) => Promise<{ status: number; body: string }>;

export type GlobalPiOutboundResult = {
  status: 'SUBMITTED';
  runbookId: string;
  instructionId: string;
  uetr: string;
  correlationId: string;
  executedAt: string;
  verificationOnly: false;
  movementExecuted: true;
  bankInstructionSent: true;
  executionStatus: 'SUBMITTED';
  rail: GlobalPiOutboundSpec['rail'];
  corridor: string;
  senderTreasuryId: string;
  beneficiaryName: string;
  beneficiaryBic: string;
  amount: string;
  currency: 'USD';
  // All bank-issued. None of these are generated here.
  paymentId: string;
  bankReference: string;
  bankStatus: string;
  // Pre-ack/ack workflow. PRE_ACK = the API accepted the instruction but the
  // bank has not acknowledged it. ACKNOWLEDGED = the bank returned an
  // acknowledgement status (pain.002 ACTC/ACCP/ACWC or ACKNOWLEDGED). Ack is
  // derived only from the bank's own response fields — never assumed.
  ackStage: 'PRE_ACK' | 'ACKNOWLEDGED';
  bankAcknowledgedAt: string | null;
  // Submission is not settlement. The ledger-sync reconciler owns the
  // transition to SETTLED, and only on real bank evidence for this UETR.
  creditFinal: false;
  settlementEvidence: 'PENDING_BANK_CONFIRMATION';
  // Present only for specs pinned to reserve-before-instruction. COMMITTED is
  // the internal two-phase treasury reservation state; it is not bank credit.
  sourceVaultId?: string;
  treasuryReservationId?: string;
  treasuryReservationStatus?: 'COMMITTED';
};

type ExecuteOptions = {
  runbookId: string;
  parameters: Record<string, unknown>;
  correlationId: string;
  config?: GlobalPiOutboundConfig;
  request?: GlobalPiOutboundRequest;
};

// Reference shapes the synthetic connector and fabricating submit endpoints
// minted locally. A bank never returns these; if one appears, the response
// did not come from a bank.
const FABRICATED_REFERENCE =
  /^(INTL-PAY-|INTL-CNF-|INTL-UETR-|SYNTH-|SIM-|TEST-|WF-PAY-|WF-TRC-|ACH-|FEDWIRE-|FW-|GPI-)[A-Z0-9-]*$/i;

// Bank statuses that constitute an acknowledgement (ack stage of the
// pre-ack/ack workflow): pain.002 technical/profile acceptance codes and an
// explicit ACKNOWLEDGED state. Anything else — SUBMITTED, ACCEPTED,
// PROCESSING — means the instruction was accepted but is still awaiting the
// bank's ack: PRE_ACK.
const BANK_ACK_STATUSES = new Set(['ACKNOWLEDGED', 'ACTC', 'ACCP', 'ACWC']);

const PLACEHOLDER_VALUES = new Set([
  'pending', 'tbd', 'tba', 'n/a', 'na', 'none', 'null', 'unknown', 'unavailable',
  'awaiting', 'processing', 'test', 'placeholder', 'xxx', 'xxxx', '0', '-', '--',
  'unresolved', 'required_before_execution',
]);

function requiredString(value: unknown, name: string): string {
  if (typeof value !== 'string' || value.trim().length === 0) {
    throw new Error(`Missing required parameter: ${name}`);
  }
  return value.trim();
}

function requiredObject(value: unknown, name: string): Record<string, unknown> {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) {
    throw new Error(`Missing required parameter object: ${name}`);
  }
  return value as Record<string, unknown>;
}

function bankIssued(value: unknown, name: string): string {
  const raw = requiredString(value, name);
  if (PLACEHOLDER_VALUES.has(raw.toLowerCase())) {
    throw new Error(`${name} is a placeholder, not a bank-issued value`);
  }
  if (FABRICATED_REFERENCE.test(raw)) {
    throw new Error(`${name} matches a locally-generated reference pattern and is not bank-issued`);
  }
  return raw;
}

export function loadGlobalPiOutboundConfig(): GlobalPiOutboundConfig {
  const timeoutMs = Number(process.env['GLOBALPI_JPM_API_TIMEOUT_MS'] ?? '60000');
  if (!Number.isInteger(timeoutMs) || timeoutMs < 1000 || timeoutMs > 360000) {
    throw new Error('GLOBALPI_JPM_API_TIMEOUT_MS must be an integer between 1000 and 360000');
  }
  return {
    apiBaseUrl: process.env['GLOBALPI_JPM_API_BASE_URL']?.trim()
      || 'http://korenet-api.default.svc.cluster.local:8080',
    endpointPath: process.env['GLOBALPI_JPM_ENDPOINT_PATH']?.trim()
      || GLOBALPI_JPM_DEFAULT_ENDPOINT_PATH,
    reservationPath: process.env['GLOBALPI_JPM_RESERVATIONS_PATH']?.trim()
      || 'api/v1/treasury/reservations',
    apiToken: process.env['GLOBALPI_JPM_API_TOKEN']?.trim() || undefined,
    allowedHosts: (process.env['GLOBALPI_JPM_ALLOWED_HOSTS']
      || 'korenet-api.default.svc.cluster.local')
      .split(',').map((host) => host.trim().toLowerCase()).filter(Boolean),
    timeoutMs,
    jwtSigningKeyFile: process.env['GLOBALPI_JPM_JWT_SIGNING_KEY_FILE']?.trim()
      || process.env['GLOBALPI_JPM_JWT_SECRET_FILE']?.trim()
      || DEFAULT_API_JWT_SIGNING_KEY_FILE,
    tenantId: process.env['GLOBALPI_JPM_TENANT_ID']?.trim() || 'vector-zulu',
  };
}

export function mintGlobalPiApiToken(secret: string, nowSeconds = Math.floor(Date.now() / 1000)): string {
  return mintKoreNetApiServiceToken(secret, nowSeconds);
}

function resolveApiToken(config: GlobalPiOutboundConfig): string {
  return resolveApiServiceToken(
    config.apiToken, config.jwtSigningKeyFile, 'GlobalPI outbound payment API signing key',
  );
}

function validateBaseUrl(config: GlobalPiOutboundConfig): URL {
  let url: URL;
  try {
    url = new URL(config.apiBaseUrl.endsWith('/') ? config.apiBaseUrl : `${config.apiBaseUrl}/`);
  } catch {
    throw new Error('GLOBALPI_JPM_API_BASE_URL must be a valid absolute URL');
  }
  const internalHttp = url.protocol === 'http:' && url.hostname.endsWith('.svc.cluster.local');
  if (url.protocol !== 'https:' && !internalHttp) {
    throw new Error('GlobalPI outbound payment API base URL must use HTTPS or in-cluster HTTP');
  }
  if (!config.allowedHosts.includes(url.hostname.toLowerCase())) {
    throw new Error('GlobalPI outbound payment API host is not allowlisted');
  }
  return url;
}

function parseResponse(body: string): Record<string, unknown> {
  let parsed: unknown;
  try {
    parsed = JSON.parse(body) as unknown;
  } catch {
    throw new Error('GlobalPI outbound payment response is malformed JSON');
  }
  return requiredObject(parsed, 'GlobalPI outbound payment response');
}

function readApiField(record: Record<string, unknown>, name: string): unknown {
  return record[name] ?? record[name.charAt(0).toUpperCase() + name.slice(1)];
}

export async function executeGlobalPiOutbound(
  options: ExecuteOptions,
): Promise<GlobalPiOutboundResult> {
  const { runbookId, parameters, correlationId } = options;
  const spec = globalPiOutboundSpecFor(runbookId);

  // Every approval-pinned field must arrive as a parameter equal to the spec.
  const expected: Record<string, string> = {
    instructionId: spec.instructionId,
    uetr: spec.uetr,
    senderTreasuryId: SHARED.senderTreasuryId,
    senderBic: SHARED.senderBic,
    beneficiaryId: spec.beneficiaryId,
    beneficiaryName: spec.beneficiaryName,
    beneficiaryBic: spec.beneficiaryBic,
    amount: spec.amount,
    currency: spec.currency,
    rail: spec.rail,
    corridor: spec.corridor,
    purpose: spec.purpose,
    beneficiaryScreeningStatus: spec.screeningStatus,
  };
  for (const [name, value] of Object.entries(expected)) {
    if (requiredString(parameters[name], name) !== value) {
      throw new Error(`${name} must be ${value}`);
    }
  }

  // The sender account is resolved by the API from a Key Vault reference. A
  // placeholder or inline account number is refused both ways: the runbook
  // approves a vault reference, not a number typed at the console.
  const senderAccountSecretRef = requiredString(
    parameters['senderAccountSecretRef'], 'senderAccountSecretRef',
  );
  if (
    PLACEHOLDER_VALUES.has(senderAccountSecretRef.toLowerCase())
    || /^\d{6,}$/.test(senderAccountSecretRef)
    || senderAccountSecretRef.includes(' ')
  ) {
    throw new Error(
      'senderAccountSecretRef must be a Key Vault secret reference (e.g. koreconfigsa/<name>), '
      + 'not a placeholder or a raw account number',
    );
  }

  // The runbook approves the beneficiary account by its last four; the full
  // number is supplied at execution and must resolve to that account.
  const beneficiaryAccountNumber = requiredString(
    parameters['beneficiaryAccountNumber'], 'beneficiaryAccountNumber',
  );
  if (!/^[\dA-Z]{4,34}$/i.test(beneficiaryAccountNumber)) {
    throw new Error('beneficiaryAccountNumber must be 4 to 34 alphanumeric characters');
  }
  if (!beneficiaryAccountNumber.toUpperCase().endsWith(spec.beneficiaryAccountSuffix)) {
    throw new Error(
      `beneficiaryAccountNumber must end with the approved suffix ${spec.beneficiaryAccountSuffix}`,
    );
  }

  // Every open risk flag on the beneficiary record must be enumerated in the
  // signed approval parameters. A waiver that does not name the flags is not
  // a waiver of them.
  const riskAttestations = parameters['riskAttestations'];
  if (spec.requiredRiskAttestations.length > 0) {
    if (!Array.isArray(riskAttestations)) {
      throw new Error(
        `riskAttestations must enumerate ${spec.requiredRiskAttestations.join(', ')}`,
      );
    }
    const attested = new Set(riskAttestations.map((flag) => String(flag)));
    const missing = spec.requiredRiskAttestations.filter((flag) => !attested.has(flag));
    if (missing.length > 0) {
      throw new Error(`riskAttestations missing required flags: ${missing.join(', ')}`);
    }
  } else if (riskAttestations !== undefined && !Array.isArray(riskAttestations)) {
    throw new Error('riskAttestations must be an array when provided');
  }

  const intent = requiredObject(parameters['executionIntentObject'], 'executionIntentObject');
  if (intent['runbookId'] !== runbookId) {
    throw new Error('executionIntentObject.runbookId mismatch');
  }
  if (intent['requestedAction'] !== SHARED.requestedAction) {
    throw new Error(`executionIntentObject.requestedAction must be ${SHARED.requestedAction}`);
  }
  if (intent['instructionId'] !== spec.instructionId) {
    throw new Error('executionIntentObject.instructionId mismatch');
  }
  if (intent['verificationOnly'] !== false) {
    throw new Error('executionIntentObject.verificationOnly must be false');
  }

  if (parameters['clearedFundsAttested'] !== true) {
    throw new Error('clearedFundsAttested must be true: overdraft and credit-line funding are prohibited');
  }
  if (parameters['complianceCleared'] !== true) {
    throw new Error('complianceCleared must be true and attested by the operator');
  }

  let sourceVaultId: string | undefined;
  if (spec.reserveBeforeInstruction === true) {
    if (!spec.sourceVaultId) {
      throw new Error(`Runbook ${spec.runbookId} requires a source vault reservation but has no pinned sourceVaultId`);
    }
    sourceVaultId = requiredString(parameters['sourceVaultId'], 'sourceVaultId');
    if (sourceVaultId !== spec.sourceVaultId) {
      throw new Error(`sourceVaultId must be ${spec.sourceVaultId}`);
    }
  }

  const amountNumber = Number(spec.amount);
  if (amountNumber.toFixed(2) !== spec.amount) {
    throw new Error('Amount does not round-trip exactly and cannot be transmitted');
  }

  const config = options.config ?? loadGlobalPiOutboundConfig();
  if (config.allowedHosts.length === 0) {
    throw new Error('GlobalPI outbound payment API allowed host list is empty');
  }
  const request = options.request ?? (async (url: URL, init: RequestInit) => {
    const response = await fetch(url, init);
    return { status: response.status, body: await response.text() };
  });
  const token = resolveApiToken(config);
  const baseUrl = validateBaseUrl(config);
  const authHeaders = {
    authorization: `Bearer ${token}`,
    accept: 'application/json',
    'content-type': 'application/json',
    'x-correlation-id': correlationId,
    // The treasury/payment-order API fails closed without an explicit tenant
    // scope; vector-zulu is the owner-confirmed tenant for this payment plane.
    'x-tenant-id': config.tenantId,
  };

  let treasuryReservationId: string | undefined;
  if (spec.reserveBeforeInstruction === true && sourceVaultId) {
    const reservationBasePath = config.reservationPath.replace(/^\/+|\/+$/g, '');
    const reservationMetadata = JSON.stringify(JSON.stringify({
      runbookId: spec.runbookId,
      instructionId: spec.instructionId,
      uetr: spec.uetr,
      rail: spec.rail,
      corridor: spec.corridor,
      beneficiaryBic: spec.beneficiaryBic,
      beneficiaryAccountSuffix: spec.beneficiaryAccountSuffix,
    }));
    // Amount is emitted as the exact decimal literal. Passing money through a
    // JavaScript number here would make large x.xx values depend on IEEE-754
    // rounding before the API's decimal model binder sees them.
    const prepareBody = `{"request":${JSON.stringify(`GlobalPI reserve-before-instruction ${spec.instructionId}`)},`
      + `"vaultId":${JSON.stringify(sourceVaultId)},"amount":${spec.amount},`
      + `"currency":${JSON.stringify(spec.currency)},"idempotencyKey":${JSON.stringify(spec.uetr)},`
      + `"ttlSeconds":86400,"correlationId":${JSON.stringify(correlationId)},`
      + `"metadata":${reservationMetadata},"purpose":${JSON.stringify(spec.purpose)}}`;
    const prepareResponse = await request(
      new URL(`${reservationBasePath}/prepare`, baseUrl),
      {
        method: 'POST',
        headers: authHeaders,
        body: prepareBody,
        signal: AbortSignal.timeout(config.timeoutMs),
      },
    );
    if (prepareResponse.status < 200 || prepareResponse.status >= 300) {
      const detail = prepareResponse.body.replace(/\s+/g, ' ').trim().slice(0, 500);
      throw new Error(
        `${spec.instructionId} source treasury reservation was not prepared; payment instruction not sent`
        + (detail ? `: HTTP ${prepareResponse.status} ${detail}` : `: HTTP ${prepareResponse.status}`),
      );
    }
    let prepared: Record<string, unknown>;
    try {
      prepared = parseResponse(prepareResponse.body);
    } catch {
      throw new Error('Treasury reservation prepare response is malformed; payment instruction not sent');
    }
    const reservationId = requiredString(readApiField(prepared, 'reservationId'), 'reservationId');
    if (
      PLACEHOLDER_VALUES.has(reservationId.toLowerCase())
      || !/^[A-Za-z0-9-]{8,64}$/.test(reservationId)
    ) {
      throw new Error('Treasury reservation response did not carry a usable reservationId; payment instruction not sent');
    }
    if (requiredString(readApiField(prepared, 'status'), 'reservation status').toUpperCase() !== 'RESERVED') {
      throw new Error('Treasury reservation is not RESERVED; payment instruction not sent');
    }
    if (requiredString(readApiField(prepared, 'vaultId'), 'reservation vaultId') !== sourceVaultId) {
      throw new Error('Treasury reservation echoed a different source vault; payment instruction not sent');
    }
    if (requiredString(readApiField(prepared, 'currency'), 'reservation currency') !== spec.currency) {
      throw new Error('Treasury reservation echoed a different currency; payment instruction not sent');
    }
    const reservedAmount = Number(readApiField(prepared, 'amount'));
    if (!Number.isFinite(reservedAmount) || reservedAmount.toFixed(2) !== spec.amount) {
      throw new Error('Treasury reservation echoed a different amount; payment instruction not sent');
    }
    treasuryReservationId = reservationId;
  }

  const response = await request(
    new URL(config.endpointPath.replace(/^\/+/, ''), baseUrl),
    {
      method: 'POST',
      headers: {
        ...authHeaders,
        // The UETR is the idempotency key: the ledger-sync instruction, the
        // payment order and the bank evidence all share one identity.
        'x-idempotency-key': spec.uetr,
        'x-uetr': spec.uetr,
      },
      body: JSON.stringify({
        runbookId: spec.runbookId,
        instructionId: spec.instructionId,
        uetr: spec.uetr,
        senderTreasuryId: SHARED.senderTreasuryId,
        senderAccountSecretRef,
        beneficiaryName: spec.beneficiaryName,
        beneficiaryBank: spec.beneficiaryBank,
        beneficiaryBic: spec.beneficiaryBic,
        beneficiaryAccountNumber,
        // JpmorganTreasuryPaymentOrderRequest.Amount is a string on the API
        // model — a JSON number fails model binding with HTTP 400. The
        // amountNumber round-trip check above still proves no drift.
        amount: spec.amount,
        currency: spec.currency,
        rail: spec.rail,
        corridor: spec.corridor,
        remittanceInfo: spec.purpose,
      }),
      signal: AbortSignal.timeout(config.timeoutMs),
    },
  );

  // A timeout or non-2xx leaves the payment order in an UNKNOWN state. It is
  // never safe to retry a seven-or-eight-figure debit automatically; this
  // surfaces for bank inquiry.
  if (response.status < 200 || response.status >= 300) {
    const detail = response.body.replace(/\s+/g, ' ').trim().slice(0, 500);
    throw new Error(
      `${spec.instructionId} submission failed with HTTP ${response.status}; outcome is UNKNOWN and requires bank inquiry`
      + (detail ? `: ${detail}` : ''),
    );
  }

  const result = parseResponse(response.body);
  // The international connector's synthetic path returns this flag on a
  // fabricated dispatch. A response carrying it is not bank evidence, ever.
  if (result['synthetic'] === true) {
    throw new Error('Response is marked synthetic; it is not bank-issued and cannot evidence submission');
  }
  if (result['success'] !== true) {
    const detail = typeof result['error'] === 'string' ? `: ${result['error']}` : '';
    throw new Error(`${spec.instructionId} submission was not accepted${detail}`);
  }

  const paymentId = bankIssued(result['paymentId'], 'paymentId');
  const bankReference = bankIssued(
    result['bankReference'] ?? result['traceNumber'] ?? result['instructionRef'],
    'bankReference',
  );
  const bankStatus = requiredString(result['status'], 'status');
  if (PLACEHOLDER_VALUES.has(bankStatus.toLowerCase()) || bankStatus.toUpperCase() === 'SETTLED') {
    // A submission endpoint claiming SETTLED is fabricating finality; real
    // settlement is only ever evidenced by the reconciler.
    throw new Error(`bank status '${bankStatus}' is not a valid submission status`);
  }

  if (result['amount'] !== undefined && Number(result['amount']).toFixed(2) !== spec.amount) {
    throw new Error('Bank echoed a different amount');
  }
  if (
    typeof result['beneficiaryAccount'] === 'string'
    && !result['beneficiaryAccount'].toUpperCase().endsWith(spec.beneficiaryAccountSuffix)
  ) {
    throw new Error('Bank echoed a different beneficiary account');
  }
  if (result['uetr'] !== undefined && String(result['uetr']).toLowerCase() !== spec.uetr) {
    throw new Error('Bank echoed a different UETR than the registered instruction');
  }

  // Ack stage is read from the bank's response only — a missing or non-ack
  // status leaves the instruction at PRE_ACK for the reconciler to close.
  const acknowledged = BANK_ACK_STATUSES.has(bankStatus.toUpperCase());
  const bankAcknowledgedAt =
    typeof result['acknowledgedAt'] === 'string' && result['acknowledgedAt'].trim()
      ? result['acknowledgedAt'].trim()
      : null;

  if (spec.reserveBeforeInstruction === true && treasuryReservationId && sourceVaultId) {
    const reservationBasePath = config.reservationPath.replace(/^\/+|\/+$/g, '');
    const commitResponse = await request(
      new URL(`${reservationBasePath}/${encodeURIComponent(treasuryReservationId)}/commit`, baseUrl),
      {
        method: 'POST',
        headers: authHeaders,
        body: JSON.stringify({ correlationId }),
        signal: AbortSignal.timeout(config.timeoutMs),
      },
    );
    if (commitResponse.status < 200 || commitResponse.status >= 300) {
      const detail = commitResponse.body.replace(/\s+/g, ' ').trim().slice(0, 500);
      throw new Error(
        `${spec.instructionId} bank instruction was accepted (paymentId ${paymentId}, bankReference ${bankReference}) `
        + `but treasury reservation ${treasuryReservationId} could not be committed; treasury reconciliation required`
        + (detail ? `: HTTP ${commitResponse.status} ${detail}` : `: HTTP ${commitResponse.status}`),
      );
    }
    let committed: Record<string, unknown>;
    try {
      committed = parseResponse(commitResponse.body);
    } catch {
      throw new Error(
        `${spec.instructionId} bank instruction was accepted (paymentId ${paymentId}, bankReference ${bankReference}) `
        + `but treasury reservation ${treasuryReservationId} returned a malformed commit response; treasury reconciliation required`,
      );
    }
    if (requiredString(readApiField(committed, 'reservationId'), 'committed reservationId') !== treasuryReservationId) {
      throw new Error('Committed treasury reservation echoed a different reservationId; treasury reconciliation required');
    }
    if (requiredString(readApiField(committed, 'currency'), 'committed reservation currency') !== spec.currency) {
      throw new Error('Committed treasury reservation echoed a different currency; treasury reconciliation required');
    }
    if (requiredString(readApiField(committed, 'status'), 'committed reservation status').toUpperCase() !== 'COMMITTED') {
      throw new Error(
        `${spec.instructionId} bank instruction was accepted (paymentId ${paymentId}, bankReference ${bankReference}) `
        + `but treasury reservation ${treasuryReservationId} did not reach COMMITTED; treasury reconciliation required`,
      );
    }
    if (requiredString(readApiField(committed, 'vaultId'), 'committed reservation vaultId') !== sourceVaultId) {
      throw new Error('Committed treasury reservation echoed a different source vault; treasury reconciliation required');
    }
    const committedAmount = Number(readApiField(committed, 'amount'));
    if (!Number.isFinite(committedAmount) || committedAmount.toFixed(2) !== spec.amount) {
      throw new Error('Committed treasury reservation echoed a different amount; treasury reconciliation required');
    }
  }

  return {
    status: 'SUBMITTED',
    runbookId: spec.runbookId,
    instructionId: spec.instructionId,
    uetr: spec.uetr,
    correlationId,
    executedAt: new Date().toISOString(),
    verificationOnly: false,
    movementExecuted: true,
    bankInstructionSent: true,
    executionStatus: 'SUBMITTED',
    rail: spec.rail,
    corridor: spec.corridor,
    senderTreasuryId: SHARED.senderTreasuryId,
    beneficiaryName: spec.beneficiaryName,
    beneficiaryBic: spec.beneficiaryBic,
    amount: spec.amount,
    currency: spec.currency,
    paymentId,
    bankReference,
    bankStatus,
    ackStage: acknowledged ? 'ACKNOWLEDGED' : 'PRE_ACK',
    bankAcknowledgedAt: acknowledged ? bankAcknowledgedAt : null,
    creditFinal: false,
    settlementEvidence: 'PENDING_BANK_CONFIRMATION',
    ...(treasuryReservationId && sourceVaultId
      ? {
        sourceVaultId,
        treasuryReservationId,
        treasuryReservationStatus: 'COMMITTED' as const,
      }
      : {}),
  };
}
