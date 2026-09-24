// Card Synchronization Evidence — VERIFICATION + PROPOSE-ONLY handler
// (RB-CARD-SYNC-EVIDENCE-001).
// ---------------------------------------------------------------------------
// MACHINE LAW / fail-closed. This handler verifies that a card is ready to be
// mirror-synchronised and emits an INERT, UNSIGNED sync instruction describing
// the exact fabric calls a separate, credentialed card-issuance adapter WOULD
// make. It creates NO virtual_card_mirrors, assigns NO mirror_group_id, writes
// NO evidence bundle, and mints NO LICK signature.
//
// WHY PROPOSE-ONLY: the real backend is Fabric.Data.Services.CardIssuance
// .IVirtualCardMirroringService, exposed at POST /api/v1/cards/{cardId}/virtual/create
// (KoreNet.API VirtualCardController, [Authorize]). That endpoint requires a
// LICK signature over `{PhysicalCardExternalId}|{WalletProvider}|{DeviceType}`.
// The runbook-executor holds no LICK key and MUST NOT fabricate one, so the
// mutation stays with the credentialed adapter. Mirrors koreVaultFundRunbook.ts
// (VERIFIED_PENDING_TREASURY_ADAPTER) and vectorZuluProposalRunbook.ts
// (VERIFIED_PENDING_RAIL_ADAPTER).
//
// Evidence integrity: this handler NEVER asserts that synchronisation happened.
// A verifier reading card_issuance.virtual_card_mirrors / issued_cards
// .mirror_group_id / railsync.evidence_bundle must continue to report
// NOT VERIFIED until the adapter has actually run and written real records.

import { createHash } from 'node:crypto';

export const CARD_SYNC_EVIDENCE_RUNBOOK_ID = 'RB-CARD-SYNC-EVIDENCE-001';

// Wallet providers accepted by the card-issuance mirroring service.
const WALLET_PROVIDERS = new Set(['APPLE_PAY', 'GOOGLE_PAY', 'SAMSUNG_PAY']);
const DEVICE_TYPES = new Set(['PHONE', 'WATCH', 'TABLET', 'LAPTOP']);

// Lifecycle/binding states in which a card may be mirror-synchronised.
const SYNCABLE_LIFECYCLE = new Set(['ACTIVE']);
const NON_SYNCABLE_BINDING = new Set(['FROZEN', 'UNBOUND']);

export type CardSyncTargetVerdict = {
  cardExternalId: string;
  programCode: string | null;
  scheme: string | null;
  lifecycleStatus: string | null;
  bindingState: string | null;
  walletProvider: string;
  deviceType: string;
  alreadyMirrored: boolean;
  ready: boolean;
  blockingReasons: string[];
};

// PROPOSE-ONLY. Built only when every target is ready. An INERT, UNSIGNED
// description of the fabric calls a separate credentialed adapter WOULD make.
// Emitting it creates no mirror and writes no evidence; this handler holds no
// LICK key and signs nothing.
export type CardSyncInstruction = {
  status: 'PROPOSED_PENDING_CARD_ISSUANCE_ADAPTER';
  fabricEndpoint: string;
  fabricService: string;
  signed: false;
  signingRequirement: string;
  instructionHash: string;
  perTarget: Array<{
    cardExternalId: string;
    walletProvider: string;
    deviceType: string;
    lickPayloadToSign: string;
  }>;
};

export type CardSyncEvidenceRunbookResult = {
  status: 'COMPLETED';
  message: string;
  runbookId: typeof CARD_SYNC_EVIDENCE_RUNBOOK_ID;
  correlationId: string;
  executedAt: string;
  verificationOnly: true;
  mirrorsCreated: false;
  mirrorGroupAssigned: false;
  evidenceBundleWritten: false;
  lickSignaturesMinted: false;
  executionStatus: 'VERIFIED_PENDING_CARD_ISSUANCE_ADAPTER';
  // Stays false until the adapter has actually written real mirror + evidence
  // records. This handler never flips it.
  synchronizationVerified: false;
  overallReady: boolean;
  targets: CardSyncTargetVerdict[];
  syncInstruction?: CardSyncInstruction;
};

type ExecuteOptions = {
  parameters: Record<string, unknown>;
  correlationId: string;
};

function requiredObject(value: unknown, name: string): Record<string, unknown> {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) {
    throw new Error(`Missing required parameter object: ${name}`);
  }
  return value as Record<string, unknown>;
}

function requiredArray(value: unknown, name: string): unknown[] {
  if (!Array.isArray(value) || value.length === 0) {
    throw new Error(`Missing required non-empty array: ${name}`);
  }
  return value;
}

function requiredString(value: unknown, name: string): string {
  if (typeof value !== 'string' || value.trim().length === 0) {
    throw new Error(`Missing required parameter: ${name}`);
  }
  return value.trim();
}

function optionalString(value: unknown): string | null {
  return typeof value === 'string' && value.trim().length > 0 ? value.trim() : null;
}

export function executeCardSyncEvidenceVerification(
  options: ExecuteOptions
): CardSyncEvidenceRunbookResult {
  const { parameters, correlationId } = options;

  const executionIntent = requiredObject(
    parameters['executionIntentObject'],
    'executionIntentObject'
  );
  if (executionIntent['runbookId'] !== CARD_SYNC_EVIDENCE_RUNBOOK_ID) {
    throw new Error(
      `executionIntentObject.runbookId must be ${CARD_SYNC_EVIDENCE_RUNBOOK_ID}`
    );
  }
  if (executionIntent['verificationOnly'] !== true) {
    throw new Error('executionIntentObject.verificationOnly must be true');
  }
  if (executionIntent['requestedAction'] !== 'VERIFY_CARD_SYNC_READINESS') {
    throw new Error(
      'executionIntentObject.requestedAction must be VERIFY_CARD_SYNC_READINESS'
    );
  }

  const rawTargets = requiredArray(parameters['targets'], 'targets');

  const targets: CardSyncTargetVerdict[] = rawTargets.map((entry, index) => {
    const target = requiredObject(entry, `targets[${index}]`);
    const cardExternalId = requiredString(
      target['cardExternalId'],
      `targets[${index}].cardExternalId`
    );
    const walletProvider = requiredString(
      target['walletProvider'],
      `targets[${index}].walletProvider`
    );
    const deviceType = requiredString(target['deviceType'], `targets[${index}].deviceType`);

    const lifecycleStatus = optionalString(target['lifecycleStatus']);
    const bindingState = optionalString(target['bindingState']);
    const programCode = optionalString(target['programCode']);
    const scheme = optionalString(target['scheme']);
    const alreadyMirrored = target['alreadyMirrored'] === true;

    const reasons: string[] = [];

    if (!WALLET_PROVIDERS.has(walletProvider)) {
      reasons.push(
        `walletProvider must be one of ${[...WALLET_PROVIDERS].join(', ')}`
      );
    }
    if (!DEVICE_TYPES.has(deviceType)) {
      reasons.push(`deviceType must be one of ${[...DEVICE_TYPES].join(', ')}`);
    }
    if (lifecycleStatus === null) {
      reasons.push('lifecycleStatus is required and must be observed, never assumed');
    } else if (!SYNCABLE_LIFECYCLE.has(lifecycleStatus)) {
      reasons.push(`card lifecycleStatus ${lifecycleStatus} is not syncable (requires ACTIVE)`);
    }
    if (bindingState === null) {
      reasons.push('bindingState is required and must be observed, never assumed');
    } else if (NON_SYNCABLE_BINDING.has(bindingState)) {
      reasons.push(`vault binding is ${bindingState}; cannot mirror-sync`);
    }
    // Re-mirroring an already-mirrored card would create duplicate instruments.
    if (alreadyMirrored) {
      reasons.push('card is already in a mirror group; re-sync would duplicate the instrument');
    }

    return {
      cardExternalId,
      programCode,
      scheme,
      lifecycleStatus,
      bindingState,
      walletProvider,
      deviceType,
      alreadyMirrored,
      ready: reasons.length === 0,
      blockingReasons: reasons,
    };
  });

  // Cross-target integrity: the same card must not be mirrored twice in one run.
  const cardCounts = new Map<string, number>();
  for (const t of targets) {
    cardCounts.set(t.cardExternalId, (cardCounts.get(t.cardExternalId) ?? 0) + 1);
  }
  for (const t of targets) {
    if ((cardCounts.get(t.cardExternalId) ?? 0) > 1) {
      t.blockingReasons.push('duplicate cardExternalId across targets');
      t.ready = false;
    }
  }

  const overallReady = targets.every((t) => t.ready);

  let syncInstruction: CardSyncInstruction | undefined;
  if (overallReady) {
    const perTarget = targets.map((t) => ({
      cardExternalId: t.cardExternalId,
      walletProvider: t.walletProvider,
      deviceType: t.deviceType,
      // Exactly CreateVirtualCardRequest.GetPayloadForSigning() in
      // Fabric.Data.Services.CardIssuance.VirtualCardMirroringService.
      lickPayloadToSign: `${t.cardExternalId}|${t.walletProvider}|${t.deviceType}`,
    }));
    const canonical = JSON.stringify({
      runbookId: CARD_SYNC_EVIDENCE_RUNBOOK_ID,
      perTarget,
    });
    syncInstruction = {
      status: 'PROPOSED_PENDING_CARD_ISSUANCE_ADAPTER',
      fabricEndpoint: 'POST /api/v1/cards/{cardId}/virtual/create',
      fabricService:
        'Fabric.Data.Services.CardIssuance.IVirtualCardMirroringService.CreateVirtualCardAsync',
      signed: false,
      signingRequirement:
        'The card-issuance adapter must supply a valid LICK signature + timestamp over ' +
        'lickPayloadToSign and an authorized bearer token before any mirror is created. ' +
        'This agent holds no LICK key and signs nothing; emitting this instruction creates ' +
        'no mirror, assigns no mirror_group_id, and writes no evidence bundle.',
      instructionHash: createHash('sha256').update(canonical).digest('hex'),
      perTarget,
    };
  }

  return {
    status: 'COMPLETED',
    message:
      'Card sync readiness verified. No mirror created, no mirror_group_id assigned, no ' +
      'evidence bundle written, no LICK signature minted. Synchronization remains ' +
      'UNVERIFIED until the credentialed card-issuance adapter actually runs and writes ' +
      'real virtual_card_mirrors + evidence records.',
    runbookId: CARD_SYNC_EVIDENCE_RUNBOOK_ID,
    correlationId,
    executedAt: new Date().toISOString(),
    verificationOnly: true,
    mirrorsCreated: false,
    mirrorGroupAssigned: false,
    evidenceBundleWritten: false,
    lickSignaturesMinted: false,
    executionStatus: 'VERIFIED_PENDING_CARD_ISSUANCE_ADAPTER',
    synchronizationVerified: false,
    overallReady,
    targets,
    ...(syncInstruction ? { syncInstruction } : {}),
  };
}
