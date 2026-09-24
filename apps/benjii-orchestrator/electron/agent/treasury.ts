import crypto from 'node:crypto';

import { generateEnvelope, SqgaEnvelope } from './envelope.js';

/**
 * Shadow-mode treasury proposal builder.
 *
 * KoreNet MACHINE LAW forbids AI components from executing or initiating any
 * value movement: no moving funds, no bridging/minting/burning/withdrawing/
 * settling assets, no signing value-transfer transactions, no autonomous
 * treasury operations. This module therefore NEVER moves kUSD, NEVER creates or
 * funds a wallet, NEVER touches a bridge, and holds NO keys or RPC signer.
 *
 * Instead it produces the mandated SAFE REPLACEMENT for a financial-execution
 * request: a fail-closed, LICK-signed SQGA **gated proposal** that (a) blocks
 * execution, (b) records auditable evidence, (c) describes the intended
 * operation as a shadow simulation, and (d) requires a human operator to confirm
 * the exact runbook phrase + a passing PNR preflight OUTSIDE this system. The
 * proposal is never self-executed; arming/execution is a human act on a real,
 * separately-registered runbook + signer that this app does not provide.
 */

export interface TreasuryProposalStep {
  index: number;
  action: string;
  domain: 'treasury' | 'chain';
  kind: 'commit' | 'arm';
  status: 'PROPOSED_AWAITING_CONFIRMATION';
  autoExecutable: false;
  runbookId: string;
  requiredConfirmationPhrase: string;
  pnrPreflightRequired: true;
  /** Declared parameters — described for review only, NOT executed. */
  params: Record<string, unknown>;
}

export interface TreasuryProposal {
  status: 'BLOCKED_SHADOW_PROPOSAL';
  policy: 'MACHINE_LAW_FORBIDDEN_CAPABILITY_BLOCKED';
  operation: 'kusd-bridge' | 'create-funded-wallet';
  objective: string;
  correlationId: string;
  createdAt: string;
  step: TreasuryProposalStep;
  requiresHumanConfirmation: true;
  /** LICK-signed SQGA audit evidence for this proposal. */
  envelope: SqgaEnvelope;
  notice: string;
}

const BLOCK_NOTICE =
  'Execution is BLOCKED fail-closed. This app never moves funds, bridges, creates or funds a ' +
  'wallet, or mints KORE. This leg is a gated proposal requiring the exact CONFIRM RUNBOOK ' +
  'EXECUTION phrase + a passing PNR preflight, run by a human operator on a real, separately-' +
  'registered runbook and signer outside this system.';

function stamp(): string {
  return new Date().toISOString().replace(/[-:.TZ]/g, '').slice(0, 14);
}

function buildProposal(
  operation: TreasuryProposal['operation'],
  objective: string,
  eventType: string,
  step: TreasuryProposalStep,
  correlationId: string,
): TreasuryProposal {
  const createdAt = new Date().toISOString();
  const envelope = generateEnvelope(
    eventType,
    {
      eventType,
      objective,
      correlationId,
      causationId: correlationId,
      timestampUtc: createdAt,
      blocked: true,
      reason: 'MACHINE_LAW: financial-execution capability is forbidden to AI components',
      step: {
        action: step.action,
        kind: step.kind,
        runbookId: step.runbookId,
        requiredConfirmationPhrase: step.requiredConfirmationPhrase,
        pnrPreflightRequired: step.pnrPreflightRequired,
        params: step.params,
      },
    },
    { correlationId, actor: 'benjii-prime' },
  );

  return {
    status: 'BLOCKED_SHADOW_PROPOSAL',
    policy: 'MACHINE_LAW_FORBIDDEN_CAPABILITY_BLOCKED',
    operation,
    objective,
    correlationId,
    createdAt,
    step,
    requiresHumanConfirmation: true,
    envelope,
    notice: BLOCK_NOTICE,
  };
}

export interface BridgeKusdRequest {
  /** Exact kUSD amount to bridge. Required — money is never guessed. */
  kusdAmount?: number | string;
  sourceVault?: string; // default: royal-dragon-vault
  bridge?: string; // default: eth-life-bridge
  bridgeLink?: string; // default: VALE
  targetWallet?: string; // default: koresage
  targetChain?: string; // default: ethereum
  correlationId?: string;
  note?: string;
}

/**
 * FUNCTION 1 (repeatable): move kUSD from the Royal Dragon Vault across the ETH
 * LIFE bridge (linked to VALE) into a koresage wallet — as a BLOCKED, LICK-signed
 * gated proposal. Performs NO transfer and NO bridge call.
 */
export function proposeBridgeKusd(req: BridgeKusdRequest = {}): TreasuryProposal {
  const correlationId = req.correlationId || crypto.randomUUID();
  const runbookId = `RB-TREASURY-BRIDGE-KUSD-${stamp()}-00`;
  const sourceVault = req.sourceVault || 'royal-dragon-vault';
  const bridge = req.bridge || 'eth-life-bridge';
  const bridgeLink = req.bridgeLink || 'VALE';
  const targetWallet = req.targetWallet || 'koresage';
  const targetChain = req.targetChain || 'ethereum';

  const step: TreasuryProposalStep = {
    index: 0,
    action: `Move kUSD from the ${sourceVault} across the ${bridge} (linked to ${bridgeLink}) into the ${targetWallet} wallet`,
    domain: 'treasury',
    kind: 'arm', // cross-chain value transfer = highest stakes
    status: 'PROPOSED_AWAITING_CONFIRMATION',
    autoExecutable: false,
    runbookId,
    requiredConfirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${runbookId}`,
    pnrPreflightRequired: true,
    params: {
      asset: 'kUSD',
      amount: req.kusdAmount ?? '<REQUIRED: exact kUSD amount not supplied>',
      source: sourceVault,
      bridge,
      bridgeLink,
      targetChain,
      targetWallet,
      note: req.note,
      armingRequires: [
        'attested-signed-shadow-mode-rehearsal',
        'quorum-approval',
        'sovereign-signer',
        'KORS.GoLive',
      ],
    },
  };

  return buildProposal(
    'kusd-bridge',
    `Bridge kUSD ${sourceVault} -> ${targetWallet} via ${bridge}/${bridgeLink} — BLOCKED shadow proposal`,
    'treasury.kusd.bridge.proposed',
    step,
    correlationId,
  );
}

export interface CreateFundedWalletRequest {
  walletName?: string; // default: koresafe
  koreAmount?: number | string; // default: 250000
  chain?: string; // default: ethereum
  correlationId?: string;
  note?: string;
}

/**
 * FUNCTION 2 (repeatable): create a new koresafe wallet and fund it with KORE
 * (default 250,000) on Ethereum — as a BLOCKED, LICK-signed gated proposal.
 * Performs NO wallet creation, NO funding and NO mint.
 */
export function proposeCreateFundedWallet(req: CreateFundedWalletRequest = {}): TreasuryProposal {
  const correlationId = req.correlationId || crypto.randomUUID();
  const runbookId = `RB-TREASURY-WALLET-MINT-${stamp()}-00`;
  const walletName = req.walletName || 'koresafe';
  const koreAmount = req.koreAmount ?? 250000;
  const chain = req.chain || 'ethereum';

  const step: TreasuryProposalStep = {
    index: 0,
    action: `Create a NEW ${walletName} wallet and fund it with ${koreAmount} KORE on ${chain}`,
    domain: 'chain',
    kind: 'commit', // wallet creation + funding/mint of value
    status: 'PROPOSED_AWAITING_CONFIRMATION',
    autoExecutable: false,
    runbookId,
    requiredConfirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${runbookId}`,
    pnrPreflightRequired: true,
    params: {
      asset: 'KORE',
      amount: koreAmount,
      chain,
      wallet: `${walletName} (NEW)`,
      operation: 'create-wallet + fund/mint',
      note: req.note,
    },
  };

  return buildProposal(
    'create-funded-wallet',
    `Create ${walletName} + fund ${koreAmount} KORE on ${chain} — BLOCKED shadow proposal`,
    'treasury.wallet.create.proposed',
    step,
    correlationId,
  );
}
