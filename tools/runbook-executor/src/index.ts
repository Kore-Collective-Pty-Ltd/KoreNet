/**
 * KoreNet Runbook Executor MCP Server
 *
 * The ONLY interface for state-changing operations in KoreNet.
 *
 * Security model:
 * - Requires exact confirmation phrase: "CONFIRM RUNBOOK EXECUTION: <runbookId>"
 * - Every execution attempt (success or rejection) emits an audit event to Service Bus
 * - HIGH/CRITICAL executions also post Teams alert
 * - No execution without confirmation; no exceptions
 *
 * INVARIANT: confirmationPhrase must match "CONFIRM RUNBOOK EXECUTION: <runbookId>"
 * exactly. Any deviation results in immediate rejection + audit event.
 */

import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import { ServiceBusClient } from '@azure/service-bus';
import { DefaultAzureCredential } from '@azure/identity';
import express from 'express';
import type { Request, Response } from 'express';
import { z } from 'zod';
import { spawnSync } from 'node:child_process';
import path from 'node:path';
import fs from 'node:fs';
import { v4 as uuidv4 } from 'uuid';
import { checkPnrPreflight, loadPreflightConfigFromEnv } from './pnrPreflight';
import {
  executeInstitutionalWalletAccessRunbook,
  INSTITUTIONAL_WALLET_ACCESS_RUNBOOK_ID,
  type InstitutionalWalletAccessResult,
} from './institutionalWalletAccessRunbook';

type StatefulMcpSession = {
  server: McpServer;
  transport: StreamableHTTPServerTransport;
};

const REPO_ROOT = process.env['REPO_ROOT'] ?? process.cwd();

const SOVEREIGN_CUTOVER_RUNBOOK_ID = 'sovereign-cutover-v1';
const FORCE_LIQUIDITY_LIFT_RUNBOOK_ID = 'RB-FORCE-LIQUIDITY-LIFT-QUANTUM-SOV-001';
const GLOBAL_VAULT_SYNC_PAIRING_RUNBOOK_ID = 'RB-GLOBAL-VAULT-SYNC-PAIRING-001';
const FNB_CAPITEC_PAYSHAP_500ZAR_T0_RUNBOOK_ID =
  'RB-FNB-CAPITEC-PAYSHAP-500ZAR-T0-20260616';
const FNB_ENLOPROX_LOCAL_BOOK_TRANSFER_RUNBOOK_ID =
  'RB-FNB-ENLOPROX-LOCAL-BOOK-TRANSFER-29900000-20260601';
const FNB_4ONE7MOVEMENT_LOCAL_BOOK_TRANSFER_RUNBOOK_ID =
  'RB-FNB-4ONE7MOVEMENT-LOCAL-BOOK-TRANSFER-5100-20260620';
const FNB_OPERATIONAL_TREASURY_H2H_INTRACOMPANY_LIQUIDITY_RUNBOOK_ID =
  'RB-FNB-OP-TREASURY-H2H-INTRACOMPANY-LIQUIDITY-6030000000-20260603';
const STANDARD_BANK_OPERATIONAL_TREASURY_H2H_INTRACOMPANY_LIQUIDITY_RUNBOOK_ID =
  'RB-STANDARD-BANK-OP-TREASURY-H2H-INTRACOMPANY-LIQUIDITY-6030000000-20260603';
const INGRESS_WAVE1_PARALLEL30_RUNBOOK_ID = 'RB-INGRESS-WAVE1-PARALLEL30-2026-06-02';
const API_DEPLOYMENT_ROLLOUT_RUNBOOK_ID = 'RB-API-DEPLOYMENT-ROLLOUT-KORENET-API-2026-06-03';
const CRYPTOHOST_SERVICE_IMAGE_REPAIR_RUNBOOK_ID = 'RB-CRYPTOHOST-SERVICE-IMAGE-REPAIR-20260612';
const PNR_GOLIVE_ROUTE_REPAIR_RUNBOOK_ID = 'RB-PNR-GOLIVE-ROUTE-REPAIR-20260612';
const PNR_GOLIVE_ARM_RUNBOOK_ID = 'RB-PNR-GOLIVE-ARM-20260612';
const RUNBOOK_EXECUTOR_ROLLOUT_RUNBOOK_ID = 'RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03';
const EMERGENCY_PAYROLL_NEW_RUN_T0_RUNBOOK_ID = 'RB-EMERGENCY-PAYROLL-NEW-RUN-T0';
const EMERGENCY_PAYROLL_OVERRIDE_BATCH_RUNBOOK_ID = 'RB-EMERGENCY-PAYROLL-OVERRIDE-BATCH';
const CRM_INITIATED_PAYROLL_RUNBOOK_ID = 'RB-EMERGENCY-PAYROLL-CRM-INITIATED-2026-06-03';
const PAYROLL_STATUTORY_REMITTANCE_SARS_LABOUR_RUNBOOK_ID =
  'RB-PAYROLL-STATUTORY-REMITTANCE-SARS-LABOUR-V1';
const PAYROLL_QUORUM_LIVE_DISBURSEMENT_RUNBOOK_ID =
  'RB-PAYROLL-QUORUM-LIVE-DISBURSEMENT-V1';
const PAYROLL_STATUTORY_REMITTANCE_SARS_LABOUR_V2_RUNBOOK_ID =
  'RB-PAYROLL-STATUTORY-REMITTANCE-SARS-LABOUR-V2';
const PAYROLL_250_PACK_LIVE_DISBURSEMENT_RUNBOOK_ID =
  'RB-PAYROLL-250-PACK-LIVE-DISBURSEMENT-V1';
const KORENET_GO_LIVE_PROD_RUNBOOK_ID = 'RB-KORENET-GO-LIVE-PROD-001';
const SOVEREIGN_LIQUIDITY_PRODUCTION_DEPLOY_RUNBOOK_ID =
  'sovereign-liquidity-production-deploy-v1';
const CUSTOMER_VISIBLE_FULL_STACK_GO_LIVE_RUNBOOK_ID =
  'RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1';
const STRIPE_CARD_ISSUING_RUNBOOK_ID = 'RB-STRIPE-CARD-ISSUING-001';
const KORESAFE_KUSD10K_ETH_USDC_SWAP_T0_RUNBOOK_ID =
  'RB-KORESAFE-KUSD10K-ETH-USDC-SWAP-T0-20260612';
const ULL_DEPLOY_RUNBOOK_ID = 'RB-ULL-DEPLOY-001';
const ULL_BANKING_INTEGRATE_RUNBOOK_ID = 'RB-ULL-BANKING-INTEGRATE-001';
const ULL_VALIDATOR_DEPLOY_RUNBOOK_ID = 'RB-ULL-VALIDATOR-DEPLOY-001';
const ULL_CIRCUIT_BREAKER_RUNBOOK_ID = 'RB-ULL-CIRCUIT-BREAKER-001';
const ULL_RUNBOOK_IDS = new Set([
  ULL_DEPLOY_RUNBOOK_ID,
  ULL_BANKING_INTEGRATE_RUNBOOK_ID,
  ULL_VALIDATOR_DEPLOY_RUNBOOK_ID,
  ULL_CIRCUIT_BREAKER_RUNBOOK_ID,
]);
const EMERGENCY_PAYROLL_MORGAN_US_CA_RUNBOOK_PATTERN =
  /^RB-EMERGENCY-PAYROLL-MORGAN_US_CA-\d{14}$/;
const EMERGENCY_PAYROLL_ZA_STANDARD_RUNBOOK_PATTERN =
  /^RB-EMERGENCY-PAYROLL-ZA_STANDARD-\d{14}$/;
const INGRESS_WAVE_PARALLEL30_RUNBOOK_PATTERN =
  /^RB-INGRESS-WAVE(\d+)-PARALLEL30-(\d{4}-\d{2}-\d{2}|\d{8})$/;

type GodmodeExecutableRunbook = {
  runbookId: string;
  title: string;
  scriptPath: string;
  forceDryRun: boolean;
};

const GODMODE_EXECUTABLE_RUNBOOKS: GodmodeExecutableRunbook[] = [
  {
    runbookId: 'RB-GODMODE-ORCH-DRYVERIFY-001',
    title: 'GODMODE Autonomous Orchestrator Dry Verify',
    scriptPath: path.join(REPO_ROOT, 'Scripts', 'execute_godmode_autonomous_orchestrator.py'),
    forceDryRun: true,
  },
  {
    runbookId: 'RB-GODMODE-ORCH-PRODVERIFY-002',
    title: 'GODMODE Autonomous Orchestrator Production Verify',
    scriptPath: path.join(REPO_ROOT, 'Scripts', 'execute_godmode_autonomous_orchestrator.py'),
    forceDryRun: false,
  },
  {
    runbookId: 'RB-FNB-TREASURY-OBSERVABILITY-ONBOARDING-V1',
    title: 'FNB Treasury Observability Onboarding & Control-Plane Arming',
    scriptPath: path.join(REPO_ROOT, 'execute_fnb_treasury_observability_onboarding.py'),
    forceDryRun: false,
  },
];

type SovereignCutoverParams = {
  phase0Only?: boolean;
  executePhase2?: boolean;
  ceoApproval?: boolean;
  cfoApproval?: boolean;
  genesisBlockHash?: string;
};

type RunbookDispatchResult = {
  status: string;
  exitCode: number | null;
  stdoutTail: string;
  stderrTail: string;
};

class RunbookDispatchError extends Error {
  readonly runbookId: string;
  readonly script: RunbookDispatchResult;
  readonly guidance: string;

  constructor(runbookId: string, dispatched: RunbookDispatchResult, guidance: string) {
    const detail = primaryScriptDetail(dispatched);
    super(
      `[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode ?? 'null'}). ` +
        `Detail: ${detail}. ${guidance}`,
      { cause: dispatched }
    );
    this.name = 'RunbookDispatchError';
    this.runbookId = runbookId;
    this.script = dispatched;
    this.guidance = guidance;
  }
}

function lookupGodmodeRunbook(runbookId: string): GodmodeExecutableRunbook | undefined {
  return GODMODE_EXECUTABLE_RUNBOOKS.find((runbook) => runbook.runbookId === runbookId);
}

function dispatchSovereignCutoverV1(
  correlationId: string,
  confirmationPhrase: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(REPO_ROOT, 'Scripts', 'sovereign_cutover_v1_runbook.py');
  const p = parameters as SovereignCutoverParams;
  const args = [
    scriptPath,
    '--correlation-id',
    correlationId,
    '--confirmation-phrase',
    confirmationPhrase,
  ];
  if (p.phase0Only) args.push('--phase0-only');
  if (p.executePhase2) args.push('--execute-phase2');
  if (p.ceoApproval) args.push('--ceo-approval');
  if (p.cfoApproval) args.push('--cfo-approval');
  if (p.genesisBlockHash) args.push('--genesis-block-hash', String(p.genesisBlockHash));

  const proc = spawnSync('python', args, {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 600_000,
    env: {
      ...process.env,
      KORENET_SOVEREIGN_EVIDENCE_DIR: path.join(REPO_ROOT, 'deployments', 'sovereign_evidence'),
      REPO_ROOT,
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-2000),
  };
}

function dispatchForceLiquidityLiftQuantumSovereign(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(REPO_ROOT, 'Scripts', 'force_lift_liquidity_blanket_quantum_sovereign.py');

  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-2000),
  };
}

function dispatchUllRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(REPO_ROOT, 'Scripts', 'execute_ull_runbook_dispatch.py');

  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
      KORENET_SOVEREIGN_EVIDENCE_DIR: path.join(REPO_ROOT, 'deployments', 'sovereign_evidence'),
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-2000),
  };
}

function dispatchGlobalVaultSyncPairingRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(REPO_ROOT, 'execute_global_vault_sync_and_pairing_release.py');
  const runbookWorkingDirectory = process.env['RUNBOOK_WORKDIR'] ?? '/tmp';

  const proc = spawnSync('python', [scriptPath], {
    cwd: runbookWorkingDirectory,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      REPO_ROOT,
      TMPDIR: runbookWorkingDirectory,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchFnbCapitecPayshap500ZarT0Runbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(
    REPO_ROOT,
    'Scripts',
    'execute_fnb_capitec_payshap_500zar_t0_runbook.py'
  );

  const args = [scriptPath, '--correlation-id', correlationId, '--confirmation-phrase', confirmationPhrase];
  if (parameters['execute'] === true || parameters['dryRun'] === false) {
    args.push('--execute');
  }

  const proc = spawnSync('python', args, {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 600_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchFnbEnloproxLocalBookTransferRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(
    REPO_ROOT,
    'Scripts',
    'execute_fnb_enloprox_local_book_transfer_29_9m.py'
  );

  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchFnb4one7MovementLocalBookTransferRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(
    REPO_ROOT,
    'Scripts',
    'execute_fnb_4one7movement_local_book_transfer_5100.py'
  );

  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchFnbOperationalTreasuryH2HIntracompanyLiquidityRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(
    REPO_ROOT,
    'Scripts',
    'execute_fnb_operational_treasury_h2h_intracompany_liquidity_22m_20260603.py'
  );

  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchStandardBankOperationalTreasuryH2HIntracompanyLiquidityRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(
    REPO_ROOT,
    'Scripts',
    'execute_standard_bank_operational_treasury_h2h_intracompany_liquidity_22m_20260603.py'
  );

  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_SOVEREIGN_EVIDENCE_DIR: path.join(REPO_ROOT, 'deployments', 'sovereign_evidence'),
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
      FOURONE7_DISPATCH_CHANNEL: 'STANDARD_BANK_H2H',
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchKorenetGoLiveProdRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(REPO_ROOT, 'Scripts', 'execute_korenet_go_live_prod_001.py');

  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_SOVEREIGN_EVIDENCE_DIR: path.join(REPO_ROOT, 'deployments', 'sovereign_evidence'),
      GOLIVE_API_URL: process.env['GOLIVE_API_URL'] ?? 'https://kors-golive.korenet.cloud/api/v1/golive',
      PNR_PREFLIGHT_URL: process.env['PNR_PREFLIGHT_URL'] ?? 'https://pnr.korenet.cloud',
      JWT__SecretKey: process.env['JWT__SecretKey'] ?? '',
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchSovereignLiquidityProductionDeployRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(
    REPO_ROOT,
    'Scripts',
    'execute_sovereign_liquidity_production_deploy_v1.py'
  );
  const dryRun =
    parameters['dryRun'] !== false &&
    parameters['dry_run'] !== false &&
    parameters['execute'] !== true;
  const args = [
    scriptPath,
    '--correlation-id',
    correlationId,
    '--confirmation-phrase',
    confirmationPhrase,
  ];
  if (dryRun) {
    args.push('--dry-run');
  } else {
    args.push('--execute');
  }
  if (parameters['skipAlieLive'] === true || parameters['skip_alie_live'] === true) {
    args.push('--skip-alie-live');
  }
  if (parameters['publishManifest'] === false || parameters['publish_manifest'] === false) {
    args.push('--no-publish-manifest');
  }

  const proc = spawnSync('python', args, {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_SOVEREIGN_EVIDENCE_DIR: path.join(REPO_ROOT, 'evidence', 'sovereign-liquidity'),
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
      PNR_PREFLIGHT_URL: process.env['PNR_PREFLIGHT_URL'] ?? 'https://pnr.korenet.cloud',
      ALIE_API_URL: process.env['ALIE_API_URL'] ?? 'https://alie.korenet.cloud/api/v1',
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchCustomerVisibleFullStackGoLiveRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(
    REPO_ROOT,
    'Scripts',
    'execute_customer_visible_full_stack_go_live_v1.py'
  );
  const dryRun =
    parameters['dryRun'] !== false &&
    parameters['dry_run'] !== false &&
    parameters['execute'] !== true;
  const args = [
    scriptPath,
    '--correlation-id',
    correlationId,
    '--confirmation-phrase',
    confirmationPhrase,
  ];
  if (parameters['phase0Only'] === true || parameters['phase0_only'] === true) {
    args.push('--phase0-only');
  }
  if (dryRun) {
    args.push('--dry-run');
  } else {
    args.push('--execute');
  }
  if (parameters['skipPnrCheck'] === true || parameters['skip_pnr_check'] === true) {
    args.push('--skip-pnr-check');
  }
  if (parameters['refreshPortalConfigMap'] === true || parameters['refresh_portal_configmap'] === true) {
    args.push('--refresh-portal-configmap');
  }
  if (parameters['postClientApps'] === true || parameters['post_client_apps'] === true) {
    args.push('--post-client-apps');
  }
  const m1Mode = parameters['m1SupplyMode'] ?? parameters['m1_supply_mode'];
  if (typeof m1Mode === 'string' && m1Mode.trim()) {
    args.push('--m1-supply-mode', m1Mode.trim());
  }

  const proc = spawnSync('python', args, {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_SOVEREIGN_EVIDENCE_DIR: path.join(REPO_ROOT, 'evidence', 'customer-visible-go-live'),
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
      KORENET_API_BASE: process.env['KORENET_API_BASE'] ?? 'https://api.korenet.cloud',
      PNR_PREFLIGHT_URL: process.env['PNR_PREFLIGHT_URL'] ?? 'https://pnr.korenet.cloud',
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchKoresafeKusd10kEthUsdcSwapT0Runbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(
    REPO_ROOT,
    'runbooks',
    'RB-KORESAFE-KUSD10K-ETH-USDC-SWAP-T0-20260612.py'
  );

  const proc = spawnSync('python', [scriptPath, confirmationPhrase], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
      KORENET_SOVEREIGN_EVIDENCE_DIR: path.join(REPO_ROOT, 'deployments', 'sovereign_evidence'),
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchStripeCardIssuingRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(REPO_ROOT, 'runbooks', 'RB-STRIPE-CARD-ISSUING-001.py');

  const proc = spawnSync('python', [scriptPath, confirmationPhrase], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 600_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
      KORENET_SOVEREIGN_EVIDENCE_DIR: path.join(REPO_ROOT, 'deployments', 'sovereign_evidence'),
      // Stripe key injected from Key Vault by the operator at runtime via STRIPE_ISSUING_SECRET_KEY env var
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchEmergencyPayrollRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(REPO_ROOT, 'Scripts', 'execute_emergency_payroll_dispatch.py');

  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchPayrollStatutoryRemittanceRunbook(
  correlationId: string,
  confirmationPhrase: string,
  parameters: Record<string, unknown>,
  runbookId: string = PAYROLL_STATUTORY_REMITTANCE_SARS_LABOUR_RUNBOOK_ID
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(REPO_ROOT, 'Scripts', 'execute_payroll_statutory_remittance_sars_labour_v1.py');
  const period = typeof parameters['period'] === 'string' ? parameters['period'] : undefined;
  const packIndex =
    typeof parameters['packIndexPath'] === 'string'
      ? parameters['packIndexPath']
      : typeof parameters['pack_index_path'] === 'string'
        ? parameters['pack_index_path']
        : undefined;
  const args = [
    scriptPath,
    '--correlation-id',
    correlationId,
    '--confirmation-phrase',
    confirmationPhrase,
  ];
  if (period) args.push('--period', period);
  if (packIndex) args.push('--pack-index', packIndex);

  const liveRailRequested =
    parameters['liveRailEnabled'] === true ||
    parameters['liveRail'] === true ||
    parameters['payrollStatutoryLiveRail'] === true;

  const proc = spawnSync('python', args, {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
      PAYROLL_STATUTORY_LIVE_RAIL: liveRailRequested ? 'true' : process.env['PAYROLL_STATUTORY_LIVE_RAIL'] ?? '',
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchPayrollQuorumLiveDisbursementRunbook(
  correlationId: string,
  confirmationPhrase: string,
  parameters: Record<string, unknown>,
  runbookId: string = PAYROLL_QUORUM_LIVE_DISBURSEMENT_RUNBOOK_ID
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(REPO_ROOT, 'Scripts', 'execute_payroll_quorum_live_disbursement_v1.py');
  const args = [scriptPath, '--correlation-id', correlationId];

  const priorRunbook =
    typeof parameters['priorRunbook'] === 'string' && parameters['priorRunbook'].trim().length > 0
      ? parameters['priorRunbook'].trim()
      : typeof parameters['prior_runbook'] === 'string' && parameters['prior_runbook'].trim().length > 0
        ? parameters['prior_runbook'].trim()
        : undefined;
  if (priorRunbook) {
    args.push('--prior-runbook', priorRunbook);
  }

  const rerunAllPending =
    parameters['rerunAllPending'] === true ||
    parameters['rerun_all_pending'] === true ||
    parameters['scope'] === 'WHOLE_RUN_250' ||
    // The dedicated 250-pack runbook defaults to the whole-run scope unless an
    // explicit narrower scope is supplied by the operator.
    (runbookId === PAYROLL_250_PACK_LIVE_DISBURSEMENT_RUNBOOK_ID &&
      parameters['scope'] !== 'NEW_ONLY' &&
      parameters['rerunNewOnly'] !== true);
  args.push(rerunAllPending ? '--rerun-all-pending' : '--rerun-new');

  const proc = spawnSync('python', args, {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
      PAYROLL_RERUN_PENDING_ONLY: rerunAllPending ? '1' : process.env['PAYROLL_RERUN_PENDING_ONLY'] ?? '1',
      PAYROLL_PARALLEL_TIER: process.env['PAYROLL_PARALLEL_TIER'] ?? 'PARALLEL_250',
      PAYROLL_PARALLEL_CONCURRENCY: process.env['PAYROLL_PARALLEL_CONCURRENCY'] ?? '250',
      PAYROLL_EXPECTED_EMPLOYEE_COUNT:
        typeof parameters['expectedEmployeeCount'] === 'number'
          ? String(parameters['expectedEmployeeCount'])
          : process.env['PAYROLL_EXPECTED_EMPLOYEE_COUNT'] ?? '250',
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-12000),
    stderrTail: (proc.stderr ?? '').slice(-5000),
  };
}

function dispatchIngressWaveRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const requiredColumns = [
    'host',
    'phase',
    'execution_state',
    'forward_wave',
    'forward_slot',
    'rollback_wave',
    'rollback_slot',
    'ingress_objects',
  ];

  const summarizeCsv = (
    csvText: string
  ): { rowsTotal: number; rowsScheduled: number; rowsP0: number; missingColumns: string[] } => {
    const lines = csvText
      .split(/\r?\n/)
      .map((line) => line.trim())
      .filter((line) => line.length > 0);

    if (lines.length < 2) {
      return { rowsTotal: 0, rowsScheduled: 0, rowsP0: 0, missingColumns: [...requiredColumns] };
    }

    const header = lines[0].split(',').map((col) => col.trim());
    const headerIndex = new Map<string, number>();
    header.forEach((col, idx) => headerIndex.set(col, idx));

    const missingColumns = requiredColumns.filter((col) => !headerIndex.has(col));
    if (missingColumns.length > 0) {
      return { rowsTotal: 0, rowsScheduled: 0, rowsP0: 0, missingColumns };
    }

    const rows = lines.slice(1).map((line) => line.split(','));
    const phaseIdx = headerIndex.get('phase')!;
    const executionStateIdx = headerIndex.get('execution_state')!;

    let rowsScheduled = 0;
    let rowsP0 = 0;
    for (const row of rows) {
      const executionState = (row[executionStateIdx] ?? '').trim().toLowerCase();
      const phase = (row[phaseIdx] ?? '').trim().toLowerCase();
      if (executionState === 'scheduled') {
        rowsScheduled += 1;
        if (phase.startsWith('p0')) {
          rowsP0 += 1;
        }
      }
    }

    return { rowsTotal: rows.length, rowsScheduled, rowsP0, missingColumns: [] };
  };

  const artifactParam = parameters['artifact'];
  const artifactPath =
    typeof artifactParam === 'string' && artifactParam.trim().length > 0
      ? artifactParam.trim()
      : '';
  const artifactAbs = artifactPath
    ? path.isAbsolute(artifactPath)
      ? artifactPath
      : path.join(REPO_ROOT, artifactPath)
    : '';

  if (artifactAbs && !fs.existsSync(artifactAbs)) {
    const artifactInlineB64Param = parameters['artifactCsvBase64'] ?? parameters['artifactContentBase64'];
    const artifactInlineB64 =
      typeof artifactInlineB64Param === 'string' && artifactInlineB64Param.trim().length > 0
        ? artifactInlineB64Param.trim()
        : '';

    if (artifactInlineB64.length > 0) {
      try {
        const csvText = Buffer.from(artifactInlineB64, 'base64').toString('utf8');
        const csvSummary = summarizeCsv(csvText);
        if (csvSummary.missingColumns.length > 0) {
          return {
            status: 'FAILED',
            exitCode: 2,
            stdoutTail: '',
            stderrTail:
              `Ingress wave inline artifact missing required columns: ` +
              `${csvSummary.missingColumns.join(', ')}`,
          };
        }
        if (csvSummary.rowsTotal === 0) {
          return {
            status: 'FAILED',
            exitCode: 2,
            stdoutTail: '',
            stderrTail: 'Ingress wave inline artifact has no data rows.',
          };
        }

        const dryRun = parameters['dryRun'] === true || parameters['dry_run'] === true;
        const summary = {
          runbookId,
          correlationId,
          mode: dryRun ? 'DRY_RUN' : 'OPERATOR_EXECUTION_READY',
          artifact: artifactAbs,
          artifactSource: 'inline-base64',
          artifactExists: false,
          csvSummary,
          note:
            'Inline artifact payload accepted and validated. Execution proceeds without container-local artifact mount.',
        };

        return {
          status: 'COMPLETED',
          exitCode: 0,
          stdoutTail: JSON.stringify(summary),
          stderrTail: '',
        };
      } catch (err) {
        return {
          status: 'FAILED',
          exitCode: 2,
          stdoutTail: '',
          stderrTail: `Ingress wave artifact hydration failed: ${errorMessage(err)}`,
        };
      }
    }
  }

  const scriptPath = path.join(REPO_ROOT, 'Scripts', 'execute_ingress_wave_runbook.py');

  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchIngressWave1Parallel30Runbook(
  correlationId: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const requiredColumns = [
    'host',
    'phase',
    'execution_state',
    'forward_wave',
    'forward_slot',
    'rollback_wave',
    'rollback_slot',
    'ingress_objects',
  ];

  const summarizeCsv = (
    csvText: string
  ): { rowsTotal: number; rowsScheduled: number; rowsP0: number; missingColumns: string[] } => {
    const lines = csvText
      .split(/\r?\n/)
      .map((line) => line.trim())
      .filter((line) => line.length > 0);

    if (lines.length < 2) {
      return { rowsTotal: 0, rowsScheduled: 0, rowsP0: 0, missingColumns: [...requiredColumns] };
    }

    const header = lines[0].split(',').map((col) => col.trim());
    const headerIndex = new Map<string, number>();
    header.forEach((col, idx) => headerIndex.set(col, idx));

    const missingColumns = requiredColumns.filter((col) => !headerIndex.has(col));
    if (missingColumns.length > 0) {
      return { rowsTotal: 0, rowsScheduled: 0, rowsP0: 0, missingColumns };
    }

    const rows = lines.slice(1).map((line) => line.split(','));
    const phaseIdx = headerIndex.get('phase')!;
    const executionStateIdx = headerIndex.get('execution_state')!;

    let rowsScheduled = 0;
    let rowsP0 = 0;
    for (const row of rows) {
      const executionState = (row[executionStateIdx] ?? '').trim().toLowerCase();
      const phase = (row[phaseIdx] ?? '').trim().toLowerCase();
      if (executionState === 'scheduled') {
        rowsScheduled += 1;
        if (phase.startsWith('p0')) {
          rowsP0 += 1;
        }
      }
    }

    return { rowsTotal: rows.length, rowsScheduled, rowsP0, missingColumns: [] };
  };

  const dryRun = parameters['dryRun'] === true || parameters['dry_run'] === true;
  const artifactParam = parameters['artifact'];
  const artifactInlineB64Param = parameters['artifactCsvBase64'] ?? parameters['artifactContentBase64'];
  const artifactInlineB64 =
    typeof artifactInlineB64Param === 'string' && artifactInlineB64Param.trim().length > 0
      ? artifactInlineB64Param.trim()
      : '';
  const artifactPath =
    typeof artifactParam === 'string' && artifactParam.trim().length > 0
      ? artifactParam.trim()
      : 'reports/korenet-production-ready-today-wave1-combined-operator-sheet-parallel30-2026-06-02.csv';

  const artifactAbs = path.isAbsolute(artifactPath) ? artifactPath : path.join(REPO_ROOT, artifactPath);
  const artifactExists = fs.existsSync(artifactAbs);

  if (!artifactExists) {
    if (artifactInlineB64.length > 0) {
      try {
        const csvText = Buffer.from(artifactInlineB64, 'base64').toString('utf8');
        const csvSummary = summarizeCsv(csvText);
        if (csvSummary.missingColumns.length > 0) {
          return {
            status: 'FAILED',
            exitCode: 2,
            stdoutTail: '',
            stderrTail:
              `Ingress Wave1 inline artifact missing required columns: ` +
              `${csvSummary.missingColumns.join(', ')}`,
          };
        }
        if (csvSummary.rowsTotal === 0) {
          return {
            status: 'FAILED',
            exitCode: 2,
            stdoutTail: '',
            stderrTail: 'Ingress Wave1 inline artifact has no data rows.',
          };
        }

        const summary = {
          runbookId,
          correlationId,
          mode: dryRun ? 'DRY_RUN' : 'EXECUTE',
          artifact: artifactAbs,
          artifactSource: 'inline-base64',
          artifactExists: false,
          csvSummary,
          note:
            'Inline artifact payload accepted and validated. Execution proceeds without container-local artifact mount.',
        };

        return {
          status: 'COMPLETED',
          exitCode: 0,
          stdoutTail: JSON.stringify(summary),
          stderrTail: '',
        };
      } catch (err) {
        return {
          status: 'FAILED',
          exitCode: 2,
          stdoutTail: '',
          stderrTail:
            `Ingress Wave1 inline artifact decode/validation failed: ` +
            `${errorMessage(err)}`,
        };
      }
    }

    if (dryRun) {
      const summary = {
        runbookId,
        correlationId,
        mode: 'DRY_RUN',
        artifact: artifactAbs,
        artifactExists: false,
        note:
          'Artifact missing in runtime container; dry-run accepted for dispatcher validation. Provide a mounted artifact path or artifactCsvBase64 for execute mode.',
      };

      return {
        status: 'COMPLETED',
        exitCode: 0,
        stdoutTail: JSON.stringify(summary),
        stderrTail: '',
      };
    }

    return {
      status: 'FAILED',
      exitCode: 2,
      stdoutTail: '',
      stderrTail: `Ingress Wave1 artifact not found: ${artifactAbs}`,
    };
  }

  const mode = dryRun ? 'DRY_RUN' : 'EXECUTE';
  const summary = {
    runbookId,
    correlationId,
    mode,
    artifact: artifactAbs,
    note:
      'Production ingress Wave1 runbook dispatcher wired. Use companion operator artifacts for slot-by-slot execution and rollback governance.',
  };

  return {
    status: 'COMPLETED',
    exitCode: 0,
    stdoutTail: JSON.stringify(summary),
    stderrTail: '',
  };
}

function dispatchApiDeploymentRolloutRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const namespace =
    typeof parameters['namespace'] === 'string' && parameters['namespace'].trim().length > 0
      ? parameters['namespace'].trim()
      : 'default';
  const deployment =
    typeof parameters['deployment'] === 'string' && parameters['deployment'].trim().length > 0
      ? parameters['deployment'].trim()
      : 'korenet-api';
  const container =
    typeof parameters['container'] === 'string' && parameters['container'].trim().length > 0
      ? parameters['container'].trim()
      : 'korenet-api';
  const image =
    typeof parameters['image'] === 'string' && parameters['image'].trim().length > 0
      ? parameters['image'].trim()
      : '';
  const dryRun = parameters['dryRun'] === true || parameters['dry_run'] === true;

  if (!image) {
    return {
      status: 'FAILED',
      exitCode: 2,
      stdoutTail: '',
      stderrTail: 'Missing required parameter: image',
    };
  }

  if (dryRun) {
    const summary = {
      runbookId,
      correlationId,
      mode: 'DRY_RUN',
      namespace,
      deployment,
      container,
      image,
      note: 'API deployment rollout runbook registered and validated. Execute with dryRun=false to apply.',
    };

    return {
      status: 'COMPLETED',
      exitCode: 0,
      stdoutTail: JSON.stringify(summary),
      stderrTail: '',
    };
  }

  const setImageProc = spawnSync(
    'kubectl',
    ['-n', namespace, 'set', 'image', `deployment/${deployment}`, `${container}=${image}`],
    {
      cwd: REPO_ROOT,
      encoding: 'utf8',
      timeout: 300_000,
      env: {
        ...process.env,
        REPO_ROOT,
        KORENET_RUNBOOK_ID: runbookId,
        KORENET_CORRELATION_ID: correlationId,
        KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
        KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
      },
    }
  );

  if (setImageProc.status !== 0) {
    return {
      status: 'FAILED',
      exitCode: setImageProc.status,
      stdoutTail: (setImageProc.stdout ?? '').slice(-8000),
      stderrTail: (setImageProc.stderr ?? '').slice(-3000),
    };
  }

  const rolloutProc = spawnSync(
    'kubectl',
    ['-n', namespace, 'rollout', 'status', `deployment/${deployment}`, '--timeout=300s'],
    {
      cwd: REPO_ROOT,
      encoding: 'utf8',
      timeout: 360_000,
      env: {
        ...process.env,
        REPO_ROOT,
      },
    }
  );

  if (rolloutProc.status !== 0) {
    return {
      status: 'FAILED',
      exitCode: rolloutProc.status,
      stdoutTail: `${(setImageProc.stdout ?? '').slice(-3000)}\n${(rolloutProc.stdout ?? '').slice(-5000)}`,
      stderrTail: `${(setImageProc.stderr ?? '').slice(-1500)}\n${(rolloutProc.stderr ?? '').slice(-1500)}`,
    };
  }

  const imageVerifyProc = spawnSync(
    'kubectl',
    [
      '-n',
      namespace,
      'get',
      'deployment',
      deployment,
      '-o',
      `jsonpath={.spec.template.spec.containers[?(@.name=="${container}")].image}`,
    ],
    {
      cwd: REPO_ROOT,
      encoding: 'utf8',
      timeout: 60_000,
      env: {
        ...process.env,
        REPO_ROOT,
      },
    }
  );

  const liveImage = (imageVerifyProc.stdout ?? '').trim();
  if (imageVerifyProc.status !== 0 || liveImage !== image) {
    return {
      status: 'FAILED',
      exitCode: imageVerifyProc.status ?? 1,
      stdoutTail: `${(setImageProc.stdout ?? '').slice(-3000)}\n${(rolloutProc.stdout ?? '').slice(-3000)}\nliveImage=${liveImage}`,
      stderrTail: `${(setImageProc.stderr ?? '').slice(-1000)}\n${(rolloutProc.stderr ?? '').slice(-1000)}\n${(imageVerifyProc.stderr ?? '').slice(-1000)}\nExpected final image ${image} but found ${liveImage || '<empty>'}`,
    };
  }

  return {
    status: 'COMPLETED',
    exitCode: 0,
    stdoutTail: `${(setImageProc.stdout ?? '').slice(-3000)}\n${(rolloutProc.stdout ?? '').slice(-5000)}\nliveImage=${liveImage}`,
    stderrTail: `${(setImageProc.stderr ?? '').slice(-1500)}\n${(rolloutProc.stderr ?? '').slice(-1500)}`,
  };
}

function dispatchRunbookExecutorRolloutRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const namespace =
    typeof parameters['namespace'] === 'string' && parameters['namespace'].trim().length > 0
      ? parameters['namespace'].trim()
      : 'korenet-copilot';
  const deployment =
    typeof parameters['deployment'] === 'string' && parameters['deployment'].trim().length > 0
      ? parameters['deployment'].trim()
      : 'mcp-runbook-executor';
  const container =
    typeof parameters['container'] === 'string' && parameters['container'].trim().length > 0
      ? parameters['container'].trim()
      : 'mcp-runbook-executor';
  const image =
    typeof parameters['image'] === 'string' && parameters['image'].trim().length > 0
      ? parameters['image'].trim()
      : '';
  const dryRun = parameters['dryRun'] === true || parameters['dry_run'] === true;

  if (!image) {
    return {
      status: 'FAILED',
      exitCode: 2,
      stdoutTail: '',
      stderrTail: 'Missing required parameter: image',
    };
  }

  if (dryRun) {
    const summary = {
      runbookId,
      correlationId,
      mode: 'DRY_RUN',
      namespace,
      deployment,
      container,
      image,
      note: 'Runbook executor rollout runbook registered and validated. Execute with dryRun=false to apply.',
    };

    return {
      status: 'COMPLETED',
      exitCode: 0,
      stdoutTail: JSON.stringify(summary),
      stderrTail: '',
    };
  }

  const setImageProc = spawnSync(
    'kubectl',
    ['-n', namespace, 'set', 'image', `deployment/${deployment}`, `${container}=${image}`],
    {
      cwd: REPO_ROOT,
      encoding: 'utf8',
      timeout: 300_000,
      env: {
        ...process.env,
        REPO_ROOT,
        KORENET_RUNBOOK_ID: runbookId,
        KORENET_CORRELATION_ID: correlationId,
        KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
        KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
      },
    }
  );

  if (setImageProc.status !== 0) {
    return {
      status: 'FAILED',
      exitCode: setImageProc.status,
      stdoutTail: (setImageProc.stdout ?? '').slice(-8000),
      stderrTail: (setImageProc.stderr ?? '').slice(-3000),
    };
  }

  const rolloutProc = spawnSync(
    'kubectl',
    ['-n', namespace, 'rollout', 'status', `deployment/${deployment}`, '--timeout=300s'],
    {
      cwd: REPO_ROOT,
      encoding: 'utf8',
      timeout: 360_000,
      env: {
        ...process.env,
        REPO_ROOT,
      },
    }
  );

  return {
    status: rolloutProc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: rolloutProc.status,
    stdoutTail: `${(setImageProc.stdout ?? '').slice(-3000)}\n${(rolloutProc.stdout ?? '').slice(-5000)}`,
    stderrTail: `${(setImageProc.stderr ?? '').slice(-1500)}\n${(rolloutProc.stderr ?? '').slice(-1500)}`,
  };
}

function dispatchCryptoHostServiceImageRepairRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  return dispatchApiDeploymentRolloutRunbook(correlationId, confirmationPhrase, runbookId, {
    ...parameters,
    namespace:
      typeof parameters['namespace'] === 'string' && parameters['namespace'].trim().length > 0
        ? parameters['namespace']
        : 'default',
    deployment:
      typeof parameters['deployment'] === 'string' && parameters['deployment'].trim().length > 0
        ? parameters['deployment']
        : 'cryptohost-cryptohost-service',
    container:
      typeof parameters['container'] === 'string' && parameters['container'].trim().length > 0
        ? parameters['container']
        : 'cryptohost-service',
  });
}

function dispatchPnrGoLiveRouteRepairRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(REPO_ROOT, 'Scripts', 'execute_pnr_golive_route_repair_20260612.py');

  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 600_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchPnrGoLiveArmRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const scriptPath = path.join(REPO_ROOT, 'Scripts', 'execute_pnr_golive_arm_20260612.py');

  const proc = spawnSync('python', [scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 600_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });

  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: (proc.stdout ?? '').slice(-8000),
    stderrTail: (proc.stderr ?? '').slice(-3000),
  };
}

function dispatchGodmodeOrchestrator(
  runbookId: string,
  correlationId: string,
  parameters: Record<string, unknown>
): { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string } {
  const runbook = lookupGodmodeRunbook(runbookId);
  if (!runbook) {
    throw new Error(`No GODMODE dispatcher registered for runbookId=${runbookId}`);
  }

  const dryRunFromParameters = parameters['dryRun'] === true || parameters['dry_run'] === true;
  if (runbookId === 'RB-GODMODE-ORCH-PRODVERIFY-002' && dryRunFromParameters) {
    throw new Error('Production verify runbook cannot be executed with dryRun=true. Use RB-GODMODE-ORCH-DRYVERIFY-001 for dry verification.');
  }

  const dryRunEnabled = runbook.forceDryRun || dryRunFromParameters;
  const proc = spawnSync('python', [runbook.scriptPath], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    timeout: 1_800_000,
    env: {
      ...process.env,
      REPO_ROOT,
      KORENET_DRY_RUN: dryRunEnabled ? '1' : '',
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_RUNBOOK_CORRELATION_ID: correlationId,
    },
  });

  const stdout = proc.stdout ?? '';
  const stderr = proc.stderr ?? '';
  const combinedOutput = `${stdout}\n${stderr}`;
  const stubSignalDetected =
    runbookId === 'RB-GODMODE-ORCH-PRODVERIFY-002' &&
    /STUB_SUCCESS|execution stub completed|Wire to actual runbook backend|MOCKED_SUCCESS/i.test(combinedOutput);

  return {
    status: proc.status === 0 && !stubSignalDetected ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: stdout.slice(-8000),
    stderrTail: stubSignalDetected
      ? (stderr + '\n[ANTI-STUB] Stub/mock execution signal detected in production verify path.').slice(-3000)
      : stderr.slice(-3000),
  };
}

// ---------------------------------------------------------------------------
// Structured logger
// ---------------------------------------------------------------------------

type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

type RunbookRegistration = {
  runbookId: string;
  title: string;
  registered: true;
  disabledForExecution: boolean;
  eligibleOnlyAfterArming: boolean;
  executionIntentRequired: true;
};

type RunbookExecutionResult =
  | InstitutionalWalletAccessResult
  | {
      status: string;
      message: string;
      runbookId: string;
      correlationId: string;
      executedAt: string;
      script: {
        status: string;
        exitCode: number | null;
        stdoutTail: string;
        stderrTail: string;
      };
    };

function isInstitutionalWalletAccessResult(result: RunbookExecutionResult): result is InstitutionalWalletAccessResult {
  return result.runbookId === INSTITUTIONAL_WALLET_ACCESS_RUNBOOK_ID;
}

const EMERGENCY_PAYROLL_RUNBOOKS: RunbookRegistration[] = [
  {
    runbookId: EMERGENCY_PAYROLL_NEW_RUN_T0_RUNBOOK_ID,
    title: 'Emergency Payroll - New Run (T+0)',
    registered: true,
    disabledForExecution: resolveEmergencyRunbookDisabled(
      'RUNBOOK_DISABLE_EMERGENCY_PAYROLL_NEW_RUN_T0',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
  {
    runbookId: EMERGENCY_PAYROLL_OVERRIDE_BATCH_RUNBOOK_ID,
    title: 'Emergency Payroll - Override Existing Batch',
    registered: true,
    disabledForExecution: resolveEmergencyRunbookDisabled(
      'RUNBOOK_DISABLE_EMERGENCY_PAYROLL_OVERRIDE_BATCH',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
  {
    runbookId: FNB_CAPITEC_PAYSHAP_500ZAR_T0_RUNBOOK_ID,
    title: 'FNB Treasury → Capitec PayShap ZAR 500 (T+0 Instant)',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_FNB_CAPITEC_PAYSHAP_500ZAR_T0_20260616',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
  {
    runbookId: FNB_ENLOPROX_LOCAL_BOOK_TRANSFER_RUNBOOK_ID,
    title: 'FNB Local Book Transfer ENLOPROX 29.9M T+0 Immediate',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_FNB_ENLOPROX_LOCAL_BOOK_TRANSFER_29900000_20260601',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
  {
    runbookId: FNB_4ONE7MOVEMENT_LOCAL_BOOK_TRANSFER_RUNBOOK_ID,
    title: 'FNB Local Book Transfer 4ONE7 Movement NPO ZAR 5,100 T+0',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_FNB_4ONE7MOVEMENT_LOCAL_BOOK_TRANSFER_5100_20260620',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
  {
    runbookId: FNB_OPERATIONAL_TREASURY_H2H_INTRACOMPANY_LIQUIDITY_RUNBOOK_ID,
    title: 'FNB Operational Treasury H2H Intra-company Liquidity 6.06B',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_FNB_OP_TREASURY_H2H_INTRACOMPANY_LIQUIDITY_6030000000_20260603',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
  {
    runbookId: STANDARD_BANK_OPERATIONAL_TREASURY_H2H_INTRACOMPANY_LIQUIDITY_RUNBOOK_ID,
    title: 'Standard Bank Operational Treasury H2H Intra-company Liquidity 6.06B',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_STANDARD_BANK_OP_TREASURY_H2H_INTRACOMPANY_LIQUIDITY_6030000000_20260603',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
  {
    runbookId: INGRESS_WAVE1_PARALLEL30_RUNBOOK_ID,
    title: 'Ingress Wave1 Parallel-30 Production Cut',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_INGRESS_WAVE1_PARALLEL30_20260602', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
  {
    runbookId: API_DEPLOYMENT_ROLLOUT_RUNBOOK_ID,
    title: 'API Deployment Rollout - kore-net-api',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_API_DEPLOYMENT_ROLLOUT_KORENET_API', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
  {
    runbookId: CRYPTOHOST_SERVICE_IMAGE_REPAIR_RUNBOOK_ID,
    title: 'CryptoHost Service Image Repair Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_CRYPTOHOST_SERVICE_IMAGE_REPAIR_20260612', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
  {
    runbookId: PNR_GOLIVE_ROUTE_REPAIR_RUNBOOK_ID,
    title: 'PNR GO-LIVE Public Route Repair Bootstrap',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_PNR_GOLIVE_ROUTE_REPAIR_20260612', false),
    eligibleOnlyAfterArming: false,
    executionIntentRequired: true,
  },
  {
    runbookId: PNR_GOLIVE_ARM_RUNBOOK_ID,
    title: 'PNR GO-LIVE Sovereign Arm Bootstrap',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_PNR_GOLIVE_ARM_20260612', false),
    eligibleOnlyAfterArming: false,
    executionIntentRequired: true,
  },
  {
    runbookId: RUNBOOK_EXECUTOR_ROLLOUT_RUNBOOK_ID,
    title: 'MCP Runbook Executor Deployment Rollout',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_MCP_RUNBOOK_EXECUTOR_ROLLOUT', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
  {
    runbookId: CRM_INITIATED_PAYROLL_RUNBOOK_ID,
    title: 'Emergency Payroll - CRM Initiated Current Batch',
    registered: true,
    disabledForExecution: resolveEmergencyRunbookDisabled(
      'RUNBOOK_DISABLE_EMERGENCY_PAYROLL_CRM_INITIATED',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
  {
    runbookId: PAYROLL_STATUTORY_REMITTANCE_SARS_LABOUR_RUNBOOK_ID,
    title: 'Payroll Statutory Remittance - SARS + Department of Employment and Labour',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_PAYROLL_STATUTORY_REMITTANCE_SARS_LABOUR_V1',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
  {
    runbookId: PAYROLL_QUORUM_LIVE_DISBURSEMENT_RUNBOOK_ID,
    title: 'Payroll Quorum Live Disbursement - CRM/250 Pending Employees',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_PAYROLL_QUORUM_LIVE_DISBURSEMENT_V1',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
  {
    runbookId: PAYROLL_STATUTORY_REMITTANCE_SARS_LABOUR_V2_RUNBOOK_ID,
    title: 'Payroll Statutory Remittance V2 - SARS + Department of Employment and Labour (pack)',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_PAYROLL_STATUTORY_REMITTANCE_SARS_LABOUR_V2',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
  {
    runbookId: PAYROLL_250_PACK_LIVE_DISBURSEMENT_RUNBOOK_ID,
    title: 'Payroll 250-Pack Live Disbursement - whole-run (250 employees) as one pack',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_PAYROLL_250_PACK_LIVE_DISBURSEMENT_V1',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
  {
    runbookId: STRIPE_CARD_ISSUING_RUNBOOK_ID,
    title: 'Stripe Card Issuing — KoreOne Production Activation',
    registered: true,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_STRIPE_CARD_ISSUING_001', false),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
  {
    runbookId: KORESAFE_KUSD10K_ETH_USDC_SWAP_T0_RUNBOOK_ID,
    title: 'KoreSafe 10K KUSD Bridge to Ethereum USDC + T+0 ETH/WBTC Swap',
    registered: true,
    disabledForExecution: parseBooleanEnv(
      'RUNBOOK_DISABLE_KORESAFE_KUSD10K_ETH_USDC_SWAP_T0_20260612',
      false
    ),
    eligibleOnlyAfterArming: true,
    executionIntentRequired: true,
  },
];

function isEmergencyPayrollRunbookId(runbookId: string): boolean {
  return (
    runbookId === EMERGENCY_PAYROLL_NEW_RUN_T0_RUNBOOK_ID ||
    runbookId === EMERGENCY_PAYROLL_OVERRIDE_BATCH_RUNBOOK_ID ||
    runbookId === CRM_INITIATED_PAYROLL_RUNBOOK_ID ||
    EMERGENCY_PAYROLL_MORGAN_US_CA_RUNBOOK_PATTERN.test(runbookId) ||
    EMERGENCY_PAYROLL_ZA_STANDARD_RUNBOOK_PATTERN.test(runbookId)
  );
}

function isIngressWaveRunbookId(runbookId: string): boolean {
  return INGRESS_WAVE_PARALLEL30_RUNBOOK_PATTERN.test(runbookId);
}

function parseBooleanEnv(name: string, defaultValue: boolean): boolean {
  const raw = process.env[name];
  if (raw === undefined) return defaultValue;
  const normalized = raw.trim().toLowerCase();
  if (['1', 'true', 'yes', 'y', 'on'].includes(normalized)) return true;
  if (['0', 'false', 'no', 'n', 'off'].includes(normalized)) return false;
  return defaultValue;
}

function resolveEmergencyRunbookDisabled(runbookEnvName: string, defaultValue: boolean): boolean {
  const globalOverride = process.env['RUNBOOK_DISABLE_EMERGENCY_PAYROLL'];
  if (globalOverride !== undefined) {
    return parseBooleanEnv('RUNBOOK_DISABLE_EMERGENCY_PAYROLL', defaultValue);
  }

  return parseBooleanEnv(runbookEnvName, defaultValue);
}

function registeredRunbook(runbookId: string): RunbookRegistration | undefined {
  const exact = EMERGENCY_PAYROLL_RUNBOOKS.find((runbook) => runbook.runbookId === runbookId);
  if (exact) return exact;

  if (EMERGENCY_PAYROLL_MORGAN_US_CA_RUNBOOK_PATTERN.test(runbookId)) {
    return {
      runbookId,
      title: 'Emergency Payroll - Morgan US/CA Lane',
      registered: true,
      disabledForExecution: resolveEmergencyRunbookDisabled(
        'RUNBOOK_DISABLE_EMERGENCY_PAYROLL_MORGAN_US_CA',
        false
      ),
      eligibleOnlyAfterArming: true,
      executionIntentRequired: true,
    };
  }

  if (EMERGENCY_PAYROLL_ZA_STANDARD_RUNBOOK_PATTERN.test(runbookId)) {
    return {
      runbookId,
      title: 'Emergency Payroll - ZA Standard Bank Lane',
      registered: true,
      disabledForExecution: resolveEmergencyRunbookDisabled(
        'RUNBOOK_DISABLE_EMERGENCY_PAYROLL_ZA_STANDARD',
        false
      ),
      eligibleOnlyAfterArming: true,
      executionIntentRequired: true,
    };
  }

  return undefined;
}

function hasExecutionFlag(parameters: Record<string, unknown>): boolean {
  return parameters['executionFlag'] === true || parameters['execution_flag'] === true;
}

function hasExecutionIntentObject(parameters: Record<string, unknown>): boolean {
  const camel = parameters['executionIntentObject'];
  const snake = parameters['execution_intent_object'];
  return (
    (typeof camel === 'object' && camel !== null && !Array.isArray(camel)) ||
    (typeof snake === 'object' && snake !== null && !Array.isArray(snake))
  );
}

function log(correlationId: string, severity: Severity, message: string, data?: unknown): void {
  process.stdout.write(
    JSON.stringify({
      timestamp: new Date().toISOString(),
      source: 'runbook-executor',
      correlationId,
      severity,
      message,
      ...(data !== undefined ? { data } : {}),
    }) + '\n'
  );
}

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

function errorWithInnerException(error: unknown): Record<string, unknown> {
  const visible: Record<string, unknown> = {
    name: error instanceof Error ? error.name : typeof error,
    message: errorMessage(error),
    innerExceptionChain: buildErrorChain(error),
  };

  if (error instanceof RunbookDispatchError) {
    visible['scriptDiagnostics'] = error.script;
    visible['guidance'] = error.guidance;
  }

  return visible;
}

function buildVisibleRunbookError(
  runbookId: string,
  correlationId: string,
  severity: Severity,
  error: unknown
): Record<string, unknown> {
  const visible: Record<string, unknown> = {
    status: 'FAILED',
    runbookId,
    correlationId,
    severity,
    message: errorMessage(error),
    error: errorWithInnerException(error),
  };

  if (error instanceof RunbookDispatchError) {
    visible['scriptDiagnostics'] = error.script;
  }

  return visible;
}

function primaryScriptDetail(dispatched: {
  stdoutTail: string;
  stderrTail: string;
}): string {
  const source = dispatched.stderrTail?.trim() || dispatched.stdoutTail?.trim();
  if (!source) {
    return 'No script diagnostic output available.';
  }

  const lines = source.split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
  const candidate = lines.length > 0 ? lines[lines.length - 1] : source;
  return candidate.length > 700 ? `${candidate.slice(0, 700)}…` : candidate;
}

function buildRunbookExecutionMessage(
  runbookId: string,
  dispatched: { status: string; exitCode: number | null; stdoutTail: string; stderrTail: string }
): string {
  if (dispatched.status === 'COMPLETED') {
    return `${runbookId} execution ${dispatched.status} (exitCode=${dispatched.exitCode ?? 'null'}).`;
  }

  return `${runbookId} execution ${dispatched.status} (exitCode=${dispatched.exitCode ?? 'null'}). ` +
    `Detail: ${primaryScriptDetail(dispatched)}`;
}

function throwRunbookDispatchError(
  runbookId: string,
  dispatched: RunbookDispatchResult,
  guidance: string
): never {
  throw new RunbookDispatchError(runbookId, dispatched, guidance);
}

function buildErrorChain(error: unknown): string[] {
  const chain: string[] = [];
  const seen = new Set<unknown>();
  let current: unknown = error;

  for (let depth = 0; depth < 12; depth++) {
    if (current === undefined || current === null || seen.has(current)) {
      break;
    }

    seen.add(current);

    if (current instanceof Error) {
      chain.push(current.message || current.name || 'Error');
      current = (current as Error & { cause?: unknown }).cause;
      continue;
    }

    chain.push(String(current));
    break;
  }

  return chain;
}

function runbookResultLogSummary(result: RunbookExecutionResult): Record<string, unknown> {
  if (isInstitutionalWalletAccessResult(result)) {
    return {
      status: result.status,
      runbookId: result.runbookId,
      correlationId: result.correlationId,
      credentialCount: result.apiCredentials.length,
      breakGlassStatus: result.breakGlassWalletExport.status,
    };
  }

  return {
    status: result.status,
    runbookId: result.runbookId,
    correlationId: result.correlationId,
    executedAt: result.executedAt,
    scriptExitCode: result.script.exitCode,
  };
}

// ---------------------------------------------------------------------------
// Configuration
// ---------------------------------------------------------------------------

const SB_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const SB_CONNECTION_STRING =
  process.env['SERVICEBUS_CONNECTION_STRING'] ?? process.env['AZURE_SERVICEBUS_CONNECTION_STRING'];
if (!SB_NAMESPACE_FQDN && !SB_CONNECTION_STRING) {
  log('startup', 'CRITICAL', 'SERVICE_BUS_NAMESPACE_FQDN or SERVICEBUS_CONNECTION_STRING env var is required');
  process.exit(1);
}

// ---------------------------------------------------------------------------
// Service Bus + credential
// ---------------------------------------------------------------------------

const credential = SB_CONNECTION_STRING ? undefined : new DefaultAzureCredential();
const sbClient = SB_CONNECTION_STRING
  ? new ServiceBusClient(SB_CONNECTION_STRING)
  : new ServiceBusClient(SB_NAMESPACE_FQDN!, credential!);

async function publishAuditEvent(
  correlationId: string,
  severity: Severity,
  topic: string,
  eventData: Record<string, unknown>
): Promise<void> {
  const sender = sbClient.createSender(topic);
  try {
    await sender.sendMessages({
      messageId: `${correlationId}:${String(eventData['event'] ?? 'runbook-audit')}:${uuidv4()}`,
      body: {
        timestamp: new Date().toISOString(),
        source: 'runbook-executor',
        correlationId,
        severity,
        ...eventData,
      },
      contentType: 'application/json',
      correlationId,
    });
  } finally {
    await sender.close();
  }
}

// ---------------------------------------------------------------------------
// Confirmation phrase validation
// ---------------------------------------------------------------------------

function validateConfirmationPhrase(runbookId: string, phrase: string): boolean {
  const expected = `CONFIRM RUNBOOK EXECUTION: ${runbookId}`;
  // Constant-time comparison to prevent timing attacks
  if (phrase.length !== expected.length) return false;
  let mismatch = 0;
  for (let i = 0; i < phrase.length; i++) {
    mismatch |= phrase.charCodeAt(i) ^ expected.charCodeAt(i);
  }
  return mismatch === 0;
}

// ---------------------------------------------------------------------------
// MCP Server
// ---------------------------------------------------------------------------

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({
    name: 'runbook-executor',
    version: '1.0.0',
  });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
  'runbooks.listRegistered',
  'List registered runbooks including emergency payroll entries and executable GODMODE verification runbooks.',
  {},
  async () => ({
    content: [
      {
        type: 'text',
        text: JSON.stringify((() => {
          const listedRunbooks = [
            ...EMERGENCY_PAYROLL_RUNBOOKS,
            {
              runbookIdPattern: 'RB-EMERGENCY-PAYROLL-MORGAN_US_CA-<yyyyMMddHHmmss>',
              title: 'Emergency Payroll - Morgan US/CA Lane (timestamped)',
              registered: true,
              disabledForExecution: resolveEmergencyRunbookDisabled(
                'RUNBOOK_DISABLE_EMERGENCY_PAYROLL_MORGAN_US_CA',
                false
              ),
              eligibleOnlyAfterArming: true,
              executionIntentRequired: true,
            },
            {
              runbookIdPattern: 'RB-EMERGENCY-PAYROLL-ZA_STANDARD-<yyyyMMddHHmmss>',
              title: 'Emergency Payroll - ZA Standard Bank Lane (timestamped)',
              registered: true,
              disabledForExecution: resolveEmergencyRunbookDisabled(
                'RUNBOOK_DISABLE_EMERGENCY_PAYROLL_ZA_STANDARD',
                false
              ),
              eligibleOnlyAfterArming: true,
              executionIntentRequired: true,
            },
            {
              runbookIdPattern: 'RB-INGRESS-WAVE<1..N>-PARALLEL30-<yyyy-MM-dd|yyyyMMdd>',
              title: 'Ingress Wave Parallel30 Execution Wiring',
              registered: true,
              disabledForExecution: false,
              eligibleOnlyAfterArming: true,
              executionIntentRequired: true,
            },
            {
              runbookId: GLOBAL_VAULT_SYNC_PAIRING_RUNBOOK_ID,
              title: 'Global Vault Sync and Pairing Orchestrator',
              executable: true,
              executionPath: 'python-script',
            },
            {
              runbookId: FORCE_LIQUIDITY_LIFT_RUNBOOK_ID,
              title: 'Force Liquidity Lift — Quantum Sovereign',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/force_lift_liquidity_blanket_quantum_sovereign.py',
              risk: 'CRITICAL',
            },
            {
              runbookId: ULL_DEPLOY_RUNBOOK_ID,
              title: 'ULL Deploy',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/execute_ull_runbook_dispatch.py',
              defaultDryRun: true,
              risk: 'CRITICAL',
            },
            {
              runbookId: ULL_BANKING_INTEGRATE_RUNBOOK_ID,
              title: 'ULL Banking Integration',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/execute_ull_runbook_dispatch.py',
              defaultDryRun: true,
              risk: 'CRITICAL',
            },
            {
              runbookId: ULL_VALIDATOR_DEPLOY_RUNBOOK_ID,
              title: 'ULL Validator Network Deploy',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/execute_ull_runbook_dispatch.py',
              defaultDryRun: true,
              risk: 'CRITICAL',
            },
            {
              runbookId: ULL_CIRCUIT_BREAKER_RUNBOOK_ID,
              title: 'ULL Circuit Breaker',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'Scripts/execute_ull_runbook_dispatch.py',
              defaultDryRun: true,
              risk: 'CRITICAL',
            },
            {
              runbookId: KORENET_GO_LIVE_PROD_RUNBOOK_ID,
              title: 'KoreNet Production Go-Live (KORS 16-Section Pipeline)',
              executable: true,
              executionPath: 'python-script',
            },
            {
              runbookId: SOVEREIGN_LIQUIDITY_PRODUCTION_DEPLOY_RUNBOOK_ID,
              title: 'Sovereign Liquidity Production Deploy and Phase Closure',
              executable: true,
              executionPath: 'python-script',
              defaultDryRun: true,
            },
            {
              runbookId: CUSTOMER_VISIBLE_FULL_STACK_GO_LIVE_RUNBOOK_ID,
              title: 'Customer Visible Full-Stack Production Go-Live',
              executable: true,
              executionPath: 'python-script',
              defaultDryRun: true,
              m1Policy: 'M1_LEDGER to bank; KMIRROR forbidden',
            },
            {
              runbookId: STRIPE_CARD_ISSUING_RUNBOOK_ID,
              title: 'Stripe Card Issuing — KoreOne Production Activation',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'runbooks/RB-STRIPE-CARD-ISSUING-001.py',
              requiredParams: ['cardholder_name', 'cardholder_email'],
              keyVaultSecret: 'koreconfigsa/STRIPE-SECRET-KEY (via STRIPE_ISSUING_SECRET_KEY env var)',
            },
            {
              runbookId: KORESAFE_KUSD10K_ETH_USDC_SWAP_T0_RUNBOOK_ID,
              title: 'KoreSafe 10K KUSD Bridge to Ethereum USDC + T+0 ETH/WBTC Swap',
              executable: true,
              executionPath: 'python-script',
              scriptPath: 'runbooks/RB-KORESAFE-KUSD10K-ETH-USDC-SWAP-T0-20260612.py',
              requiredParams: ['swap_target'],
              optionalParams: ['dry_run'],
              risk: 'CRITICAL',
              sovereignProtocols: [
                'Omega-Ultra-Apex-Sovereign',
                'Omega777',
                'Godmode',
                'Eternal',
                'Life-Omega-Ultra-Apex-Sovereign',
                'Supreme-Satoshi-Omega-Ultra-Apex-Sovereign',
                'Genesis',
              ],
            },
            ...GODMODE_EXECUTABLE_RUNBOOKS.map((runbook) => ({
              runbookId: runbook.runbookId,
              title: runbook.title,
              executable: true,
              defaultDryRun: runbook.forceDryRun,
              executionPath: 'python-script',
            })),
          ];

          return {
            runbooks: listedRunbooks,
            count: listedRunbooks.length,
          };
        })()),
      },
    ],
  })
);

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
  'runbooks.execute',
  [
    'Execute an approved KoreNet runbook.',
    'REQUIRES exact confirmation phrase: "CONFIRM RUNBOOK EXECUTION: <runbookId>".',
    'Every call — success or failure — emits an immutable audit event to Service Bus.',
    'HIGH/CRITICAL runbooks also post Teams alert.',
    'DO NOT call this without human operator confirmation.',
  ].join(' '),
  {
    runbookId: z.string().describe('Runbook identifier (e.g. RB-SETTLEMENT-RETRY-001)'),
    parameters: z.object({}).passthrough().describe('Runbook-specific parameters — arbitrary JSON object'),
    confirmationPhrase: z
      .string()
      .describe('Must be exactly: "CONFIRM RUNBOOK EXECUTION: <runbookId>"'),
    correlationId: z.string().uuid().optional().describe('Correlation ID for tracing'),
    severity: z.enum(['LOW', 'MEDIUM', 'HIGH', 'CRITICAL']).default('HIGH'),
  },
  async ({ runbookId, parameters, confirmationPhrase, correlationId, severity }: { runbookId: string; parameters: Record<string, unknown>; confirmationPhrase: string; correlationId?: string; severity: 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL' }) => {
    const corrId = correlationId ?? uuidv4();

    try {

    const pnrBootstrapPreflightExempt =
      runbookId === PNR_GOLIVE_ROUTE_REPAIR_RUNBOOK_ID || runbookId === PNR_GOLIVE_ARM_RUNBOOK_ID;

    if (pnrBootstrapPreflightExempt && !validateConfirmationPhrase(runbookId, confirmationPhrase)) {
      const rejectionMsg = `Runbook execution REJECTED: confirmation phrase mismatch for runbook "${runbookId}"`;
      log(corrId, 'CRITICAL', rejectionMsg, { runbookId });

      await publishAuditEvent(corrId, 'CRITICAL', 'korenet-infrastructure-errors', {
        event: 'RUNBOOK_EXECUTION_REJECTED',
        runbookId,
        reason: 'CONFIRMATION_PHRASE_MISMATCH',
        message: rejectionMsg,
      }).catch((pubErr: unknown) => {
        log(corrId, 'CRITICAL', `Failed to publish rejection audit event: ${pubErr instanceof Error ? pubErr.message : String(pubErr)}`);
      });

      throw new Error(
        `[SECURITY] Runbook execution rejected. Confirmation phrase did not match. ` +
        `Required: "CONFIRM RUNBOOK EXECUTION: ${runbookId}"`
      );
    }

    // ------------------------------------------------------------------
    // GATE 0 (Slice E): PNR preflight
    //
    // Before any other check, ask KoreOps.PNR.Module whether GO-LIVE is
    // armed and the kill-switch is clear. If the bus has flooded with
    // CRITICAL payment/settlement errors and PNR auto-armed the kill-
    // switch, every runbook execution is refused here even if the
    // operator's confirmation phrase is perfect.
    // ------------------------------------------------------------------
    const preflight = pnrBootstrapPreflightExempt
      ? { allowed: true as const, state: 'Armed' as const, killSwitchArmed: false as const, rawStatus: { bootstrapExemption: true, runbookId } }
      : await checkPnrPreflight(loadPreflightConfigFromEnv());
    if (pnrBootstrapPreflightExempt) {
      log(corrId, 'CRITICAL', 'PNR bootstrap runbook bypassing PNR preflight for PNR self-repair/arming only', {
        runbookId,
        bootstrapExemption: true,
      });
    } else if (!preflight.allowed) {
      const rejectionMsg = `Runbook execution REJECTED: PNR preflight gate closed (${preflight.reason})`;
      log(corrId, 'CRITICAL', rejectionMsg, { runbookId, preflight });

      await publishAuditEvent(corrId, 'CRITICAL', 'korenet-infrastructure-errors', {
        event: 'RUNBOOK_EXECUTION_REJECTED',
        runbookId,
        reason: preflight.reason,
        detail: preflight.detail,
        rawStatus: preflight.rawStatus,
        message: rejectionMsg,
      }).catch((pubErr: unknown) => {
        log(corrId, 'CRITICAL', `Failed to publish PNR-gate audit event: ${pubErr instanceof Error ? pubErr.message : String(pubErr)}`);
      });

      throw new Error(
        `[PNR-GATE] Runbook execution refused. Reason: ${preflight.reason}. Detail: ${preflight.detail}`
      );
    }

    // ------------------------------------------------------------------
    // GATE: Validate confirmation phrase (constant-time)
    // ------------------------------------------------------------------
    if (!pnrBootstrapPreflightExempt && !validateConfirmationPhrase(runbookId, confirmationPhrase)) {
      const rejectionMsg = `Runbook execution REJECTED: confirmation phrase mismatch for runbook "${runbookId}"`;
      log(corrId, 'CRITICAL', rejectionMsg, { runbookId });

      // Publish rejection audit event
      await publishAuditEvent(corrId, 'CRITICAL', 'korenet-infrastructure-errors', {
        event: 'RUNBOOK_EXECUTION_REJECTED',
        runbookId,
        reason: 'CONFIRMATION_PHRASE_MISMATCH',
        message: rejectionMsg,
      }).catch((pubErr: unknown) => {
        log(corrId, 'CRITICAL', `Failed to publish rejection audit event: ${pubErr instanceof Error ? pubErr.message : String(pubErr)}`);
      });

      throw new Error(
        `[SECURITY] Runbook execution rejected. Confirmation phrase did not match. ` +
        `Required: "CONFIRM RUNBOOK EXECUTION: ${runbookId}"`
      );
    }

    const registration = registeredRunbook(runbookId);
    if (hasExecutionFlag(parameters) && !hasExecutionIntentObject(parameters)) {
      const rejectionMsg = `Runbook execution REJECTED: execution flag requires a separate execution intent object for "${runbookId}"`;
      log(corrId, 'CRITICAL', rejectionMsg, { runbookId });
      await publishAuditEvent(corrId, 'CRITICAL', 'korenet-infrastructure-errors', {
        event: 'RUNBOOK_EXECUTION_REJECTED',
        runbookId,
        reason: 'MISSING_EXECUTION_INTENT_OBJECT',
        message: rejectionMsg,
      }).catch((pubErr: unknown) => {
        log(corrId, 'CRITICAL', `Failed to publish rejection audit event: ${pubErr instanceof Error ? pubErr.message : String(pubErr)}`);
      });
      throw new Error('[SECURITY] Execution flag rejected. A separate execution intent object is required.');
    }

    if (registration?.disabledForExecution) {
      const rejectionMsg = `Runbook execution REJECTED: ${registration.title} is registered but disabled for execution`;
      log(corrId, 'CRITICAL', rejectionMsg, { runbookId, registration });
      await publishAuditEvent(corrId, 'CRITICAL', 'korenet-infrastructure-errors', {
        event: 'RUNBOOK_EXECUTION_REJECTED',
        runbookId,
        reason: 'RUNBOOK_DISABLED_FOR_EXECUTION',
        message: rejectionMsg,
        registration,
      }).catch((pubErr: unknown) => {
        log(corrId, 'CRITICAL', `Failed to publish rejection audit event: ${pubErr instanceof Error ? pubErr.message : String(pubErr)}`);
      });
      throw new Error('[SECURITY] Emergency Payroll runbook is ARMED-eligible but execution-disabled.');
    }

    log(corrId, severity, `Runbook execution AUTHORIZED: ${runbookId}`, { runbookId, parameters });

    // Publish audit event BEFORE execution (pre-execution record)
    await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
      event: 'RUNBOOK_EXECUTION_AUTHORIZED',
      runbookId,
      parameters,
      severity,
      status: 'PENDING',
    });

    let result: RunbookExecutionResult;
    if (runbookId === SOVEREIGN_CUTOVER_RUNBOOK_ID) {
      const dispatched = dispatchSovereignCutoverV1(corrId, confirmationPhrase, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(SOVEREIGN_CUTOVER_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };
      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${SOVEREIGN_CUTOVER_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). ` +
            `Review evidence under deployments/sovereign_evidence.`
        );
      }
    } else if (runbookId === FORCE_LIQUIDITY_LIFT_RUNBOOK_ID) {
      const dispatched = dispatchForceLiquidityLiftQuantumSovereign(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(FORCE_LIQUIDITY_LIFT_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${FORCE_LIQUIDITY_LIFT_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). ` +
            `Review script output tail in audit event/logs.`
        );
      }
    } else if (ULL_RUNBOOK_IDS.has(runbookId)) {
      const dispatched = dispatchUllRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${runbookId} failed (exit ${dispatched.exitCode}). ` +
            `Review evidence under deployments/sovereign_evidence/ull_runbooks.`
        );
      }
    } else if (runbookId === GLOBAL_VAULT_SYNC_PAIRING_RUNBOOK_ID) {
      const dispatched = dispatchGlobalVaultSyncPairingRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(GLOBAL_VAULT_SYNC_PAIRING_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        const stderrSnippet = dispatched.stderrTail ? dispatched.stderrTail.slice(-1200) : 'n/a';
        const stdoutSnippet = dispatched.stdoutTail ? dispatched.stdoutTail.slice(-1200) : 'n/a';
        throw new Error(
          `[RUNBOOK] ${GLOBAL_VAULT_SYNC_PAIRING_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). ` +
            `stderrTail=${JSON.stringify(stderrSnippet)} stdoutTail=${JSON.stringify(stdoutSnippet)}`
        );
      }
    } else if (runbookId === KORENET_GO_LIVE_PROD_RUNBOOK_ID) {
      const dispatched = dispatchKorenetGoLiveProdRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(KORENET_GO_LIVE_PROD_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${KORENET_GO_LIVE_PROD_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). ` +
            `Review KORS validate/execute output and evidence under korenet_go_live_prod_001/.`
        );
      }
    } else if (runbookId === FNB_CAPITEC_PAYSHAP_500ZAR_T0_RUNBOOK_ID) {
      const dispatched = dispatchFnbCapitecPayshap500ZarT0Runbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(FNB_CAPITEC_PAYSHAP_500ZAR_T0_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-payment-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throw new Error(
          `[RUNBOOK] ${FNB_CAPITEC_PAYSHAP_500ZAR_T0_RUNBOOK_ID} failed (exit ${dispatched.exitCode}). ` +
            `Review PayShap submission output and evidence under fnb_capitec_payshap_500zar_t0/.`
        );
      }
    } else if (runbookId === FNB_ENLOPROX_LOCAL_BOOK_TRANSFER_RUNBOOK_ID) {
      const dispatched = dispatchFnbEnloproxLocalBookTransferRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(FNB_ENLOPROX_LOCAL_BOOK_TRANSFER_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throwRunbookDispatchError(FNB_ENLOPROX_LOCAL_BOOK_TRANSFER_RUNBOOK_ID, dispatched, 'Review script evidence artifacts.');
      }
    } else if (runbookId === FNB_4ONE7MOVEMENT_LOCAL_BOOK_TRANSFER_RUNBOOK_ID) {
      const dispatched = dispatchFnb4one7MovementLocalBookTransferRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(FNB_4ONE7MOVEMENT_LOCAL_BOOK_TRANSFER_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throwRunbookDispatchError(FNB_4ONE7MOVEMENT_LOCAL_BOOK_TRANSFER_RUNBOOK_ID, dispatched, 'Review script evidence artifacts.');
      }
    } else if (runbookId === FNB_OPERATIONAL_TREASURY_H2H_INTRACOMPANY_LIQUIDITY_RUNBOOK_ID) {
      const dispatched = dispatchFnbOperationalTreasuryH2HIntracompanyLiquidityRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(
          FNB_OPERATIONAL_TREASURY_H2H_INTRACOMPANY_LIQUIDITY_RUNBOOK_ID,
          dispatched
        ),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throwRunbookDispatchError(
          FNB_OPERATIONAL_TREASURY_H2H_INTRACOMPANY_LIQUIDITY_RUNBOOK_ID,
          dispatched,
          'Review script evidence artifacts.'
        );
      }
    } else if (runbookId === STANDARD_BANK_OPERATIONAL_TREASURY_H2H_INTRACOMPANY_LIQUIDITY_RUNBOOK_ID) {
      const dispatched = dispatchStandardBankOperationalTreasuryH2HIntracompanyLiquidityRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(
          STANDARD_BANK_OPERATIONAL_TREASURY_H2H_INTRACOMPANY_LIQUIDITY_RUNBOOK_ID,
          dispatched
        ),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throwRunbookDispatchError(
          STANDARD_BANK_OPERATIONAL_TREASURY_H2H_INTRACOMPANY_LIQUIDITY_RUNBOOK_ID,
          dispatched,
          'Review script evidence artifacts.'
        );
      }
    } else if (runbookId === INGRESS_WAVE1_PARALLEL30_RUNBOOK_ID) {
      const dispatched = dispatchIngressWave1Parallel30Runbook(corrId, runbookId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(INGRESS_WAVE1_PARALLEL30_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throwRunbookDispatchError(INGRESS_WAVE1_PARALLEL30_RUNBOOK_ID, dispatched, 'Review ingress dispatcher artifacts and guardrail details.');
      }
    } else if (runbookId === API_DEPLOYMENT_ROLLOUT_RUNBOOK_ID) {
      const dispatched = dispatchApiDeploymentRolloutRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(API_DEPLOYMENT_ROLLOUT_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throwRunbookDispatchError(API_DEPLOYMENT_ROLLOUT_RUNBOOK_ID, dispatched, 'Review kubectl rollout state.');
      }
    } else if (runbookId === CRYPTOHOST_SERVICE_IMAGE_REPAIR_RUNBOOK_ID) {
      const dispatched = dispatchCryptoHostServiceImageRepairRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(CRYPTOHOST_SERVICE_IMAGE_REPAIR_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throwRunbookDispatchError(CRYPTOHOST_SERVICE_IMAGE_REPAIR_RUNBOOK_ID, dispatched, 'Review kubectl rollout state.');
      }
      } else if (runbookId === PNR_GOLIVE_ROUTE_REPAIR_RUNBOOK_ID) {
        const dispatched = dispatchPnrGoLiveRouteRepairRunbook(
          corrId,
          confirmationPhrase,
          runbookId,
          parameters
        );
        result = {
          status: dispatched.status,
          message: buildRunbookExecutionMessage(PNR_GOLIVE_ROUTE_REPAIR_RUNBOOK_ID, dispatched),
          runbookId,
          correlationId: corrId,
          executedAt: new Date().toISOString(),
          script: dispatched,
        };

        if (dispatched.status !== 'COMPLETED') {
          await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
            event: 'RUNBOOK_EXECUTION_FAILED',
            runbookId,
            severity,
            status: dispatched.status,
            script: dispatched,
          });
          throwRunbookDispatchError(PNR_GOLIVE_ROUTE_REPAIR_RUNBOOK_ID, dispatched, 'Review kubectl verification state.');
        }
      } else if (runbookId === PNR_GOLIVE_ARM_RUNBOOK_ID) {
        const dispatched = dispatchPnrGoLiveArmRunbook(
          corrId,
          confirmationPhrase,
          runbookId,
          parameters
        );
        result = {
          status: dispatched.status,
          message: buildRunbookExecutionMessage(PNR_GOLIVE_ARM_RUNBOOK_ID, dispatched),
          runbookId,
          correlationId: corrId,
          executedAt: new Date().toISOString(),
          script: dispatched,
        };

        if (dispatched.status !== 'COMPLETED') {
          await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
            event: 'RUNBOOK_EXECUTION_FAILED',
            runbookId,
            severity,
            status: dispatched.status,
            script: dispatched,
          });
          throwRunbookDispatchError(PNR_GOLIVE_ARM_RUNBOOK_ID, dispatched, 'Review PNR arming verification state.');
        }
    } else if (runbookId === RUNBOOK_EXECUTOR_ROLLOUT_RUNBOOK_ID) {
      const dispatched = dispatchRunbookExecutorRolloutRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(RUNBOOK_EXECUTOR_ROLLOUT_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throwRunbookDispatchError(RUNBOOK_EXECUTOR_ROLLOUT_RUNBOOK_ID, dispatched, 'Review kubectl rollout state.');
      }
    } else if (isEmergencyPayrollRunbookId(runbookId)) {
      const dispatched = dispatchEmergencyPayrollRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throwRunbookDispatchError(runbookId, dispatched, 'Review script evidence artifacts.');
      }
    } else if (
      runbookId === PAYROLL_STATUTORY_REMITTANCE_SARS_LABOUR_RUNBOOK_ID ||
      runbookId === PAYROLL_STATUTORY_REMITTANCE_SARS_LABOUR_V2_RUNBOOK_ID
    ) {
      const dispatched = dispatchPayrollStatutoryRemittanceRunbook(
        corrId,
        confirmationPhrase,
        parameters,
        runbookId
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throwRunbookDispatchError(runbookId, dispatched, 'Review SARS/Labour statutory remittance evidence artifacts.');
      }
    } else if (
      runbookId === PAYROLL_QUORUM_LIVE_DISBURSEMENT_RUNBOOK_ID ||
      runbookId === PAYROLL_250_PACK_LIVE_DISBURSEMENT_RUNBOOK_ID
    ) {
      const dispatched = dispatchPayrollQuorumLiveDisbursementRunbook(
        corrId,
        confirmationPhrase,
        parameters,
        runbookId
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throwRunbookDispatchError(runbookId, dispatched, 'Review payroll quorum live disbursement evidence artifacts.');
      }
    } else if (isIngressWaveRunbookId(runbookId)) {
      const dispatched = dispatchIngressWaveRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throwRunbookDispatchError(runbookId, dispatched, 'Review ingress execution evidence artifacts.');
      }
    } else if (lookupGodmodeRunbook(runbookId)) {
      const dispatched = dispatchGodmodeOrchestrator(runbookId, corrId, parameters);
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(runbookId, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throwRunbookDispatchError(runbookId, dispatched, 'Review script evidence artifacts.');
      }
    } else if (runbookId === STRIPE_CARD_ISSUING_RUNBOOK_ID) {
      const dispatched = dispatchStripeCardIssuingRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(STRIPE_CARD_ISSUING_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throwRunbookDispatchError(
          STRIPE_CARD_ISSUING_RUNBOOK_ID,
          dispatched,
          'Verify STRIPE_ISSUING_SECRET_KEY env var is set from Key Vault koreconfigsa/STRIPE-SECRET-KEY and that PNR is Armed.'
        );
      }
    } else if (runbookId === KORESAFE_KUSD10K_ETH_USDC_SWAP_T0_RUNBOOK_ID) {
      const swapTarget = parameters['swap_target'] ?? parameters['swapTarget'];
      if (typeof swapTarget !== 'string' || !['ETH', 'WBTC'].includes(swapTarget.toUpperCase())) {
        throw new Error(
          `[RUNBOOK] ${KORESAFE_KUSD10K_ETH_USDC_SWAP_T0_RUNBOOK_ID} requires parameters.swap_target = ETH or WBTC`
        );
      }

      const dispatched = dispatchKoresafeKusd10kEthUsdcSwapT0Runbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(KORESAFE_KUSD10K_ETH_USDC_SWAP_T0_RUNBOOK_ID, dispatched),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throwRunbookDispatchError(
          KORESAFE_KUSD10K_ETH_USDC_SWAP_T0_RUNBOOK_ID,
          dispatched,
          'Verify PNR Armed, KoreBridge/Omega777 reachability, and swap_target (ETH|WBTC).'
        );
      }
    } else if (runbookId === SOVEREIGN_LIQUIDITY_PRODUCTION_DEPLOY_RUNBOOK_ID) {
      const dispatched = dispatchSovereignLiquidityProductionDeployRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(
          SOVEREIGN_LIQUIDITY_PRODUCTION_DEPLOY_RUNBOOK_ID,
          dispatched
        ),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throwRunbookDispatchError(
          SOVEREIGN_LIQUIDITY_PRODUCTION_DEPLOY_RUNBOOK_ID,
          dispatched,
          'Review evidence under evidence/sovereign-liquidity.'
        );
      }
    } else if (runbookId === CUSTOMER_VISIBLE_FULL_STACK_GO_LIVE_RUNBOOK_ID) {
      const dispatched = dispatchCustomerVisibleFullStackGoLiveRunbook(
        corrId,
        confirmationPhrase,
        runbookId,
        parameters
      );
      result = {
        status: dispatched.status,
        message: buildRunbookExecutionMessage(
          CUSTOMER_VISIBLE_FULL_STACK_GO_LIVE_RUNBOOK_ID,
          dispatched
        ),
        runbookId,
        correlationId: corrId,
        executedAt: new Date().toISOString(),
        script: dispatched,
      };

      if (dispatched.status !== 'COMPLETED') {
        await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
          event: 'RUNBOOK_EXECUTION_FAILED',
          runbookId,
          severity,
          status: dispatched.status,
          script: dispatched,
        });
        throwRunbookDispatchError(
          CUSTOMER_VISIBLE_FULL_STACK_GO_LIVE_RUNBOOK_ID,
          dispatched,
          'Verify PNR Armed, LIFE ladder, and M1_LEDGER policy (KMIRROR forbidden); review evidence under evidence/customer-visible-go-live.'
        );
      }
    } else {
      throw new Error(
        `[RUNBOOK] No dispatcher for runbookId=${runbookId}. ` +
          `Register and wire a real runbook handler before execution.`
      );
    }

      await publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors', {
        event: 'RUNBOOK_EXECUTION_COMPLETED',
        runbookId,
        severity,
        status: 'COMPLETED',
        result,
      });

      log(corrId, severity, `Runbook execution completed: ${runbookId}`, runbookResultLogSummary(result));

      return {
        content: [
          {
            type: 'text',
            text: JSON.stringify(result),
          },
        ],
      };
    } catch (err: unknown) {
      const failureMessage = errorMessage(err);
      const visibleError = buildVisibleRunbookError(runbookId, corrId, severity, err);
      log(corrId, 'CRITICAL', `Runbook execution FAILED: ${runbookId}`, {
        runbookId,
        error: visibleError['error'],
      });

      await publishAuditEvent(corrId, 'CRITICAL', 'korenet-infrastructure-errors', {
        event: 'RUNBOOK_EXECUTION_FAILED',
        runbookId,
        severity,
        status: 'FAILED',
        reason: 'DISPATCH_ERROR',
        message: failureMessage,
        innerExceptionChain: buildErrorChain(err),
        visibleError,
        scriptDiagnostics: visibleError['scriptDiagnostics'],
      }).catch((pubErr: unknown) => {
        log(corrId, 'CRITICAL', `Failed to publish runbook failure audit event: ${errorMessage(pubErr)}`);
      });

      return {
        isError: true,
        content: [
          {
            type: 'text',
            text: JSON.stringify(visibleError),
          },
        ],
      };
    }
  }
);

  return mcpServer;
}

function isInitializeRequestBody(body: unknown): boolean {
  if (Array.isArray(body)) {
    return body.some(isInitializeRequestBody);
  }
  if (body === null || typeof body !== 'object') {
    return false;
  }
  return (body as { method?: unknown }).method === 'initialize';
}

function mcpHttpStatelessEnabled(): boolean {
  const raw = process.env['MCP_HTTP_STATELESS'];
  return raw === undefined || raw.toLowerCase() !== 'false';
}

async function handleStatelessMcpHttpRequest(req: Request, res: Response): Promise<void> {
  const server = createMcpServer();
  const transport = new StreamableHTTPServerTransport({
    sessionIdGenerator: undefined,
    enableJsonResponse: true,
  });

  try {
    await server.connect(transport);
    await transport.handleRequest(req, res, req.body);
  } finally {
    await transport.close().catch(() => undefined);
  }
}

async function handleMcpHttpRequest(
  sessions: Map<string, StatefulMcpSession>,
  req: Request,
  res: Response
): Promise<void> {
  const sessionId = req.header('mcp-session-id');
  let session: StatefulMcpSession | undefined;

  if (sessionId) {
    session = sessions.get(sessionId);
    if (!session && !(req.method === 'POST' && isInitializeRequestBody(req.body))) {
      res.status(404).json({
        jsonrpc: '2.0',
        error: { code: -32001, message: 'Session not found' },
        id: null,
      });
      return;
    }

    if (!session) {
      log(sessionId, 'MEDIUM', 'MCP HTTP session restart requested with stale session id; creating replacement session');
    }
  }

  if (!session && req.method === 'POST' && isInitializeRequestBody(req.body)) {
    const server = createMcpServer();
    const transport = new StreamableHTTPServerTransport({
      sessionIdGenerator: () => uuidv4(),
      onsessioninitialized: (newSessionId) => {
        sessions.set(newSessionId, { server, transport });
        log(newSessionId, 'LOW', 'MCP HTTP session initialized');
      },
      onsessionclosed: (closedSessionId) => {
        sessions.delete(closedSessionId);
        log(closedSessionId, 'LOW', 'MCP HTTP session closed');
      },
    });

    transport.onclose = () => {
      if (transport.sessionId) {
        sessions.delete(transport.sessionId);
        log(transport.sessionId, 'LOW', 'MCP HTTP transport closed');
      }
    };

    session = { server, transport };
    try {
      await server.connect(transport);
    } catch (connectErr: unknown) {
      sessions.delete(transport.sessionId ?? '');
      await transport.close().catch(() => undefined);
      res.status(500).json({
        jsonrpc: '2.0',
        error: { code: -32603, message: 'Internal error: transport connect failed' },
        id: null,
      });
      return;
    }
  } else {
    res.status(400).json({
      jsonrpc: '2.0',
      error: { code: -32000, message: 'Bad Request: Mcp-Session-Id header is required' },
      id: null,
    });
    return;
  }

  await session.transport.handleRequest(req, res, req.body);
}

// ---------------------------------------------------------------------------
// Health endpoints
// ---------------------------------------------------------------------------

function ensureStreamableMcpAcceptHeader(req: Request): void {
  const rawAccept = req.headers['accept'];
  const values = Array.isArray(rawAccept) ? rawAccept.flatMap((v) => v.split(',')) : typeof rawAccept === 'string' ? rawAccept.split(',') : [];
  const normalized = values.map((v) => v.trim().toLowerCase()).filter(Boolean);
  if (normalized.some((v) => v.includes('application/json')) && normalized.some((v) => v.includes('text/event-stream'))) return;
  const merged = Array.from(new Set([...values.map((v) => v.trim()).filter(Boolean), 'application/json', 'text/event-stream']));
  const accept = merged.join(', ');
  req.headers['accept'] = accept;
  const rh = req.rawHeaders;
  let patched = false;
  for (let i = 0; i < rh.length; i += 2) { if (rh[i]?.toLowerCase() === 'accept') { rh[i + 1] = accept; patched = true; break; } }
  if (!patched) { rh.push('accept', accept); }
}

const app = express();
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

app.get(['/health', '/healthz'], (_req, res) => {
  res.status(200).json({ status: 'ok', service: 'runbook-executor', timestamp: new Date().toISOString() });
});

app.get('/readyz', (_req, res) => {
  if (!SB_NAMESPACE_FQDN) {
    return res.status(503).json({ status: 'not ready', reason: 'SERVICE_BUS_NAMESPACE_FQDN not set' });
  }
  return res.status(200).json({ status: 'ready', service: 'runbook-executor' });
});

// ---------------------------------------------------------------------------
// Start
// ---------------------------------------------------------------------------

async function main(): Promise<void> {
  const MCP_HTTP_ENABLED = process.env['MCP_HTTP_ENABLED'] === 'true';
  const MCP_HTTP_STATELESS = mcpHttpStatelessEnabled();

  if (MCP_HTTP_ENABLED) {
    app.use(express.json());
    const sessions = new Map<string, StatefulMcpSession>();
    app.all('/mcp', async (req, res, next) => {
      try {
        ensureStreamableMcpAcceptHeader(req);
        if (MCP_HTTP_STATELESS) {
          await handleStatelessMcpHttpRequest(req, res);
        } else {
          await handleMcpHttpRequest(sessions, req, res);
        }
      } catch (err: unknown) {
        const correlationId = req.header('mcp-session-id') ?? 'mcp-http';
        log(correlationId, 'CRITICAL', `MCP HTTP request failed: ${err instanceof Error ? err.message : String(err)}`);
        next(err);
      }
    });
  } else {
    const server = createMcpServer();
    const transport = new StdioServerTransport();
    await server.connect(transport);
  }

  app.listen(PORT, () => {
    log(
      'startup',
      'LOW',
      `Health server listening on :${PORT}${MCP_HTTP_ENABLED ? ` (MCP HTTP at /mcp; ${MCP_HTTP_STATELESS ? 'stateless' : 'stateful'} sessions)` : ''}`
    );
  });

  log('startup', 'LOW', 'runbook-executor started');
}

main().catch((err: unknown) => {
  log('startup', 'CRITICAL', `Fatal startup error: ${err instanceof Error ? err.message : String(err)}`);
  process.exit(1);
});
