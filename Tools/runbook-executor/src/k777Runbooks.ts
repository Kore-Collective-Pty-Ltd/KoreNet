// Handlers for the RB-K777-* runbooks proposed by korenet_infrastructure.release777.
//
// Every handler runs only after the executor's full gate stack (approval envelope
// plus the K777 amount band, change freeze, PNR preflight, exact confirmation
// phrase, execution intent). Each one re-validates its own preconditions and fails
// closed; an outcome that cannot be determined is reported UNKNOWN / RECONCILING and
// is never retried automatically.
//
// Deploy strategy (release/korenet-777/deploy-targets.json): blue/green on the
// site's Service selector. A deploy writes the slot the Service does NOT select, so
// the new version receives no traffic until RB-K777-ENABLE-ONLY-VERIFIED-TRAFFIC
// switches the selector; RB-K777-ROLLBACK switches it back.
//
// Money: RESERVE prepares a two-phase reservation on /api/v1/treasury/reservations.
// INSTRUCT / RELEASE never send funds themselves - the bank instruction is sent by
// the operator-selected, already-registered rail runbook. These handlers verify the
// booked reservation and that rail run's completed execution record, then commit the
// reservation and register the dispatched instruction. Settlement stays PENDING for
// the reconciler; FINAL requires external finality, ledger posting and zero variance.

import { createHash } from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { type AsyncProcessResult, runAsyncProcess } from './asyncProcess';
import { DEFAULT_API_JWT_SIGNING_KEY_FILE, resolveApiServiceToken } from './apiServiceAuth';

export const K777_RUNBOOK_IDS = {
  mapping: 'RB-K777-LIVE-AZURE-MAPPING-VALIDATION-AFTER-APPROVAL',
  deployShared: 'RB-K777-DEPLOY-FOUNDATION-SHARED-CONTRACTS',
  deployTreasury: 'RB-K777-DEPLOY-TREASURY-WORKFLOW',
  deployNcd: 'RB-K777-DEPLOY-NCD',
  deployCard: 'RB-K777-DEPLOY-CARD-CONTROL',
  deployPayroll: 'RB-K777-DEPLOY-PAYROLL-WORKFLOW',
  deployKcm1: 'RB-K777-DEPLOY-KCM1',
  deployKcm2: 'RB-K777-DEPLOY-KCM2',
  deployCrm: 'RB-K777-DEPLOY-CRM-CONTROL-CENTRE',
  traffic: 'RB-K777-ENABLE-ONLY-VERIFIED-TRAFFIC',
  publish: 'RB-K777-PUBLISH-MULTI-SITE-GO-LIVE-RECEIPT',
  rollback: 'RB-K777-ROLLBACK',
  treasuryReserve: 'RB-K777-TREASURY-RESERVE',
  treasuryInstruct: 'RB-K777-TREASURY-INSTRUCT',
  payrollReserve: 'RB-K777-PAYROLL-RESERVE',
  payrollRelease: 'RB-K777-PAYROLL-RELEASE',
} as const;

export const K777_DEPLOY_UNITS: Readonly<Record<string, string>> = {
  [K777_RUNBOOK_IDS.deployShared]: 'SHARED',
  [K777_RUNBOOK_IDS.deployTreasury]: 'TREASURY',
  [K777_RUNBOOK_IDS.deployNcd]: 'NCD',
  [K777_RUNBOOK_IDS.deployCard]: 'CARD',
  [K777_RUNBOOK_IDS.deployPayroll]: 'PAYROLL',
  [K777_RUNBOOK_IDS.deployKcm1]: 'KCM1',
  [K777_RUNBOOK_IDS.deployKcm2]: 'KCM2',
  [K777_RUNBOOK_IDS.deployCrm]: 'CRM',
};

type MoneyStep = {
  artifactId: 'KORENET-TREASURY-777-WORKFLOW' | 'KORENET-PAYROLL-777-WORKFLOW';
  action: 'RESERVE' | 'INSTRUCT';
  from: string;
  to: string;
  errorTopic: 'korenet-settlement-errors' | 'korenet-payment-errors';
};

export const K777_MONEY_STEPS: Readonly<Record<string, MoneyStep>> = {
  [K777_RUNBOOK_IDS.treasuryReserve]: {
    artifactId: 'KORENET-TREASURY-777-WORKFLOW', action: 'RESERVE', from: 'MAPPED', to: 'RESERVED',
    errorTopic: 'korenet-settlement-errors',
  },
  [K777_RUNBOOK_IDS.treasuryInstruct]: {
    artifactId: 'KORENET-TREASURY-777-WORKFLOW', action: 'INSTRUCT', from: 'RESERVED', to: 'INSTRUCTED',
    errorTopic: 'korenet-settlement-errors',
  },
  [K777_RUNBOOK_IDS.payrollReserve]: {
    artifactId: 'KORENET-PAYROLL-777-WORKFLOW', action: 'RESERVE', from: 'INSTRUMENT_VERIFIED', to: 'FUNDING_RESERVED',
    errorTopic: 'korenet-payment-errors',
  },
  [K777_RUNBOOK_IDS.payrollRelease]: {
    artifactId: 'KORENET-PAYROLL-777-WORKFLOW', action: 'INSTRUCT', from: 'FUNDING_RESERVED', to: 'RELEASED',
    errorTopic: 'korenet-payment-errors',
  },
};

export const ALL_K777_RUNBOOK_IDS: ReadonlySet<string> = new Set(Object.values(K777_RUNBOOK_IDS));

export function isK777RunbookId(runbookId: string): boolean {
  return ALL_K777_RUNBOOK_IDS.has(runbookId);
}

export type K777Registration = {
  runbookId: string;
  title: string;
  registered: true;
  disabledForExecution: boolean;
  eligibleOnlyAfterArming: boolean;
  executionIntentRequired: true;
  executable: boolean;
  verificationOnly: boolean;
  executionPath: string;
  requiredParams: string[];
  optionalParams: string[];
  movesMoney: boolean;
  setsCustomerVisible: boolean;
  idempotent: boolean;
  pnrPreflightRequired: boolean;
  approvalEnvelopeRequired: boolean;
  confirmationPhrase: string;
  autoRollbackOnFailure: boolean;
  directExecutionSupported: boolean;
  risk: 'MEDIUM' | 'HIGH' | 'CRITICAL';
  specPath: string;
  registrationStatus: 'ACTIVE';
  implementationStatus: 'READY';
  note: string;
};

const RESERVE_PARAMS = ['sourceVaultId', 'amount', 'currency', 'idempotencyKey', 'reservationAmountApproved', 'executionIntentObject'];
const INSTRUCT_PARAMS = [
  'tenantId', 'reservationId', 'sourceVaultId', 'amount', 'currency', 'railRunbookId', 'railCorrelationId',
  'instructionId', 'debtorAccount', 'creditorAccount', 'creditorName', 'clearingRail', 'executionIntentObject',
];
const WORKFLOW_FLAGS: Record<MoneyStep['artifactId'], Record<MoneyStep['action'], string[]>> = {
  'KORENET-TREASURY-777-WORKFLOW': {
    RESERVE: ['mirrorZeroDoubleCount'],
    INSTRUCT: ['approvedRail', 'beneficiaryVerified', 'complianceCleared'],
  },
  'KORENET-PAYROLL-777-WORKFLOW': {
    RESERVE: ['authoritativePayrollFunding'],
    INSTRUCT: ['beneficiaryEvidenceVerified', 'releaseApproved'],
  },
};

function registrationSpec(runbookId: string): Omit<K777Registration,
  'runbookId' | 'registered' | 'disabledForExecution' | 'eligibleOnlyAfterArming' | 'executionIntentRequired'
  | 'executable' | 'verificationOnly' | 'idempotent' | 'pnrPreflightRequired' | 'approvalEnvelopeRequired'
  | 'confirmationPhrase' | 'directExecutionSupported' | 'specPath' | 'registrationStatus' | 'implementationStatus'> {
  const money = K777_MONEY_STEPS[runbookId];
  if (money) {
    return {
      title: `7.7.7 ${money.artifactId} ${money.from} -> ${money.to}`,
      executionPath: money.action === 'RESERVE' ? 'k777-treasury-reservation-prepare' : 'k777-reservation-commit-and-register',
      requiredParams: [...(money.action === 'RESERVE' ? RESERVE_PARAMS : INSTRUCT_PARAMS), ...WORKFLOW_FLAGS[money.artifactId][money.action]],
      optionalParams: money.action === 'RESERVE' ? ['ttlSeconds'] : ['uetr', 'koreId'],
      movesMoney: true,
      setsCustomerVisible: false,
      autoRollbackOnFailure: false,
      risk: 'CRITICAL',
      note: money.action === 'RESERVE'
        ? 'Prepares a two-phase reservation on /api/v1/treasury/reservations. Approval scales with amount (approval-policy.json). Sends nothing.'
        : 'Verifies the RESERVED hold and the selected rail runbook\'s COMPLETED execution record, then commits and registers the instruction. Never dispatches funds itself; settlement stays PENDING.',
    };
  }
  const unit = K777_DEPLOY_UNITS[runbookId];
  if (unit && K777_ADOPTION_UNITS.has(unit)) {
    return {
      title: `7.7.7 stateful release adoption - ${unit}`,
      executionPath: 'k777-stateful-rollout-adoption',
      requiredParams: ['tenantId', 'image', 'rolloutCorrelationId', 'executionIntentObject'],
      optionalParams: [],
      movesMoney: false,
      setsCustomerVisible: false,
      autoRollbackOnFailure: false,
      risk: 'MEDIUM',
      note: 'Adopts a COMPLETED, non-dry-run run of the StatefulSet\'s own governed rollout runbook (in-place, volumes stay attached, automatic rollback) and re-verifies the live template, every owned pod and readiness. Read-only; never mutates the StatefulSet.',
    };
  }
  if (unit && K777_BINDING_UNITS.has(unit)) {
    return {
      title: `7.7.7 workflow binding - ${unit}`,
      executionPath: 'k777-workflow-binding',
      requiredParams: ['tenantId', 'executionIntentObject'],
      optionalParams: [],
      movesMoney: false,
      setsCustomerVisible: false,
      autoRollbackOnFailure: false,
      risk: 'MEDIUM',
      note: 'Binds the shipped contract to its owner sites: verifies the manifest and artifact digests, owner site health and the governed reservation API, then records the activation. Creates no workload and moves no money.',
    };
  }
  if (unit) {
    return {
      title: `7.7.7 blue/green deploy - ${unit}`,
      executionPath: 'k777-blue-green-candidate',
      requiredParams: ['image', 'executionIntentObject'],
      optionalParams: ['replaceSharedCandidate'],
      movesMoney: false,
      setsCustomerVisible: false,
      autoRollbackOnFailure: true,
      risk: 'HIGH',
      note: 'Deploys the digest-pinned image to the slot the Service does not select; health-gated with automatic rollback. Receives no traffic.',
    };
  }
  switch (runbookId) {
    case K777_RUNBOOK_IDS.mapping:
      return {
        title: '7.7.7 live mapping validation (read-only)', executionPath: 'k777-mapping-readback',
        requiredParams: ['executionIntentObject'], optionalParams: [], movesMoney: false, setsCustomerVisible: false,
        autoRollbackOnFailure: false, risk: 'MEDIUM',
        note: 'Reads deploy-target workloads, services and executor RBAC; mutates nothing.',
      };
    case K777_RUNBOOK_IDS.traffic:
      return {
        title: '7.7.7 enable traffic for verified sites', executionPath: 'k777-service-selector-switch',
        requiredParams: ['sites', 'siteDecisions', 'executionIntentObject'], optionalParams: [], movesMoney: false,
        setsCustomerVisible: true, autoRollbackOnFailure: true, risk: 'HIGH',
        note: 'Switches each site Service to its verified candidate slot; restores the previous selector if the live probe fails.',
      };
    case K777_RUNBOOK_IDS.rollback:
      return {
        title: '7.7.7 rollback', executionPath: 'k777-service-selector-restore',
        requiredParams: ['units', 'executionIntentObject'], optionalParams: [], movesMoney: false,
        setsCustomerVisible: true, autoRollbackOnFailure: false, risk: 'HIGH',
        note: 'Restores the previous Service selector and removes non-serving candidates. Moves no money.',
      };
    default:
      return {
        title: '7.7.7 publish signed multi-site GO LIVE receipt', executionPath: 'k777-go-live-receipt',
        requiredParams: ['tenantId', 'manifestDigest', 'bundleDecision', 'siteDecisions', 'receiptHeads', 'executionIntentObject'],
        optionalParams: [], movesMoney: false, setsCustomerVisible: false, autoRollbackOnFailure: false, risk: 'HIGH',
        note: 'Requires bundleDecision GO and an approval envelope signed by the owner; persists the receipt as an executor artifact.',
      };
  }
}

export function k777RunbookRegistrations(isDisabled: (envName: string) => boolean): K777Registration[] {
  return [...ALL_K777_RUNBOOK_IDS].map((runbookId) => {
    const envName = `RUNBOOK_DISABLE_${runbookId.replace(/^RB-/, '').replace(/-/g, '_')}`;
    return {
      runbookId,
      registered: true as const,
      disabledForExecution: isDisabled('RUNBOOK_DISABLE_K777') || isDisabled(envName),
      eligibleOnlyAfterArming: true,
      executionIntentRequired: true as const,
      executable: true,
      verificationOnly: false,
      idempotent: true,
      pnrPreflightRequired: true,
      approvalEnvelopeRequired: true,
      confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${runbookId}`,
      directExecutionSupported: true,
      specPath: `config/runbooks/${runbookId}.yaml`,
      registrationStatus: 'ACTIVE' as const,
      implementationStatus: 'READY' as const,
      ...registrationSpec(runbookId),
    };
  });
}

// ---------------------------------------------------------------------------
// Results
// ---------------------------------------------------------------------------

export type K777Status = 'COMPLETED' | 'FAILED' | 'RECONCILING' | 'UNKNOWN';

export type K777ReceiptRequest = {
  kind: string;
  scope: string;
  stage: string;
  status: 'PASS' | 'FAIL';
  evidence: Record<string, unknown>;
  reason?: string;
};

export type K777Step = { name: string; status: 'OK' | 'FAILED' | 'SKIPPED'; detail: string };

export type K777RunbookResult = {
  runbookId: string;
  correlationId: string;
  status: K777Status;
  message: string;
  executedAt: string;
  movesMoney: boolean;
  steps: K777Step[];
  receipts: K777ReceiptRequest[];
  errorTopic: string;
  retryAllowed: boolean;
  outputs: Record<string, unknown>;
};

class K777Failure extends Error {
  constructor(readonly code: string, message: string, readonly status: K777Status = 'FAILED') {
    super(`${code}: ${message}`);
  }
}

// ---------------------------------------------------------------------------
// Dependencies
// ---------------------------------------------------------------------------

export type KubeRunner = (args: string[], timeoutMs?: number) => Promise<AsyncProcessResult>;
export type HttpResponse = { status: number; body: string };
export type HttpClient = (url: string, init: { method: string; headers: Record<string, string>; body?: string }) => Promise<HttpResponse>;
export type RunRecordReader = (tenantId: string, correlationId: string) => Promise<Record<string, unknown> | null>;
export type ArtifactWriter = (tenantId: string, correlationId: string, name: string, content: Buffer) => Promise<string>;

export type K777Deps = {
  repoRoot: string;
  kube: KubeRunner;
  http: HttpClient;
  apiBaseUrl: string;
  apiAllowedHosts: string[];
  apiToken: () => string;
  getRun?: RunRecordReader;
  putArtifact?: ArtifactWriter;
  sleep?: (ms: number) => Promise<void>;
  now?: () => Date;
};

export function defaultK777Deps(repoRoot: string, store?: { getRun: RunRecordReader; putArtifact: ArtifactWriter }): K777Deps {
  const env = process.env;
  return {
    repoRoot,
    kube: (args, timeoutMs = 120_000) => runAsyncProcess('kubectl', args, {
      cwd: repoRoot, env, timeoutMs, stdoutMaximumLength: 4_000_000,
    }),
    http: async (url, init) => {
      const response = await fetch(url, { ...init, signal: AbortSignal.timeout(60_000) });
      return { status: response.status, body: await response.text() };
    },
    apiBaseUrl: env['K777_API_BASE_URL']?.trim() || 'http://korenet-korenet-api.default.svc.cluster.local:8080',
    apiAllowedHosts: (env['K777_API_ALLOWED_HOSTS'] || 'korenet-korenet-api.default.svc.cluster.local')
      .split(',').map((h) => h.trim().toLowerCase()).filter(Boolean),
    apiToken: () => resolveApiServiceToken(
      env['K777_API_TOKEN'], env['K777_API_JWT_SIGNING_KEY_FILE']?.trim() || DEFAULT_API_JWT_SIGNING_KEY_FILE,
      'K777 KoreNet API signing key',
    ),
    getRun: store ? (t, c) => store.getRun(t, c) : undefined,
    putArtifact: store ? (t, c, n, b) => store.putArtifact(t, c, n, b) : undefined,
  };
}

// ---------------------------------------------------------------------------
// Parameter helpers
// ---------------------------------------------------------------------------

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const AMOUNT = /^(0|[1-9]\d{0,17})\.\d{2}$/;
const CURRENCY = /^[A-Z]{3}$/;
const SAFE_ID = /^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$/;

function str(parameters: Record<string, unknown>, name: string, pattern?: RegExp): string {
  const value = parameters[name];
  if (typeof value !== 'string' || !value.trim()) throw new K777Failure('INVALID_PARAMETER', `${name} is required`);
  if (pattern && !pattern.test(value)) throw new K777Failure('INVALID_PARAMETER', `${name} has an invalid format`);
  return value;
}

function flag(parameters: Record<string, unknown>, name: string): void {
  if (parameters[name] !== true) throw new K777Failure('PRECONDITION_NOT_MET', `${name} must be true`);
}

function list(parameters: Record<string, unknown>, name: string): string[] {
  const value = parameters[name];
  if (!Array.isArray(value) || value.length === 0 || !value.every((v) => typeof v === 'string' && v)) {
    throw new K777Failure('INVALID_PARAMETER', `${name} must be a non-empty list of strings`);
  }
  return [...new Set(value as string[])];
}

function sha256(value: string): string {
  return createHash('sha256').update(value, 'utf8').digest('hex');
}

// Byte-identical to Python json.dumps(sort_keys=True, separators=(",", ":")),
// which escapes every non-ASCII code unit as a lowercase \uXXXX sequence.
function pyJsonString(value: string): string {
  return JSON.stringify(value).replace(/[\u0080-\uffff]/g, (c) => `\\u${c.charCodeAt(0).toString(16).padStart(4, '0')}`);
}

function canonical(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(canonical).join(',')}]`;
  if (value && typeof value === 'object') {
    return `{${Object.keys(value as object).sort().map((k) => `${pyJsonString(k)}:${canonical((value as Record<string, unknown>)[k])}`).join(',')}}`;
  }
  if (typeof value === 'string') return pyJsonString(value);
  if (typeof value === 'number' && !Number.isInteger(value)) {
    throw new K777Failure('MANIFEST_NOT_CANONICAL', 'manifest contains a non-integer number');
  }
  return JSON.stringify(value);
}

function toMinor(amount: string): bigint {
  const [whole, frac = ''] = amount.split('.');
  return BigInt(whole) * 100n + BigInt((frac + '00').slice(0, 2));
}

function rawJsonNumber(body: string, field: string): string | null {
  const match = new RegExp(`"${field}"\\s*:\\s*"?(-?\\d+(?:\\.\\d+)?)"?`, 'i').exec(body);
  return match ? match[1] : null;
}

function jsonField(document: Record<string, unknown>, field: string): unknown {
  const key = Object.keys(document).find((k) => k.toLowerCase() === field.toLowerCase());
  return key === undefined ? undefined : document[key];
}

// ---------------------------------------------------------------------------
// Deploy targets
// ---------------------------------------------------------------------------

export type K777Target = {
  host: string;
  namespace: string;
  kind: 'Deployment' | 'StatefulSet';
  workload: string;
  container: string;
  service: string;
  servicePort: number;
  readinessPath: string | null;
  imageRepository: string;
  sharedWith?: string[];
  /** StatefulSets are released only by adopting their own governed rollout runbook. */
  strategy?: 'ADOPT_GOVERNED_ROLLOUT';
  rolloutRunbookId?: string;
};

export const K777_ADOPTION_UNITS: ReadonlySet<string> = new Set(['NCD']);

/**
 * SHARED, TREASURY and PAYROLL are not standalone services: the manifest's architecture
 * principle forbids duplicate sources of truth, and the workflow artifacts name the
 * sites that own them. A binding activates the shipped contract against those owners.
 */
export type K777Binding = {
  kind: 'WorkflowBinding';
  contract: 'SHARED_CONTRACTS' | 'WORKFLOW';
  artifact?: { file: string; artifactId: string };
  owners: string[];
};

export type K777Entry = K777Target | K777Binding | null;

export const K777_BINDING_UNITS: ReadonlySet<string> = new Set(['SHARED', 'TREASURY', 'PAYROLL']);
const BINDING_DATA_PATH = 'api/v1/treasury/reservations';

export const K777_DEPLOY_TARGETS_PATH = path.join('release', 'korenet-777', 'deploy-targets.json');
export const SLOT_SUFFIX = '-k777';
export const CANDIDATE_SERVICE_SUFFIX = '-k777-candidate';
export const PREVIOUS_SELECTOR_ANNOTATION = 'korenet.cloud/k777-previous-selector';
const K8S_NAME = /^[a-z0-9]([-a-z0-9]*[a-z0-9])?$/;

export function loadK777Targets(repoRoot: string): Record<string, K777Entry> {
  const document = JSON.parse(fs.readFileSync(path.join(repoRoot, K777_DEPLOY_TARGETS_PATH), 'utf8')) as {
    targets?: Record<string, K777Entry>;
  };
  if (!document.targets || typeof document.targets !== 'object') throw new Error('deploy-targets.json has no targets');
  return document.targets;
}

function siteTarget(unit: string, targets: Record<string, K777Entry>): K777Target | null {
  const target = targets[unit];
  return target && target.kind !== 'WorkflowBinding' ? target : null;
}

function deployableTarget(unit: string, targets: Record<string, K777Entry>): K777Target {
  const entry = targets[unit];
  if (entry?.kind === 'WorkflowBinding') {
    throw new K777Failure('NOT_A_SITE', `${unit} is a workflow binding, not a site workload`);
  }
  const target = siteTarget(unit, targets);
  if (!target) throw new K777Failure('TARGET_NOT_MAPPED', `${unit} has no deploy target in ${K777_DEPLOY_TARGETS_PATH}`);
  if (target.kind !== 'Deployment') {
    throw new K777Failure('STRATEGY_UNSUPPORTED', `${unit} is a ${target.kind}; blue/green supports Deployments only`);
  }
  if (!target.readinessPath || !target.readinessPath.startsWith('/')) {
    throw new K777Failure('READINESS_PATH_NOT_MAPPED', `${unit} has no confirmed readiness path`);
  }
  for (const name of [target.namespace, target.workload, target.service, target.container]) {
    if (!K8S_NAME.test(name)) throw new K777Failure('TARGET_INVALID', `${unit} mapping has an invalid name ${name}`);
  }
  return target;
}

type Slot = { live: 'blue' | 'green'; target: 'blue' | 'green' };

function slotName(base: string, slot: 'blue' | 'green'): string {
  return slot === 'green' ? `${base}${SLOT_SUFFIX}` : base;
}

function selectorFor(base: Record<string, string>, slot: 'blue' | 'green'): Record<string, string> {
  return Object.fromEntries(Object.entries(base).map(([k, v]) => [k, slot === 'green' ? `${v}${SLOT_SUFFIX}` : v]));
}

function resolveSlots(selector: Record<string, string>): { base: Record<string, string>; slot: Slot } {
  const values = Object.values(selector);
  if (values.length === 0) throw new K777Failure('STRATEGY_UNSUPPORTED', 'service has no selector');
  const green = values.every((v) => v.endsWith(SLOT_SUFFIX));
  if (!green && values.some((v) => v.endsWith(SLOT_SUFFIX))) {
    throw new K777Failure('SELECTOR_INCONSISTENT', 'service selector mixes blue and green values');
  }
  const base = green
    ? Object.fromEntries(Object.entries(selector).map(([k, v]) => [k, v.slice(0, -SLOT_SUFFIX.length)]))
    : { ...selector };
  return { base, slot: green ? { live: 'green', target: 'blue' } : { live: 'blue', target: 'green' } };
}

// ---------------------------------------------------------------------------
// Kubernetes helpers
// ---------------------------------------------------------------------------

async function kubeJson(deps: K777Deps, args: string[]): Promise<Record<string, unknown> | null> {
  const result = await deps.kube([...args, '-o', 'json']);
  if (result.status !== 'COMPLETED') {
    if (/NotFound/i.test(result.stderrTail)) return null;
    throw new K777Failure('KUBE_READ_FAILED', `kubectl ${args.join(' ')}: ${result.stderrTail.trim()}`);
  }
  try {
    return JSON.parse(result.stdoutTail) as Record<string, unknown>;
  } catch {
    throw new K777Failure('KUBE_READ_FAILED', `kubectl ${args.join(' ')} returned malformed JSON`);
  }
}

async function kubeRun(deps: K777Deps, args: string[], code: string, timeoutMs?: number): Promise<string> {
  const result = await deps.kube(args, timeoutMs);
  if (result.status !== 'COMPLETED') throw new K777Failure(code, `kubectl ${args[0]}: ${result.stderrTail.trim()}`);
  return result.stdoutTail;
}

async function kubeApply(deps: K777Deps, manifest: Record<string, unknown>): Promise<void> {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'k777-'));
  const file = path.join(dir, 'manifest.json');
  try {
    fs.writeFileSync(file, JSON.stringify(manifest), { mode: 0o600 });
    await kubeRun(deps, ['apply', '-f', file], 'KUBE_APPLY_FAILED');
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
}

function obj(value: unknown): Record<string, unknown> {
  return value && typeof value === 'object' ? (value as Record<string, unknown>) : {};
}

function serviceSelector(service: Record<string, unknown>): Record<string, string> {
  return obj(obj(service['spec'])['selector']) as Record<string, string>;
}

async function probe(deps: K777Deps, url: string, attempts = 3): Promise<{ ok: boolean; status: number | null; detail: string }> {
  let last = { ok: false, status: null as number | null, detail: 'not attempted' };
  for (let attempt = 1; attempt <= attempts; attempt++) {
    try {
      const response = await deps.http(url, { method: 'GET', headers: {} });
      last = { ok: response.status >= 200 && response.status < 300, status: response.status, detail: `HTTP ${response.status}` };
      if (last.ok) return last;
    } catch (error) {
      last = { ok: false, status: null, detail: `probe failed: ${error instanceof Error ? error.name : 'error'}` };
    }
    if (attempt < attempts) await (deps.sleep ?? ((ms) => new Promise((r) => setTimeout(r, ms))))(5_000);
  }
  return last;
}

function serviceUrl(name: string, target: K777Target): string {
  return `http://${name}.${target.namespace}.svc.cluster.local:${target.servicePort}${target.readinessPath}`;
}

function buildTargetDeployment(
  live: Record<string, unknown>,
  target: K777Target,
  base: Record<string, string>,
  slot: 'blue' | 'green',
  image: string,
  correlationId: string,
): Record<string, unknown> {
  const spec = JSON.parse(JSON.stringify(obj(live['spec']))) as Record<string, unknown>;
  const matchLabels = obj(obj(spec['selector'])['matchLabels']) as Record<string, string>;
  const template = obj(spec['template']);
  const templateMeta = obj(template['metadata']);
  const labels = obj(templateMeta['labels']) as Record<string, string>;
  for (const key of Object.keys(base)) {
    if (!(key in matchLabels)) {
      throw new K777Failure('STRATEGY_UNSUPPORTED', `deployment selector lacks service selector key ${key}`);
    }
  }
  const slotSelector = selectorFor(base, slot);
  Object.assign(matchLabels, slotSelector);
  Object.assign(labels, slotSelector);
  const podSpec = obj(template['spec']);
  const containers = (podSpec['containers'] as Record<string, unknown>[] | undefined) ?? [];
  const container = containers.find((c) => c['name'] === target.container);
  if (!container) throw new K777Failure('TARGET_INVALID', `container ${target.container} not found`);
  container['image'] = image;
  const liveMeta = obj(live['metadata']);
  return {
    apiVersion: 'apps/v1',
    kind: 'Deployment',
    metadata: {
      name: slotName(target.workload, slot),
      namespace: target.namespace,
      labels: { ...(obj(liveMeta['labels']) as Record<string, string>), 'korenet.cloud/k777-slot': slot },
      annotations: { 'korenet.cloud/k777-image': image, 'korenet.cloud/k777-correlation-id': correlationId },
    },
    spec,
  };
}

// ---------------------------------------------------------------------------
// Handlers
// ---------------------------------------------------------------------------

type Ctx = { runbookId: string; parameters: Record<string, unknown>; correlationId: string; deps: K777Deps; steps: K777Step[] };

function ok(ctx: Ctx, name: string, detail: string): void {
  ctx.steps.push({ name, status: 'OK', detail });
}

async function runMapping(ctx: Ctx): Promise<Partial<K777RunbookResult>> {
  const targets = loadK777Targets(ctx.deps.repoRoot);
  const resolved: Record<string, unknown> = {};
  const problems: string[] = [];
  for (const [unit, target] of Object.entries(targets)) {
    if (!target) {
      resolved[unit] = { mapped: false };
      continue;
    }
    if (target.kind === 'WorkflowBinding') {
      const unmappedOwners = target.owners.filter((owner) => !siteTarget(owner, targets));
      resolved[unit] = { mapped: true, binding: target.contract, owners: target.owners, unmappedOwners };
      if (target.owners.length === 0 || unmappedOwners.length) problems.push(`${unit}: binding owners are not mapped sites`);
      continue;
    }
    const kind = target.kind === 'StatefulSet' ? 'statefulset' : 'deployment';
    const workload = await kubeJson(ctx.deps, ['get', kind, target.workload, '-n', target.namespace]);
    const service = await kubeJson(ctx.deps, ['get', 'service', target.service, '-n', target.namespace]);
    const containerNames = ((obj(obj(obj(workload?.['spec'])['template'])['spec'])['containers'] as Record<string, unknown>[] | undefined) ?? [])
      .map((c) => c['name']);
    const ports = ((obj(service?.['spec'])['ports'] as Record<string, unknown>[] | undefined) ?? []).map((p) => p['port']);
    const entry = {
      mapped: true,
      workloadFound: workload !== null,
      serviceFound: service !== null,
      containerFound: containerNames.includes(target.container),
      servicePortFound: ports.includes(target.servicePort),
      serviceSelector: service ? serviceSelector(service) : null,
    };
    resolved[unit] = entry;
    if (!entry.workloadFound || !entry.serviceFound || !entry.containerFound || !entry.servicePortFound) {
      problems.push(`${unit}: mapping does not match the cluster`);
    }
  }
  ok(ctx, 'resolve_targets', `${Object.keys(resolved).length} units checked`);
  const verbs: Record<string, boolean> = {};
  const checks: string[][] = [];
  for (const target of Object.values(targets)) {
    if (!target || target.kind !== 'Deployment') continue;
    checks.push(
      ['patch', `services/${target.service}`, target.namespace],
      ['create', 'services', target.namespace],
      ['create', 'deployments', target.namespace],
      ['patch', `deployments/${target.workload}`, target.namespace],
      ['patch', `deployments/${target.workload}${SLOT_SUFFIX}`, target.namespace],
      ['delete', `deployments/${target.workload}${SLOT_SUFFIX}`, target.namespace],
    );
  }
  for (const [verb, resource, namespace] of checks) {
    const key = `${verb} ${resource} -n ${namespace}`;
    if (key in verbs) continue;
    const result = await ctx.deps.kube(['auth', 'can-i', verb, resource, '-n', namespace]);
    verbs[key] = result.status === 'COMPLETED' && result.stdoutTail.trim() === 'yes';
  }
  ok(ctx, 'check_executor_rbac', JSON.stringify(verbs));
  const rbacOk = Object.values(verbs).every(Boolean);
  const stage = 'LIVE_AZURE_MAPPING_VALIDATION_AFTER_APPROVAL';
  return {
    status: problems.length === 0 && rbacOk ? 'COMPLETED' : 'FAILED',
    message: problems.length || !rbacOk ? [...problems, ...(rbacOk ? [] : ['executor RBAC is incomplete'])].join('; ') : 'mappings resolved',
    receipts: [
      { kind: 'live-azure-mappings', scope: 'BUNDLE', stage, status: problems.length ? 'FAIL' : 'PASS', evidence: { units: resolved } },
      { kind: 'identity-authorization', scope: 'BUNDLE', stage, status: rbacOk ? 'PASS' : 'FAIL', evidence: { executorCanI: verbs } },
    ],
    outputs: { units: resolved, executorCanI: verbs },
  };
}

function resolveReleaseFile(repoRoot: string, file: string): string {
  const releaseDir = path.resolve(repoRoot, 'release', 'korenet-777');
  const resolved = path.resolve(releaseDir, file);
  if (!resolved.startsWith(releaseDir + path.sep)) throw new K777Failure('TARGET_INVALID', `artifact path ${file} escapes the release`);
  return resolved;
}

async function runBinding(ctx: Ctx, unit: string, targets: Record<string, K777Entry>): Promise<Partial<K777RunbookResult>> {
  const binding = targets[unit];
  if (!binding || binding.kind !== 'WorkflowBinding') {
    throw new K777Failure('TARGET_NOT_MAPPED', `${unit} has no workflow binding in ${K777_DEPLOY_TARGETS_PATH}`);
  }
  const tenantId = str(ctx.parameters, 'tenantId', UUID);
  const stage = stageFor(unit);
  const digest = manifestDigest(ctx.deps.repoRoot);
  ok(ctx, 'verify_shared_contract', digest);

  let artifact: { artifactId: string; artifactSha256: string } | null = null;
  if (binding.contract === 'WORKFLOW') {
    if (!binding.artifact) throw new K777Failure('TARGET_INVALID', `${unit} binding names no workflow artifact`);
    const manifest = JSON.parse(fs.readFileSync(path.join(ctx.deps.repoRoot, 'release', 'korenet-777', 'manifest.json'), 'utf8')) as Record<string, unknown>;
    const declared = Object.values(manifest).some((value) => obj(value)['artifactId'] === binding.artifact?.artifactId
      && obj(value)['file'] === binding.artifact?.file);
    if (!declared) throw new K777Failure('ARTIFACT_NOT_IN_MANIFEST', `${binding.artifact.artifactId} is not declared by the manifest`);
    const document = JSON.parse(fs.readFileSync(resolveReleaseFile(ctx.deps.repoRoot, binding.artifact.file), 'utf8')) as Record<string, unknown>;
    const declaredOwners = Array.isArray(document['owners']) ? [...(document['owners'] as string[])].sort() : [];
    if (document['artifactId'] !== binding.artifact.artifactId || document['deployUnit'] !== unit
      || canonical(declaredOwners) !== canonical([...binding.owners].sort())) {
      throw new K777Failure('ARTIFACT_MISMATCH', `${binding.artifact.file} does not match the ${unit} binding`);
    }
    artifact = { artifactId: binding.artifact.artifactId, artifactSha256: `sha256:${sha256(canonical(document))}` };
    ok(ctx, 'verify_workflow_artifact', `${artifact.artifactId} ${artifact.artifactSha256}`);
  }

  if (binding.owners.length === 0) throw new K777Failure('TARGET_INVALID', `${unit} binding has no owners`);
  const owners: Record<string, unknown> = {};
  const probed = new Map<string, Awaited<ReturnType<typeof probe>>>();
  for (const owner of binding.owners) {
    const site = siteTarget(owner, targets);
    if (!site || !site.readinessPath || !site.readinessPath.startsWith('/')) {
      throw new K777Failure('OWNER_NOT_MAPPED', `${unit} owner ${owner} has no mapped readiness path`);
    }
    const url = serviceUrl(site.service, site);
    const health = probed.get(url) ?? await probe(ctx.deps, url);
    probed.set(url, health);
    if (!health.ok) throw new K777Failure('OWNER_UNHEALTHY', `${unit} owner ${owner} ${site.service} ${health.detail}`);
    owners[owner] = { service: `${site.namespace}/${site.service}`, readinessPath: site.readinessPath, probe: health.detail };
  }
  ok(ctx, 'verify_owner_sites', Object.keys(owners).join(', '));

  // The workflows write only through the governed reservation API; an authenticated
  // read of an unknown id proves the path is live without creating anything.
  const probeId = `k777-binding-probe-${ctx.correlationId}`;
  let response: HttpResponse;
  try {
    response = await apiCall(ctx, 'GET', `${BINDING_DATA_PATH}/${encodeURIComponent(probeId)}`);
  } catch (error) {
    if (error instanceof K777Failure) throw new K777Failure('DATA_PATH_UNAVAILABLE', error.message);
    throw error;
  }
  if (response.status === 401 || response.status === 403) {
    throw new K777Failure('DATA_PATH_UNAUTHORIZED', `GET ${BINDING_DATA_PATH} HTTP ${response.status}`);
  }
  if (response.status !== 404 || !/RESERVATION_NOT_FOUND/.test(response.body)) {
    throw new K777Failure('DATA_PATH_UNAVAILABLE', `GET ${BINDING_DATA_PATH} HTTP ${response.status}`);
  }
  ok(ctx, 'verify_data_path', `${BINDING_DATA_PATH} reachable and authorized`);

  if (!ctx.deps.putArtifact) throw new K777Failure('STORE_UNAVAILABLE', 'executor artifact store is unavailable');
  const activation = {
    documentType: 'KORENET_777_WORKFLOW_BINDING',
    unit,
    contract: binding.contract,
    manifestDigest: digest,
    artifact,
    owners,
    dataPath: BINDING_DATA_PATH,
    correlationId: ctx.correlationId,
    boundAtUtc: (ctx.deps.now ?? (() => new Date()))().toISOString(),
  };
  const content = canonical(activation);
  const activationSha256 = `sha256:${sha256(content)}`;
  const artifactRef = await ctx.deps.putArtifact(tenantId, ctx.correlationId, `k777-binding-${unit.toLowerCase()}.json`,
    Buffer.from(content, 'utf8'));
  ok(ctx, 'record_binding', `${artifactRef} ${activationSha256}`);
  const evidence = { unit, contract: binding.contract, owners: binding.owners, artifact, activationSha256, artifactRef };
  return {
    status: 'COMPLETED',
    message: `${unit} bound to ${binding.owners.join(', ')}`,
    receipts: [
      { kind: 'deployment-receipts', scope: unit, stage, status: 'PASS', evidence },
      { kind: 'rollout-receipts', scope: unit, stage, status: 'PASS', evidence: { ...evidence, ownerHealth: owners } },
    ],
    outputs: { activation, activationSha256, artifactRef },
  };
}

function stageFor(unit: string): string {
  return Object.entries(K777_DEPLOY_UNITS).find(([, u]) => u === unit)?.[0]
    .replace('RB-K777-', '').replace(/-/g, '_') ?? '';
}

/**
 * The executor persists a completed dispatch as `{ result, approvalAcceptanceReceipt, ... }`
 * and a failed one as the bare outcome; return the dispatch outcome either way.
 */
function storedOutcome(run: Record<string, unknown>): Record<string, unknown> {
  const stored = obj(run['result']);
  const inner = stored['result'];
  return inner && typeof inner === 'object' && !Array.isArray(inner) ? obj(inner) : stored;
}

function adoptionTarget(unit: string, targets: Record<string, K777Entry>): K777Target | null {
  const site = siteTarget(unit, targets);
  return site && site.kind === 'StatefulSet' && site.strategy === 'ADOPT_GOVERNED_ROLLOUT' && site.rolloutRunbookId ? site : null;
}

type LiveStatefulSet = { revision: string; replicas: number; imageIds: string[] };

/** Every owned pod ready, not terminating, on the update revision and running ``image``. */
async function verifyLiveStatefulSet(ctx: Ctx, site: K777Target, image: string | null): Promise<LiveStatefulSet> {
  const sts = await kubeJson(ctx.deps, ['get', 'statefulset', site.workload, '-n', site.namespace]);
  if (!sts) throw new K777Failure('TARGET_INVALID', `statefulset ${site.workload} not found`);
  const spec = obj(sts['spec']);
  const status = obj(sts['status']);
  const container = ((obj(obj(spec['template'])['spec'])['containers'] as Record<string, unknown>[] | undefined) ?? [])
    .find((c) => c['name'] === site.container);
  const templateImage = String(container?.['image'] ?? '');
  const replicas = Number(spec['replicas'] ?? 0);
  const revision = String(status['updateRevision'] ?? '');
  if (image !== null && templateImage !== image) {
    throw new K777Failure('LIVE_IMAGE_MISMATCH', `${site.workload} template runs ${templateImage}, not ${image}`);
  }
  if (replicas < 1 || Number(obj(sts['metadata'])['generation']) !== Number(status['observedGeneration'])
    || Number(status['readyReplicas'] ?? 0) !== replicas || !revision || status['currentRevision'] !== revision) {
    throw new K777Failure('ROLLOUT_NOT_SETTLED', `${site.workload} has not settled on one ready revision`);
  }
  const matchLabels = obj(obj(spec['selector'])['matchLabels']) as Record<string, string>;
  const pods = await kubeJson(ctx.deps, ['get', 'pods', '-n', site.namespace, '-l',
    Object.entries(matchLabels).map(([k, v]) => `${k}=${v}`).join(',')]);
  const owned = ((pods?.['items'] as Record<string, unknown>[] | undefined) ?? []);
  const imageIds: string[] = [];
  for (const pod of owned) {
    const meta = obj(pod['metadata']);
    const podContainer = ((obj(pod['spec'])['containers'] as Record<string, unknown>[] | undefined) ?? [])
      .find((c) => c['name'] === site.container);
    const podStatus = ((obj(pod['status'])['containerStatuses'] as Record<string, unknown>[] | undefined) ?? [])
      .find((c) => c['name'] === site.container);
    const labels = obj(meta['labels']);
    if (meta['deletionTimestamp'] || labels['controller-revision-hash'] !== revision || podStatus?.['ready'] !== true
      || (image !== null && podContainer?.['image'] !== image)) {
      throw new K777Failure('ROLLOUT_NOT_SETTLED', `pod ${String(meta['name'])} is not a ready pod of revision ${revision}`);
    }
    imageIds.push(String(podStatus['imageID'] ?? ''));
  }
  if (owned.length !== replicas) throw new K777Failure('ROLLOUT_NOT_SETTLED', `${owned.length}/${replicas} pods observed`);
  return { revision, replicas, imageIds };
}

async function runStatefulAdoption(ctx: Ctx, unit: string, site: K777Target): Promise<Partial<K777RunbookResult>> {
  const tenantId = str(ctx.parameters, 'tenantId', UUID);
  const rolloutCorrelationId = str(ctx.parameters, 'rolloutCorrelationId', UUID);
  const repo = site.imageRepository.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const image = str(ctx.parameters, 'image', new RegExp(`^${repo}:[0-9a-f]{40}$`));
  const rolloutRunbookId = String(site.rolloutRunbookId);
  if (!ctx.deps.getRun) throw new K777Failure('STORE_UNAVAILABLE', 'executor run store is unavailable');

  const run = await ctx.deps.getRun(tenantId, rolloutCorrelationId);
  if (!run) throw new K777Failure('ROLLOUT_RUN_NOT_FOUND', `no executor run ${rolloutCorrelationId}`);
  if (run['runbook_id'] !== rolloutRunbookId) throw new K777Failure('ROLLOUT_RUN_MISMATCH', `run is not ${rolloutRunbookId}`);
  const outcome = storedOutcome(run);
  if (run['phase'] !== 'COMPLETED' || outcome['status'] !== 'COMPLETED') {
    throw new K777Failure('ROLLOUT_NOT_COMPLETED', `${rolloutRunbookId} run ${rolloutCorrelationId} is ${String(run['phase'])}`);
  }
  let report: Record<string, unknown>;
  try {
    report = obj(JSON.parse(String(obj(outcome['script'])['stdoutTail'] ?? '')));
  } catch {
    throw new K777Failure('ROLLOUT_RUN_MISMATCH', 'rollout run carries no readable outcome report');
  }
  if (report['mode'] === 'DRY_RUN') throw new K777Failure('ROLLOUT_WAS_DRY_RUN', `${rolloutCorrelationId} was a dry run`);
  if (!['APPLIED', 'IDEMPOTENT'].includes(String(report['mode'])) || report['image'] !== image
    || report['correlationId'] !== rolloutCorrelationId) {
    throw new K777Failure('ROLLOUT_RUN_MISMATCH', `${rolloutCorrelationId} did not release ${image}`);
  }
  ok(ctx, 'verify_governed_rollout', `${rolloutRunbookId} ${rolloutCorrelationId} ${String(report['mode'])}`);

  const live = await verifyLiveStatefulSet(ctx, site, image);
  ok(ctx, 'verify_live_statefulset', `${live.replicas} ready pod(s) on ${live.revision}`);
  const health = await probe(ctx.deps, serviceUrl(site.service, site));
  if (!health.ok) throw new K777Failure('DEPLOY_HEALTH_GATE_FAILED', `${site.service} readiness ${health.detail}`);
  ok(ctx, 'verify_readiness', health.detail);

  const evidence = {
    unit, namespace: site.namespace, workload: site.workload, strategy: 'ADOPT_GOVERNED_ROLLOUT', image,
    rolloutRunbookId, rolloutCorrelationId, revision: live.revision,
  };
  return {
    status: 'COMPLETED',
    message: `${unit} release adopted from ${rolloutRunbookId} ${rolloutCorrelationId}`,
    receipts: [
      { kind: 'deployment-receipts', scope: unit, stage: stageFor(unit), status: 'PASS', evidence },
      { kind: 'rollout-receipts', scope: unit, stage: stageFor(unit), status: 'PASS', evidence: { ...evidence, imageIds: live.imageIds } },
    ],
    outputs: evidence,
  };
}

async function runDeploy(ctx: Ctx, unit: string): Promise<Partial<K777RunbookResult>> {
  const targets = loadK777Targets(ctx.deps.repoRoot);
  if (K777_BINDING_UNITS.has(unit)) return runBinding(ctx, unit, targets);
  if (K777_ADOPTION_UNITS.has(unit)) {
    const site = adoptionTarget(unit, targets);
    if (!site) throw new K777Failure('STRATEGY_UNSUPPORTED', `${unit} has no governed rollout to adopt in ${K777_DEPLOY_TARGETS_PATH}`);
    return runStatefulAdoption(ctx, unit, site);
  }
  const target = deployableTarget(unit, targets);
  const repo = target.imageRepository.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const image = str(ctx.parameters, 'image', new RegExp(`^${repo}@sha256:[a-f0-9]{64}$`));
  const stage = Object.entries(K777_DEPLOY_UNITS).find(([, u]) => u === unit)?.[0]
    .replace('RB-K777-', '').replace(/-/g, '_') ?? '';

  const service = await kubeJson(ctx.deps, ['get', 'service', target.service, '-n', target.namespace]);
  if (!service) throw new K777Failure('TARGET_INVALID', `service ${target.service} not found`);
  const { base, slot } = resolveSlots(serviceSelector(service));
  const liveName = slotName(target.workload, slot.live);
  const targetName = slotName(target.workload, slot.target);
  const live = await kubeJson(ctx.deps, ['get', 'deployment', liveName, '-n', target.namespace]);
  if (!live) throw new K777Failure('TARGET_INVALID', `live deployment ${liveName} not found`);
  ok(ctx, 'resolve_slots', `live=${liveName} target=${targetName}`);

  const existing = await kubeJson(ctx.deps, ['get', 'deployment', targetName, '-n', target.namespace]);
  const existingImage = obj(obj(existing?.['metadata'])['annotations'])['korenet.cloud/k777-image'];
  const alreadyDeployed = existing !== null && existingImage === image;
  if (existing !== null && typeof existingImage === 'string' && !alreadyDeployed
    && (target.sharedWith ?? []).length > 0 && ctx.parameters['replaceSharedCandidate'] !== true) {
    throw new K777Failure('SHARED_TARGET_CONFLICT',
      `${targetName} already carries ${existingImage} for ${[unit, ...(target.sharedWith ?? [])].join('/')}; `
      + 'set replaceSharedCandidate to replace it');
  }
  if (alreadyDeployed) {
    ok(ctx, 'apply_candidate', `${targetName} already carries ${image}`);
  } else {
    await kubeApply(ctx.deps, buildTargetDeployment(live, target, base, slot.target, image, ctx.correlationId));
    ok(ctx, 'apply_candidate', `${targetName} -> ${image}`);
  }

  const candidateService = `${target.service}${CANDIDATE_SERVICE_SUFFIX}`;
  await kubeApply(ctx.deps, {
    apiVersion: 'v1', kind: 'Service',
    metadata: { name: candidateService, namespace: target.namespace, labels: { 'korenet.cloud/k777-slot': slot.target } },
    spec: { selector: selectorFor(base, slot.target), ports: obj(service['spec'])['ports'] },
  });
  ok(ctx, 'candidate_service', `${candidateService} selects ${slot.target}`);

  const rollback = async (reason: string): Promise<never> => {
    if (!alreadyDeployed) {
      if (existing === null) {
        await ctx.deps.kube(['delete', 'deployment', targetName, '-n', target.namespace, '--ignore-not-found']);
      } else {
        await ctx.deps.kube(['rollout', 'undo', `deployment/${targetName}`, '-n', target.namespace]);
      }
      ctx.steps.push({ name: 'auto_rollback', status: 'OK', detail: `${targetName} reverted; live slot untouched` });
    }
    throw new K777Failure('DEPLOY_HEALTH_GATE_FAILED', reason);
  };

  const rollout = await ctx.deps.kube(
    ['rollout', 'status', `deployment/${targetName}`, '-n', target.namespace, '--timeout=300s'], 330_000,
  );
  if (rollout.status !== 'COMPLETED') await rollback(`rollout did not converge: ${rollout.stderrTail.trim()}`);
  ok(ctx, 'rollout_status', 'converged');

  const digest = image.split('@')[1];
  const pods = await kubeJson(ctx.deps, ['get', 'pods', '-n', target.namespace, '-l',
    Object.entries(selectorFor(base, slot.target)).map(([k, v]) => `${k}=${v}`).join(',')]);
  const readyWithImage = ((pods?.['items'] as Record<string, unknown>[] | undefined) ?? []).filter((pod) => {
    const statuses = (obj(pod['status'])['containerStatuses'] as Record<string, unknown>[] | undefined) ?? [];
    const c = statuses.find((s) => s['name'] === target.container);
    return c?.['ready'] === true && typeof c['imageID'] === 'string' && (c['imageID'] as string).endsWith(digest);
  }).length;
  if (readyWithImage === 0) await rollback('no ready pod runs the requested digest');
  ok(ctx, 'verify_digest', `${readyWithImage} ready pod(s) run ${digest}`);

  const health = await probe(ctx.deps, serviceUrl(candidateService, target));
  if (!health.ok) await rollback(`candidate readiness probe failed (${health.detail})`);
  ok(ctx, 'candidate_readiness', health.detail);

  const evidence = { unit, namespace: target.namespace, workload: targetName, slot: slot.target, image, candidateService };
  return {
    status: 'COMPLETED',
    message: `${unit} candidate ${targetName} is ready and receives no traffic`,
    receipts: [
      { kind: 'deployment-receipts', scope: unit, stage, status: 'PASS', evidence },
      { kind: 'rollout-receipts', scope: unit, stage, status: 'PASS', evidence: { ...evidence, readyPodsWithDigest: readyWithImage } },
    ],
    outputs: evidence,
  };
}

function trafficGroups(sites: string[], targets: Record<string, K777Entry>): Map<string, { target: K777Target; sites: string[] }> {
  const groups = new Map<string, { target: K777Target; sites: string[] }>();
  for (const site of sites) {
    const target = deployableTarget(site, targets);
    for (const peer of target.sharedWith ?? []) {
      if (!sites.includes(peer)) {
        throw new K777Failure('SHARED_TARGET_INCOMPLETE', `${site} shares ${target.service} with ${peer}; switch both together`);
      }
    }
    const key = `${target.namespace}/${target.service}`;
    const group = groups.get(key) ?? { target, sites: [] };
    group.sites.push(site);
    groups.set(key, group);
  }
  return groups;
}

async function runTraffic(ctx: Ctx): Promise<Partial<K777RunbookResult>> {
  const sites = list(ctx.parameters, 'sites');
  const decisions = obj(ctx.parameters['siteDecisions']);
  for (const site of sites) {
    if (decisions[site] !== 'CONDITIONAL_GO') {
      throw new K777Failure('SITE_NOT_VERIFIED', `${site} decision must be CONDITIONAL_GO, got ${String(decisions[site])}`);
    }
  }
  const targets = loadK777Targets(ctx.deps.repoRoot);
  const adopted = sites.filter((site) => adoptionTarget(site, targets));
  const groups = trafficGroups(sites.filter((site) => !adopted.includes(site)), targets);
  const receipts: K777ReceiptRequest[] = [];
  const switched: Record<string, unknown> = {};
  // An adopted stateful rollout serves in place once verified; there is no selector to switch.
  for (const site of adopted) {
    const target = adoptionTarget(site, targets) as K777Target;
    const live = await verifyLiveStatefulSet(ctx, target, null);
    const health = await probe(ctx.deps, serviceUrl(target.service, target));
    if (!health.ok) throw new K777Failure('TRAFFIC_HEALTH_GATE_FAILED', `${site} ${target.service} readiness ${health.detail}`);
    ok(ctx, 'verify_in_place_serving', `${site}: ${live.replicas} ready pod(s) on ${live.revision}`);
    switched[`${target.namespace}/${target.service}`] = { mode: 'IN_PLACE_STATEFUL', switched: false, revision: live.revision };
    receipts.push({
      kind: 'traffic-enable-receipts', scope: site, stage: 'ENABLE_ONLY_VERIFIED_TRAFFIC', status: 'PASS',
      evidence: { site, host: target.host, service: `${target.namespace}/${target.service}`, mode: 'IN_PLACE_STATEFUL', revision: live.revision },
    });
  }
  for (const [key, { target, sites: groupSites }] of groups) {
    const service = await kubeJson(ctx.deps, ['get', 'service', target.service, '-n', target.namespace]);
    if (!service) throw new K777Failure('TARGET_INVALID', `service ${key} not found`);
    const current = serviceSelector(service);
    const { base, slot } = resolveSlots(current);
    const candidateName = slotName(target.workload, slot.target);
    const candidate = await kubeJson(ctx.deps, ['get', 'deployment', candidateName, '-n', target.namespace]);
    const desired = Number(obj(candidate?.['spec'])['replicas'] ?? 1);
    const ready = Number(obj(candidate?.['status'])['readyReplicas'] ?? 0);
    if (!candidate || ready < Math.max(desired, 1)) {
      throw new K777Failure('CANDIDATE_NOT_READY', `${candidateName} has ${ready}/${desired} ready replicas`);
    }
    const candidateHealth = await probe(ctx.deps, serviceUrl(`${target.service}${CANDIDATE_SERVICE_SUFFIX}`, target));
    if (!candidateHealth.ok) throw new K777Failure('CANDIDATE_NOT_READY', `candidate probe ${candidateHealth.detail}`);

    const next = selectorFor(base, slot.target);
    await kubeRun(ctx.deps, ['patch', 'service', target.service, '-n', target.namespace, '--type', 'merge', '-p',
      JSON.stringify({ metadata: { annotations: { [PREVIOUS_SELECTOR_ANNOTATION]: JSON.stringify(current) } }, spec: { selector: next } })],
      'TRAFFIC_SWITCH_FAILED');
    ok(ctx, 'switch_selector', `${key}: ${slot.live} -> ${slot.target}`);

    const live = await probe(ctx.deps, serviceUrl(target.service, target));
    if (!live.ok) {
      await ctx.deps.kube(['patch', 'service', target.service, '-n', target.namespace, '--type', 'merge', '-p',
        JSON.stringify({ spec: { selector: current } })]);
      ctx.steps.push({ name: 'auto_rollback', status: 'OK', detail: `${key} selector restored` });
      throw new K777Failure('TRAFFIC_HEALTH_GATE_FAILED', `${key} unhealthy after switch (${live.detail}); selector restored`);
    }
    switched[key] = { from: slot.live, to: slot.target, workload: candidateName };
    for (const site of groupSites) {
      receipts.push({
        kind: 'traffic-enable-receipts', scope: site, stage: 'ENABLE_ONLY_VERIFIED_TRAFFIC', status: 'PASS',
        evidence: { site, host: target.host, service: key, slot: slot.target, workload: candidateName },
      });
    }
  }
  return { status: 'COMPLETED', message: `traffic enabled for ${sites.join(', ')}`, receipts, outputs: { switched } };
}

async function runRollback(ctx: Ctx): Promise<Partial<K777RunbookResult>> {
  const units = list(ctx.parameters, 'units');
  const targets = loadK777Targets(ctx.deps.repoRoot);
  const receipts: K777ReceiptRequest[] = [];
  const restored: Record<string, unknown> = {};
  const seen = new Set<string>();
  for (const unit of units) {
    const adopted = adoptionTarget(unit, targets);
    if (adopted) {
      throw new K777Failure('USE_GOVERNED_STATEFUL_ROLLBACK',
        `${unit} rolls back through ${String(adopted.rolloutRunbookId)} with its verified rollbackImage`);
    }
    const target = deployableTarget(unit, targets);
    const key = `${target.namespace}/${target.service}`;
    if (!seen.has(key)) {
      seen.add(key);
      const service = await kubeJson(ctx.deps, ['get', 'service', target.service, '-n', target.namespace]);
      if (!service) throw new K777Failure('TARGET_INVALID', `service ${key} not found`);
      const previousRaw = obj(obj(service['metadata'])['annotations'])[PREVIOUS_SELECTOR_ANNOTATION];
      if (typeof previousRaw === 'string') {
        const previous = JSON.parse(previousRaw) as Record<string, string>;
        await kubeRun(ctx.deps, ['patch', 'service', target.service, '-n', target.namespace, '--type', 'merge', '-p',
          JSON.stringify({ metadata: { annotations: { [PREVIOUS_SELECTOR_ANNOTATION]: null } }, spec: { selector: previous } })],
          'ROLLBACK_FAILED');
        ok(ctx, 'restore_selector', `${key} -> ${JSON.stringify(previous)}`);
        restored[key] = { selector: previous };
      } else {
        const { slot } = resolveSlots(serviceSelector(service));
        if (slot.target === 'green') {
          await kubeRun(ctx.deps, ['delete', 'deployment', slotName(target.workload, 'green'), '-n', target.namespace,
            '--ignore-not-found'], 'ROLLBACK_FAILED');
        }
        ok(ctx, 'remove_candidate', `${key}: no traffic switch to revert; non-serving candidate removed`);
        restored[key] = { selector: serviceSelector(service), candidateRemoved: slot.target === 'green' };
      }
      await ctx.deps.kube(['delete', 'service', `${target.service}${CANDIDATE_SERVICE_SUFFIX}`, '-n', target.namespace, '--ignore-not-found']);
      const health = await probe(ctx.deps, serviceUrl(target.service, target));
      if (!health.ok) throw new K777Failure('ROLLBACK_UNHEALTHY', `${key} unhealthy after rollback (${health.detail})`);
    }
    receipts.push({
      kind: 'rollback-verification', scope: unit, stage: 'VERIFY_ROLLBACK', status: 'PASS',
      evidence: { unit, service: key, ...obj(restored[key]) },
    });
  }
  return { status: 'COMPLETED', message: `rolled back ${units.join(', ')}`, receipts, outputs: { restored } };
}

function manifestDigest(repoRoot: string): string {
  const manifest = JSON.parse(fs.readFileSync(path.join(repoRoot, 'release', 'korenet-777', 'manifest.json'), 'utf8')) as Record<string, unknown>;
  const { manifestDigest: declared, ...body } = manifest;
  const computed = `sha256:${sha256(canonical(body))}`;
  if (computed !== declared) throw new K777Failure('MANIFEST_DIGEST_MISMATCH', `shipped manifest digest ${String(declared)} != ${computed}`);
  return computed;
}

async function runPublish(ctx: Ctx): Promise<Partial<K777RunbookResult>> {
  const tenantId = str(ctx.parameters, 'tenantId', UUID);
  const digest = manifestDigest(ctx.deps.repoRoot);
  if (ctx.parameters['manifestDigest'] !== digest) throw new K777Failure('MANIFEST_DIGEST_MISMATCH', 'manifestDigest does not match the shipped manifest');
  if (ctx.parameters['bundleDecision'] !== 'GO') throw new K777Failure('BUNDLE_NOT_GO', 'bundleDecision must be GO');
  const decisions = obj(ctx.parameters['siteDecisions']);
  const targets = loadK777Targets(ctx.deps.repoRoot);
  const sites = Object.keys(targets).filter((unit) => !K777_BINDING_UNITS.has(unit));
  const notGo = sites.filter((site) => decisions[site] !== 'GO');
  if (notGo.length) throw new K777Failure('SITE_NOT_GO', `sites not GO: ${notGo.join(', ')}`);
  const heads = obj(ctx.parameters['receiptHeads']);
  if (Object.keys(heads).length === 0) throw new K777Failure('INVALID_PARAMETER', 'receiptHeads is required');
  if (!ctx.deps.putArtifact) throw new K777Failure('STORE_UNAVAILABLE', 'executor artifact store is unavailable');
  const receipt = {
    documentType: 'KORENET_777_MULTI_SITE_GO_LIVE_RECEIPT',
    publicationId: 'KORENET777-429c9bcd-a566-4f42-a4bb-d84c947f0ac3',
    manifestDigest: digest,
    bundleDecision: 'GO',
    siteDecisions: Object.fromEntries(sites.map((s) => [s, 'GO'])),
    receiptHeads: heads,
    correlationId: ctx.correlationId,
    publishedAtUtc: (ctx.deps.now ?? (() => new Date()))().toISOString(),
    signature: 'owner approval envelope (verified by the executor approval gate)',
  };
  const content = canonical(receipt);
  const receiptSha256 = `sha256:${sha256(content)}`;
  const artifactRef = await ctx.deps.putArtifact(tenantId, ctx.correlationId, 'k777-go-live-receipt.json', Buffer.from(content, 'utf8'));
  ok(ctx, 'persist_receipt', `${artifactRef} ${receiptSha256}`);
  return {
    status: 'COMPLETED',
    message: 'multi-site GO LIVE receipt published',
    receipts: [
      { kind: 'go-live-receipts', scope: 'BUNDLE', stage: 'PUBLISH_MULTI_SITE_GO_LIVE_RECEIPT', status: 'PASS', evidence: { receiptSha256, artifactRef } },
    ],
    outputs: { receipt, receiptSha256, artifactRef },
  };
}

// ---------------------------------------------------------------------------
// Money
// ---------------------------------------------------------------------------

function apiUrl(deps: K777Deps, suffix: string): string {
  const base = new URL(deps.apiBaseUrl.endsWith('/') ? deps.apiBaseUrl : `${deps.apiBaseUrl}/`);
  const internal = base.protocol === 'http:' && base.hostname.endsWith('.svc.cluster.local');
  if (base.protocol !== 'https:' && !internal) throw new K777Failure('API_URL_REJECTED', 'API must be HTTPS or in-cluster HTTP');
  if (!deps.apiAllowedHosts.includes(base.hostname.toLowerCase())) throw new K777Failure('API_URL_REJECTED', 'API host is not allowlisted');
  return new URL(suffix.replace(/^\//, ''), base).toString();
}

async function apiCall(ctx: Ctx, method: string, suffix: string, body?: string): Promise<HttpResponse> {
  const headers: Record<string, string> = {
    Authorization: `Bearer ${ctx.deps.apiToken()}`,
    'X-Correlation-ID': ctx.correlationId,
    Accept: 'application/json',
  };
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  try {
    return await ctx.deps.http(apiUrl(ctx.deps, suffix), { method, headers, body });
  } catch (error) {
    if (error instanceof K777Failure) throw error;
    throw new K777Failure('API_UNREACHABLE', `${method} ${suffix} outcome unknown`, 'UNKNOWN');
  }
}

function parseObject(body: string, label: string): Record<string, unknown> {
  try {
    return obj(JSON.parse(body));
  } catch {
    throw new K777Failure('API_RESPONSE_MALFORMED', `${label} returned malformed JSON`, 'UNKNOWN');
  }
}

function moneyParameters(ctx: Ctx): { vaultId: string; amount: string; currency: string } {
  const amount = str(ctx.parameters, 'amount', AMOUNT);
  if (toMinor(amount) <= 0n) throw new K777Failure('INVALID_PARAMETER', 'amount must be positive');
  return {
    vaultId: str(ctx.parameters, 'sourceVaultId', SAFE_ID),
    amount,
    currency: str(ctx.parameters, 'currency', CURRENCY),
  };
}

async function runReserve(ctx: Ctx, step: MoneyStep): Promise<Partial<K777RunbookResult>> {
  const { vaultId, amount, currency } = moneyParameters(ctx);
  const idempotencyKey = str(ctx.parameters, 'idempotencyKey', SAFE_ID);
  flag(ctx.parameters, 'reservationAmountApproved');
  for (const name of WORKFLOW_FLAGS[step.artifactId].RESERVE) flag(ctx.parameters, name);
  const ttl = ctx.parameters['ttlSeconds'] ?? 3600;
  if (!Number.isInteger(ttl) || (ttl as number) < 30 || (ttl as number) > 86400) {
    throw new K777Failure('INVALID_PARAMETER', 'ttlSeconds must be an integer between 30 and 86400');
  }
  const purpose = `${step.artifactId} ${step.from}->${step.to}`;
  // Amount is emitted as the exact decimal literal; it never passes through a float.
  const body = `{"request":${JSON.stringify(purpose)},"vaultId":${JSON.stringify(vaultId)},"amount":${amount},`
    + `"currency":${JSON.stringify(currency)},"idempotencyKey":${JSON.stringify(idempotencyKey)},"ttlSeconds":${ttl},`
    + `"correlationId":${JSON.stringify(ctx.correlationId)},"purpose":${JSON.stringify(purpose)},`
    + `"metadata":${JSON.stringify(JSON.stringify({ runbookId: ctx.runbookId, artifactId: step.artifactId }))}}`;
  const response = await apiCall(ctx, 'POST', 'api/v1/treasury/reservations/prepare', body);
  if (response.status === 422) throw new K777Failure('INSUFFICIENT_FUNDS', response.body.slice(0, 300));
  if (response.status === 409) throw new K777Failure('IDEMPOTENCY_CONFLICT', response.body.slice(0, 300));
  if (response.status === 400 || response.status === 401 || response.status === 403) {
    throw new K777Failure('RESERVATION_REJECTED', `HTTP ${response.status}`);
  }
  if (response.status !== 200) throw new K777Failure('RESERVATION_OUTCOME_UNKNOWN', `HTTP ${response.status}`, 'UNKNOWN');
  const reservation = parseObject(response.body, 'prepare');
  const reservationId = jsonField(reservation, 'reservationId');
  const status = jsonField(reservation, 'status');
  const bookedAmount = rawJsonNumber(response.body, 'amount');
  if (typeof reservationId !== 'string' || !reservationId) throw new K777Failure('RESERVATION_OUTCOME_UNKNOWN', 'no reservationId returned', 'UNKNOWN');
  if (String(status).toUpperCase() !== 'RESERVED' || bookedAmount === null || toMinor(bookedAmount) !== toMinor(amount)
    || jsonField(reservation, 'currency') !== currency || jsonField(reservation, 'vaultId') !== vaultId) {
    throw new K777Failure('RESERVATION_MISMATCH', `reservation ${reservationId} does not match the approved instruction`, 'RECONCILING');
  }
  ok(ctx, 'prepare_reservation', `${reservationId} RESERVED ${amount} ${currency}`);
  return {
    status: 'COMPLETED',
    message: `reservation ${reservationId} booked`,
    outputs: {
      reservationId, vaultId, amount, currency, idempotent: jsonField(reservation, 'idempotent') === true,
      expiresAt: jsonField(reservation, 'expiresAt'),
      workflowEvidence: { sourceVaultReservationBooked: true, reservationId },
    },
  };
}

const RAIL_DISPATCHED = new Set(['SUBMITTED', 'DISPATCHED', 'COMPLETED', 'ACCEPTED', 'INSTRUCTION_ACCEPTED']);

async function runInstruct(ctx: Ctx, step: MoneyStep, isRegisteredRail: (id: string) => boolean): Promise<Partial<K777RunbookResult>> {
  const { vaultId, amount, currency } = moneyParameters(ctx);
  const reservationId = str(ctx.parameters, 'reservationId', SAFE_ID);
  const tenantId = str(ctx.parameters, 'tenantId', UUID);
  const railRunbookId = str(ctx.parameters, 'railRunbookId', /^RB-[A-Z0-9-]+$/);
  const railCorrelationId = str(ctx.parameters, 'railCorrelationId', UUID);
  for (const name of WORKFLOW_FLAGS[step.artifactId].INSTRUCT) flag(ctx.parameters, name);
  const uetr = ctx.parameters['uetr'];
  const koreId = ctx.parameters['koreId'];
  if (uetr !== undefined && !(typeof uetr === 'string' && (UUID.test(uetr) || /^[0-9a-f]{32}$/i.test(uetr)))) {
    throw new K777Failure('INVALID_PARAMETER', 'uetr must be a UUID or 32-character hex');
  }
  if (koreId !== undefined && !(typeof koreId === 'string' && SAFE_ID.test(koreId) && koreId.length <= 64)) {
    throw new K777Failure('INVALID_PARAMETER', 'koreId has an invalid format');
  }
  if (uetr === undefined && koreId === undefined) throw new K777Failure('INVALID_PARAMETER', 'uetr or koreId is required');
  const creditorName = str(ctx.parameters, 'creditorName');
  if (creditorName.length > 256) throw new K777Failure('INVALID_PARAMETER', 'creditorName exceeds 256 characters');
  const registration = {
    alreadyDispatched: true,
    uetr: uetr as string | undefined,
    koreId: koreId as string | undefined,
    instructionId: str(ctx.parameters, 'instructionId', SAFE_ID),
    idempotencyKey: `k777:${reservationId}`,
    currency,
    debtorAccount: str(ctx.parameters, 'debtorAccount', /^[A-Za-z0-9][A-Za-z0-9._:-]{0,63}$/),
    creditorAccount: str(ctx.parameters, 'creditorAccount', /^[A-Za-z0-9][A-Za-z0-9._:-]{0,63}$/),
    creditorName,
    clearingRail: str(ctx.parameters, 'clearingRail', /^[A-Z0-9_]{2,32}$/),
    status: 'DISPATCHED',
    correlationId: ctx.correlationId,
    reconciliationSource: ctx.runbookId,
    originService: 'mcp-runbook-executor',
    dispatchEvidenceRef: `${railRunbookId}:${railCorrelationId}`,
  };
  if (isK777RunbookId(railRunbookId) || !isRegisteredRail(railRunbookId)) {
    throw new K777Failure('RAIL_NOT_REGISTERED', `${railRunbookId} is not a registered executable money runbook`);
  }
  if (!ctx.deps.getRun) throw new K777Failure('STORE_UNAVAILABLE', 'executor run store is unavailable');

  const current = await apiCall(ctx, 'GET', `api/v1/treasury/reservations/${encodeURIComponent(reservationId)}`);
  if (current.status === 404) throw new K777Failure('RESERVATION_NOT_FOUND', reservationId);
  if (current.status !== 200) throw new K777Failure('RESERVATION_READ_FAILED', `HTTP ${current.status}`, 'UNKNOWN');
  const reservation = parseObject(current.body, 'reservation');
  const reservedAmount = rawJsonNumber(current.body, 'amount');
  if (String(jsonField(reservation, 'status')).toUpperCase() !== 'RESERVED' || reservedAmount === null
    || toMinor(reservedAmount) !== toMinor(amount) || jsonField(reservation, 'currency') !== currency
    || jsonField(reservation, 'vaultId') !== vaultId) {
    throw new K777Failure('RESERVATION_NOT_BOOKED', `${reservationId} is not a RESERVED ${amount} ${currency} hold on ${vaultId}`);
  }
  ok(ctx, 'verify_reservation', `${reservationId} RESERVED`);

  const run = await ctx.deps.getRun(tenantId, railCorrelationId);
  if (!run) throw new K777Failure('RAIL_RUN_NOT_FOUND', `no executor run ${railCorrelationId}`);
  if (run['runbook_id'] !== railRunbookId) throw new K777Failure('RAIL_RUN_MISMATCH', 'run belongs to a different runbook');
  const phase = String(run['phase']);
  const railResult = storedOutcome(run);
  if (phase === 'UNKNOWN' || phase === 'ACCEPTED') {
    throw new K777Failure('RAIL_OUTCOME_UNKNOWN', `rail run ${railCorrelationId} is ${phase}; reconcile before commit`, 'RECONCILING');
  }
  if (phase === 'FAILED') {
    const released = await apiCall(ctx, 'POST', `api/v1/treasury/reservations/${encodeURIComponent(reservationId)}/release`,
      JSON.stringify({ correlationId: ctx.correlationId }));
    ctx.steps.push({ name: 'release_reservation', status: released.status === 200 ? 'OK' : 'FAILED', detail: `HTTP ${released.status}` });
    throw new K777Failure('RAIL_FAILED', `rail run failed; reservation release HTTP ${released.status}`);
  }
  const railStatus = String(railResult['status'] ?? railResult['executionStatus'] ?? '').toUpperCase();
  if (phase !== 'COMPLETED' || !RAIL_DISPATCHED.has(railStatus)) {
    throw new K777Failure('RAIL_NOT_DISPATCHED', `rail run phase ${phase} status ${railStatus || 'none'}`, 'RECONCILING');
  }
  const railAmount = railResult['amount'];
  if (railAmount !== undefined && !(typeof railAmount === 'string' && AMOUNT.test(railAmount)
    && toMinor(railAmount) === toMinor(amount))) {
    throw new K777Failure('RAIL_RUN_MISMATCH', `rail amount ${String(railAmount)} != ${amount}`, 'RECONCILING');
  }
  if (railResult['currency'] !== undefined && railResult['currency'] !== currency) {
    throw new K777Failure('RAIL_RUN_MISMATCH', `rail currency ${String(railResult['currency'])} != ${currency}`, 'RECONCILING');
  }
  ok(ctx, 'verify_rail_dispatch', `${railRunbookId} ${railStatus}`);

  const commit = await apiCall(ctx, 'POST', `api/v1/treasury/reservations/${encodeURIComponent(reservationId)}/commit`,
    JSON.stringify({ correlationId: ctx.correlationId }));
  if (commit.status !== 200) {
    throw new K777Failure('COMMIT_OUTCOME_UNKNOWN', `HTTP ${commit.status}; funds dispatched by rail, reconcile`, 'RECONCILING');
  }
  ok(ctx, 'commit_reservation', reservationId);

  const registrationBody = JSON.stringify(registration).replace(/}$/, `,"amount":${amount}}`);
  const registered = await apiCall(ctx, 'POST', 'api/v1/payments/instructions/register', registrationBody);
  const registeredBody = registered.status === 200 || registered.status === 201 ? parseObject(registered.body, 'register') : {};
  if ((registered.status !== 200 && registered.status !== 201) || jsonField(registeredBody, 'succeeded') !== true) {
    throw new K777Failure('INSTRUCTION_REGISTRATION_FAILED',
      `HTTP ${registered.status} ${String(jsonField(registeredBody, 'errorCode') ?? '')}; reservation committed, register manually`.trim(),
      'RECONCILING');
  }
  ok(ctx, 'register_instruction', `HTTP ${registered.status} ${String(jsonField(registeredBody, 'registrationKey') ?? '')}`.trim());
  return {
    status: 'COMPLETED',
    message: `${step.artifactId} ${step.from}->${step.to}: instruction registered; settlement PENDING`,
    outputs: {
      reservationId, railRunbookId, railCorrelationId, railStatus, settlementStatus: 'PENDING',
      workflowEvidence: { externalFinalityVerified: false, ledgerPostingVerified: false },
    },
  };
}

// ---------------------------------------------------------------------------
// Entry point
// ---------------------------------------------------------------------------

export async function executeK777Runbook(options: {
  runbookId: string;
  parameters: Record<string, unknown>;
  correlationId: string;
  deps: K777Deps;
  isRegisteredRail: (runbookId: string) => boolean;
}): Promise<K777RunbookResult> {
  const { runbookId, parameters, correlationId, deps } = options;
  const money = K777_MONEY_STEPS[runbookId];
  const errorTopic = money?.errorTopic ?? 'korenet-infrastructure-errors';
  const ctx: Ctx = { runbookId, parameters, correlationId, deps, steps: [] };
  const base = {
    runbookId, correlationId, movesMoney: Boolean(money), errorTopic,
    executedAt: (deps.now ?? (() => new Date()))().toISOString(),
  };
  try {
    let partial: Partial<K777RunbookResult>;
    if (runbookId === K777_RUNBOOK_IDS.mapping) partial = await runMapping(ctx);
    else if (K777_DEPLOY_UNITS[runbookId]) partial = await runDeploy(ctx, K777_DEPLOY_UNITS[runbookId]);
    else if (runbookId === K777_RUNBOOK_IDS.traffic) partial = await runTraffic(ctx);
    else if (runbookId === K777_RUNBOOK_IDS.rollback) partial = await runRollback(ctx);
    else if (runbookId === K777_RUNBOOK_IDS.publish) partial = await runPublish(ctx);
    else if (money?.action === 'RESERVE') partial = await runReserve(ctx, money);
    else if (money?.action === 'INSTRUCT') partial = await runInstruct(ctx, money, options.isRegisteredRail);
    else throw new K777Failure('UNKNOWN_RUNBOOK', runbookId);
    return {
      ...base,
      status: partial.status ?? 'COMPLETED',
      message: partial.message ?? '',
      steps: ctx.steps,
      receipts: partial.receipts ?? [],
      retryAllowed: false,
      outputs: partial.outputs ?? {},
    };
  } catch (error) {
    const failure = error instanceof K777Failure ? error : new K777Failure('HANDLER_ERROR', error instanceof Error ? error.message : String(error));
    ctx.steps.push({ name: 'abort', status: 'FAILED', detail: failure.message });
    return {
      ...base,
      status: failure.status,
      message: failure.message,
      steps: ctx.steps,
      receipts: [],
      retryAllowed: false,
      outputs: { errorCode: failure.code },
    };
  }
}
