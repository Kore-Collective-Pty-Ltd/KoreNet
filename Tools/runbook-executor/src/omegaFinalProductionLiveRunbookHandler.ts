import {
  artifactAttests,
  EvidenceNotFoundError,
  normalizeEvidenceDigest,
  verifyEvidenceArtifact,
} from './evidenceArtifact';

export const OMEGAFINAL_FULL_PRODUCTION_LIVE_RUNBOOK_ID = 'RB-OMEGAFINAL-FULL-PRODUCTION-LIVE-001';

export const OMEGAFINAL_SOURCE_DOCUMENT = {
  fileName: 'omegafinal-full-production-live-runbook.md',
  repositoryPath: 'OMEGAFINAL-LIBRARY/01_RUNBOOKS/omegafinal-full-production-live-runbook.md',
  sha256: '785037a5a978bca3c83ce641f9dae476de26f6c1f1dbea54827b02157e676338',
  sizeBytes: 40841,
  lastModifiedUtc: '2026-10-02T18:47:23.3900298Z',
  documentCorrelationId: 'omegafinal-full-production-live-runbook-20261002',
} as const;

export type OmegaFinalDocumentEvidence = {
  fileName: string;
  sha256: string;
  sizeBytes: number;
  lastModifiedUtc: string;
};

export type OmegaFinalPhaseClass =
  | 'DISCOVERY'
  | 'ANALYSIS'
  | 'GATE'
  | 'BASELINE'
  | 'CONVERGENCE'
  | 'DEPLOYMENT'
  | 'DATA_CONVERGENCE'
  | 'LEDGER_EVIDENCE'
  | 'GENESIS'
  | 'BANK'
  | 'REGIONAL'
  | 'RESILIENCE'
  | 'ASSURANCE'
  | 'ACTIVATION'
  | 'OPERATIONS'
  | 'REPORTING'
  | 'CONTINUOUS';

export const OMEGAFINAL_PHASES = [
  ['0',  'Mandatory automatic discovery',            'DISCOVERY'],
  ['0A', 'Repository inventory',                     'DISCOVERY'],
  ['0B', 'Infrastructure-as-code discovery',         'DISCOVERY'],
  ['0C', 'Azure actual-state inventory',             'DISCOVERY'],
  ['0D', 'AKS / Kubernetes discovery',               'DISCOVERY'],
  ['0E', 'Messaging discovery',                      'DISCOVERY'],
  ['0F', 'Data estate discovery',                    'DISCOVERY'],
  ['0G', 'Identity / Key Vault discovery',           'DISCOVERY'],
  ['0H', 'Network discovery',                        'DISCOVERY'],
  ['0I', 'Bank Agent discovery',                     'DISCOVERY'],
  ['0J', 'Bank capability discovery',                'DISCOVERY'],
  ['0K', 'Bank evidence discovery',                  'DISCOVERY'],
  ['0L', 'Bank operations discovery',                'DISCOVERY'],
  ['0M', 'Ledger discovery',                         'DISCOVERY'],
  ['0N', 'Identifier graph',                         'DISCOVERY'],
  ['0O', 'Genesis Block 07 discovery',               'DISCOVERY'],
  ['0P', 'Eternal Seal discovery',                   'DISCOVERY'],
  ['0Q', 'Regional discovery',                       'DISCOVERY'],
  ['0R', 'Observability discovery',                  'DISCOVERY'],
  ['0S', 'Delivery finality discovery',              'DISCOVERY'],
  ['0T', 'Security discovery',                       'DISCOVERY'],
  ['0U', 'DR discovery',                             'DISCOVERY'],
  ['0V', 'Legacy / duplication discovery',           'DISCOVERY'],
  ['0W', 'Discovery output',                         'DISCOVERY'],
  ['0X', 'Discovery snapshot',                       'DISCOVERY'],
  ['0Y', 'Existing discovery reuse',                 'DISCOVERY'],
  ['0Z', 'Discovery failure handling',               'DISCOVERY'],
  ['1',  'Actual-to-target gap analysis',            'ANALYSIS'],
  ['2',  'Dependency graph',                         'ANALYSIS'],
  ['3',  'Production blocker gate',                  'GATE'],
  ['4',  'Freeze baseline',                          'BASELINE'],
  ['5',  'Backup / recovery checkpoint',             'BASELINE'],
  ['6',  'Code convergence',                         'CONVERGENCE'],
  ['7',  'Infrastructure convergence',               'CONVERGENCE'],
  ['8',  'Security / identity convergence',          'CONVERGENCE'],
  ['9',  'Deploy core OmegaFinal services',          'DEPLOYMENT'],
  ['10', 'Service Bus / event fabric',               'DEPLOYMENT'],
  ['11', 'Bank operations messaging',                'DEPLOYMENT'],
  ['12', 'Bank evidence gateway',                    'DEPLOYMENT'],
  ['13', 'Evidence access onboarding',               'DEPLOYMENT'],
  ['14', 'Read-only evidence validation',            'DEPLOYMENT'],
  ['15', 'Ledger convergence',                       'LEDGER_EVIDENCE'],
  ['16', 'Flight recorder',                          'LEDGER_EVIDENCE'],
  ['17', 'Transaction twin',                         'LEDGER_EVIDENCE'],
  ['18', 'Evidence authority',                       'LEDGER_EVIDENCE'],
  ['19', 'Delivery finality',                        'LEDGER_EVIDENCE'],
  ['20', 'Balance / hold awareness',                 'LEDGER_EVIDENCE'],
  ['21', 'Missing evidence resolver',                'LEDGER_EVIDENCE'],
  ['22', 'Evidence vault',                           'LEDGER_EVIDENCE'],
  // Amendment A1-A42 — production data convergence (mandatory before Genesis)
  ['DC0',  'Datastore discovery (OmegaFinalDataEstateInventory)', 'DATA_CONVERGENCE'],
  ['DC1',  'Production data dependency graph',      'DATA_CONVERGENCE'],
  ['DC2',  'Data authority classification',         'DATA_CONVERGENCE'],
  ['DC3',  'ProductionDataAuthorityRegistry',       'DATA_CONVERGENCE'],
  ['DC4',  'SQL target readiness validation',       'DATA_CONVERGENCE'],
  ['DC5',  'Schema compatibility + identifier immutability', 'DATA_CONVERGENCE'],
  ['DC6',  'Pre-migration data quality + proof',    'DATA_CONVERGENCE'],
  ['DC7',  'Verified PostgreSQL backup',            'DATA_CONVERGENCE'],
  ['DC8',  'PostgreSQL → SQL migration',            'DATA_CONVERGENCE'],
  ['DC9',  'Source/target + financial reconciliation', 'DATA_CONVERGENCE'],
  ['DC10', 'Application cutover',                   'DATA_CONVERGENCE'],
  ['DC11', 'SQL-only validation',                   'DATA_CONVERGENCE'],
  ['DC12', 'Postgres quarantine + dependency watcher', 'DATA_CONVERGENCE'],
  ['DC13', 'OmegaFinal post-SQL reconciliation',    'DATA_CONVERGENCE'],
  ['DC14', 'PRODUCTION_DATA_AUTHORITY_VERIFIED gate', 'GATE'],
  ['DC15', 'Genesis rediscovery + SQL reconciliation', 'DATA_CONVERGENCE'],
  ['23', 'Genesis pre-finality audit',               'GENESIS'],
  ['24', 'Genesis reconciliation',                   'GENESIS'],
  ['25', 'Genesis finalisation',                     'GENESIS'],
  ['26', 'Genesis seal',                             'GENESIS'],
  ['27', 'Eternal Seal',                             'GENESIS'],
  ['28', 'Genesis / seal immutability watch',        'GENESIS'],
  ['29', 'Bank Agent deployment',                    'BANK'],
  ['30', 'Bank Agent readiness',                     'BANK'],
  ['31', 'Bank execution capability',                'BANK'],
  ['32', 'Bank evidence validation',                 'BANK'],
  ['33', 'Bank ops validation',                      'BANK'],
  ['34', 'Bank readiness vector',                    'BANK'],
  ['35', 'Bank classification',                      'BANK'],
  ['36', 'Regional deployment plan',                 'REGIONAL'],
  ['37', 'Regional deployment',                      'REGIONAL'],
  ['38', 'Global service discovery',                 'REGIONAL'],
  ['39', 'Data replication',                         'REGIONAL'],
  ['40', 'Multi-region failover',                    'REGIONAL'],
  ['41', 'DR validation',                            'RESILIENCE'],
  ['42', 'Correspondent observability',              'ASSURANCE'],
  ['43', 'Suspense / repair',                        'ASSURANCE'],
  ['44', 'Push + pull evidence',                     'ASSURANCE'],
  ['45', 'Evidence freshness',                       'ASSURANCE'],
  ['46', 'Data quality',                             'ASSURANCE'],
  ['47', 'Value conservation',                       'ASSURANCE'],
  ['48', 'Decimal / currency safety',                'ASSURANCE'],
  ['49', 'Time integrity',                           'ASSURANCE'],
  ['50', 'Event ordering',                           'ASSURANCE'],
  ['51', 'Idempotency',                              'ASSURANCE'],
  ['52', 'Financial effect ID',                      'ASSURANCE'],
  ['53', 'Duplicate value guard',                    'ASSURANCE'],
  ['54', 'Financial effect lock',                    'ASSURANCE'],
  ['55', 'Return / reversal model',                  'ASSURANCE'],
  ['56', 'Safe mode',                                'ASSURANCE'],
  ['57', 'Bank circuit breaker',                     'ASSURANCE'],
  ['58', 'Monitor the monitors',                     'ASSURANCE'],
  ['59', 'Assurance observer',                       'ASSURANCE'],
  ['60', 'Assurance supervisor',                     'ASSURANCE'],
  ['61', 'KRPT triggers',                            'ASSURANCE'],
  ['62', 'Non-value test matrix',                    'ASSURANCE'],
  ['63', 'Delivery finality tests',                  'ASSURANCE'],
  ['64', 'Failure testing',                          'ASSURANCE'],
  ['65', 'Replay verification',                      'ASSURANCE'],
  ['66', 'Security gate',                            'GATE'],
  ['67', 'Observability gate',                       'GATE'],
  ['68', 'Pre-live reconciliation',                  'GATE'],
  ['69', 'Pre-live assurance',                       'GATE'],
  ['70', 'Fresh discovery before live',              'GATE'],
  ['71', 'Final go / no-go',                         'GATE'],
  ['72', 'Production activation',                    'ACTIVATION'],
  ['73', 'Bank-by-bank activation',                  'ACTIVATION'],
  ['74', 'Regional activation',                      'ACTIVATION'],
  ['75', 'Protected transaction assurance',          'ACTIVATION'],
  ['76', 'Bank case management',                     'OPERATIONS'],
  ['77', 'Bank-reported resolution',                 'OPERATIONS'],
  ['78', 'Post-live watch',                          'OPERATIONS'],
  ['79', 'Zero silent failure',                      'OPERATIONS'],
  ['80', 'Production transaction observation',       'OPERATIONS'],
  ['81', 'Continuous reconciliation',                'OPERATIONS'],
  ['82', 'Evidence access attestation',              'OPERATIONS'],
  ['83', 'Bank capability change watch',             'OPERATIONS'],
  ['84', 'Evidence source health',                   'OPERATIONS'],
  ['85', 'Rate-limit governor',                      'OPERATIONS'],
  ['86', 'Data minimisation',                        'OPERATIONS'],
  ['87', 'Operational ownership',                    'OPERATIONS'],
  ['88', 'No orphaned exceptions',                   'OPERATIONS'],
  ['89', 'Delivery finality certificate',            'REPORTING'],
  ['90', 'Production evidence package',              'REPORTING'],
  ['91', 'Machine-readable manifest',                'REPORTING'],
  ['92', 'Bank status report',                       'REPORTING'],
  ['93', 'Region status report',                     'REPORTING'],
  ['94', 'Global status',                            'REPORTING'],
  ['95', 'Final self-audit',                         'REPORTING'],
  ['96', 'Final production report',                  'REPORTING'],
  ['97', 'Terminal state',                           'REPORTING'],
  ['98', 'Blocked completion',                       'REPORTING'],
  ['99', 'Continuous OmegaFinal',                    'CONTINUOUS'],
] as const;

export const OMEGAFINAL_TERMINAL_FLAGS = [
  'OMEGAFINAL_PRODUCTION_VERIFIED',
  'GENESIS_FINALISED',
  'GENESIS_SEALED',
  'ETERNAL_SEAL_VERIFIED',
  'CORE_VERIFIED',
  'REGIONS_VERIFIED',
  'BANKS_INDEPENDENTLY_CLASSIFIED',
  'LEDGERS_RECONCILED',
  'EVIDENCE_VERIFIED',
  'FLIGHT_RECORDER_VERIFIED',
  'DELIVERY_FINALITY_READY',
  'OBSERVABILITY_READY',
  'SECURITY_VERIFIED',
  'DR_VERIFIED',
  'PRODUCTION_DATA_AUTHORITY_VERIFIED',
] as const;

export const OMEGAFINAL_STATE_VOCABULARY = [
  'EXISTS_IN_CODE',
  'DEPLOYED',
  'RUNNING',
  'CONNECTED',
  'AUTHENTICATED',
  'AUTHORISED',
  'OBSERVABLE',
  'RECONCILED',
  'VERIFIED',
  'PRODUCTION_READY',
  'BANK_SIDE_VERIFIED',
  'LIVE',
] as const;

export type OmegaFinalPhaseResult = {
  phaseId: string;
  title: string;
  phaseClass: OmegaFinalPhaseClass;
  status: 'CONTROL_REGISTERED' | 'EVIDENCED';
  classification: 'SOURCE_DOCUMENT_CONTROL';
  independentlyVerified: boolean;
  evidenceDigest?: string;
  evidenceDetail?: string;
};

export type OmegaFinalTerminalFlagStatus = 'NOT_CLAIMED' | 'VERIFIED';

export type OmegaFinalTerminalFlagEvidence = {
  flag: (typeof OMEGAFINAL_TERMINAL_FLAGS)[number];
  status: OmegaFinalTerminalFlagStatus;
  evidenceStatus:
    | 'VERIFIED'
    | 'NO_EVIDENCE_SUPPLIED'
    | 'EVIDENCE_NOT_FOUND'
    | 'ATTESTATION_MISMATCH';
  evidenceDigest?: string;
  detail: string;
};

export type OmegaFinalProductionLiveRunbookResult = {
  status: 'COMPLETED';
  message: string;
  runbookId: typeof OMEGAFINAL_FULL_PRODUCTION_LIVE_RUNBOOK_ID;
  correlationId: string;
  executedAt: string;
  verificationOnly: true;
  executionStatus: 'COMPLETE_RUNBOOK_CONTROL_REGISTER_EXECUTED';
  registeredDocumentMatched: true;
  verificationScope: 'COMPLETE_142_PHASE_PRODUCTION_LIVE_CONTROL_REGISTER';
  sourceDocument: typeof OMEGAFINAL_SOURCE_DOCUMENT;
  phaseCount: 142;
  phases: OmegaFinalPhaseResult[];
  evidencedPhaseCount: number;
  stateVocabulary: typeof OMEGAFINAL_STATE_VOCABULARY;
  terminalState: {
    target: 'OMEGAFINAL_PRODUCTION_VERIFIED';
    claimed: boolean;
    flags: Record<(typeof OMEGAFINAL_TERMINAL_FLAGS)[number], OmegaFinalTerminalFlagStatus>;
    flagEvidence: OmegaFinalTerminalFlagEvidence[];
    verifiedFlagCount: number;
    note: string;
  };
  delegatedExecution: {
    performsDiscovery: false;
    deploysServices: false;
    finalisesOrSealsGenesis: false;
    executesEternalSeal: false;
    activatesBanksOrRegions: false;
    movesMoney: false;
    note: string;
  };
  limitations: string[];
};

type VerifyOptions = {
  documentEvidence: OmegaFinalDocumentEvidence;
  correlationId: string;
  terminalEvidence?: Record<string, string>;
  phaseEvidence?: Record<string, string>;
};

function normalizeSha256(value: unknown): string {
  if (typeof value !== 'string' || !/^[a-fA-F0-9]{64}$/.test(value.trim())) {
    throw new Error('documentEvidence.sha256 must be a 64-character hexadecimal SHA-256 digest');
  }
  return value.trim().toLowerCase();
}

const PHASE_VERDICT_VALUES = ['PASS', 'PASSED', 'COMPLETED', 'VERIFIED'] as const;
const TERMINAL_VERDICT_VALUES = ['VERIFIED'] as const;

function evaluatePhaseEvidence(
  phaseId: string,
  digestHex: string
): { evidenced: boolean; independentlyVerified: boolean; detail: string } {
  const verified = verifyEvidenceArtifact(digestHex);
  if (
    artifactAttests(
      verified.artifact,
      'phaseId',
      phaseId,
      PHASE_VERDICT_VALUES
    )
  ) {
    return {
      evidenced: true,
      independentlyVerified: verified.artifact['independentlyVerified'] === true,
      detail: `sealed evidence ${digestHex.slice(0, 16)}… verified byte-exact and attests phase ${phaseId}`,
    };
  }
  return {
    evidenced: false,
    independentlyVerified: false,
    detail: `sealed evidence ${digestHex.slice(0, 16)}… verified byte-exact but does not attest phase ${phaseId} — control remains CONTROL_REGISTERED`,
  };
}

function evaluateTerminalFlag(
  flag: (typeof OMEGAFINAL_TERMINAL_FLAGS)[number],
  terminalEvidence: Record<string, string>
): OmegaFinalTerminalFlagEvidence {
  const digestHex = terminalEvidence[flag];
  if (!digestHex) {
    return {
      flag,
      status: 'NOT_CLAIMED',
      evidenceStatus: 'NO_EVIDENCE_SUPPLIED',
      detail: 'no sealed evidence digest supplied for this flag',
    };
  }
  try {
    const verified = verifyEvidenceArtifact(digestHex);
    if (
      artifactAttests(verified.artifact, 'terminalFlag', flag, TERMINAL_VERDICT_VALUES)
    ) {
      return {
        flag,
        status: 'VERIFIED',
        evidenceStatus: 'VERIFIED',
        evidenceDigest: digestHex,
        detail: `sealed evidence ${digestHex.slice(0, 16)}… verified byte-exact and attests ${flag}=VERIFIED`,
      };
    }
    return {
      flag,
      status: 'NOT_CLAIMED',
      evidenceStatus: 'ATTESTATION_MISMATCH',
      evidenceDigest: digestHex,
      detail: `evidence ${digestHex.slice(0, 16)}… verified byte-exact but does not attest ${flag}=VERIFIED — flag remains NOT_CLAIMED`,
    };
  } catch (error) {
    if (error instanceof EvidenceNotFoundError) {
      return {
        flag,
        status: 'NOT_CLAIMED',
        evidenceStatus: 'EVIDENCE_NOT_FOUND',
        evidenceDigest: digestHex,
        detail: `declared evidence digest ${digestHex.slice(0, 16)}… is absent from the evidence store — flag remains NOT_CLAIMED`,
      };
    }
    throw error;
  }
}

export function verifyOmegaFinalProductionLiveDocument(
  options: VerifyOptions
): OmegaFinalProductionLiveRunbookResult {
  const { documentEvidence, correlationId } = options;
  const terminalEvidence = options.terminalEvidence ?? {};
  const phaseEvidence = options.phaseEvidence ?? {};
  const observedSha256 = normalizeSha256(documentEvidence.sha256);

  if (documentEvidence.fileName !== OMEGAFINAL_SOURCE_DOCUMENT.fileName) {
    throw new Error(`documentEvidence.fileName must be ${OMEGAFINAL_SOURCE_DOCUMENT.fileName}`);
  }
  if (observedSha256 !== OMEGAFINAL_SOURCE_DOCUMENT.sha256) {
    throw new Error('documentEvidence.sha256 does not match the registered source document');
  }
  if (documentEvidence.sizeBytes !== OMEGAFINAL_SOURCE_DOCUMENT.sizeBytes) {
    throw new Error('documentEvidence.sizeBytes does not match the registered source document');
  }
  if (documentEvidence.lastModifiedUtc !== OMEGAFINAL_SOURCE_DOCUMENT.lastModifiedUtc) {
    throw new Error('documentEvidence.lastModifiedUtc does not match the registered source document');
  }

  const unknownFlags = Object.keys(terminalEvidence).filter(
    (flag) => !(OMEGAFINAL_TERMINAL_FLAGS as readonly string[]).includes(flag)
  );
  if (unknownFlags.length > 0) {
    throw new Error(`terminalEvidence contains unknown flags: ${unknownFlags.join(', ')}`);
  }
  const knownPhaseIds = new Set<string>(OMEGAFINAL_PHASES.map(([phaseId]) => phaseId));
  const unknownPhases = Object.keys(phaseEvidence).filter((id) => !knownPhaseIds.has(id));
  if (unknownPhases.length > 0) {
    throw new Error(`phaseEvidence contains unknown phaseIds: ${unknownPhases.join(', ')}`);
  }
  for (const [key, digest] of Object.entries(terminalEvidence)) {
    normalizeEvidenceDigest(digest, `terminalEvidence.${key}`);
  }
  for (const [key, digest] of Object.entries(phaseEvidence)) {
    normalizeEvidenceDigest(digest, `phaseEvidence.${key}`);
  }

  const flagEvidence = OMEGAFINAL_TERMINAL_FLAGS.map((flag) =>
    evaluateTerminalFlag(flag, terminalEvidence)
  );
  const flags = Object.fromEntries(
    flagEvidence.map((outcome) => [outcome.flag, outcome.status])
  ) as Record<(typeof OMEGAFINAL_TERMINAL_FLAGS)[number], OmegaFinalTerminalFlagStatus>;
  const verifiedFlagCount = flagEvidence.filter(
    (outcome) => outcome.status === 'VERIFIED'
  ).length;
  // The target is claimed only when every terminal flag carries its own
  // byte-exact sealed VERIFIED attestation — anything less is NOT_CLAIMED.
  const claimed = verifiedFlagCount === OMEGAFINAL_TERMINAL_FLAGS.length;

  const phases = OMEGAFINAL_PHASES.map(([phaseId, title, phaseClass]) => {
    const digest = phaseEvidence[phaseId];
    if (!digest) {
      return {
        phaseId,
        title,
        phaseClass,
        status: 'CONTROL_REGISTERED' as const,
        classification: 'SOURCE_DOCUMENT_CONTROL' as const,
        independentlyVerified: false,
      };
    }
    const evaluation = evaluatePhaseEvidence(phaseId, normalizeEvidenceDigest(digest, `phaseEvidence.${phaseId}`));
    return {
      phaseId,
      title,
      phaseClass,
      status: evaluation.evidenced ? ('EVIDENCED' as const) : ('CONTROL_REGISTERED' as const),
      classification: 'SOURCE_DOCUMENT_CONTROL' as const,
      independentlyVerified: evaluation.independentlyVerified,
      evidenceDigest: digest,
      evidenceDetail: evaluation.detail,
    };
  });
  const evidencedPhaseCount = phases.filter((phase) => phase.status === 'EVIDENCED').length;

  return {
    status: 'COMPLETED',
    message:
      'The complete OmegaFinal full production live control register executed across all 142 ' +
      'phases — including the mandatory production data convergence amendment (PostgreSQL → SQL ' +
      'authority cutover, reconciliation and Genesis rebase) — and is bound to the registered ' +
      'source document. This run registers the control surface and evaluates supplied sealed ' +
      `evidence: ${evidencedPhaseCount}/142 phases evidenced, ${verifiedFlagCount}/` +
      `${OMEGAFINAL_TERMINAL_FLAGS.length} terminal flags verified, ` +
      `OMEGAFINAL_PRODUCTION_VERIFIED ${claimed ? 'CLAIMED' : 'NOT claimed'}. No Azure ` +
      'discovery, deployment, data migration, authority cutover, Genesis finalisation or seal, ' +
      'Eternal Seal execution, or bank/regional activation was performed. Genesis may never be ' +
      'finalised or sealed against a datastore scheduled for replacement. Each state-changing ' +
      'phase remains delegated to its own gated runbook under confirmation phrase, RS256 ' +
      'approval envelope, PNR preflight and the kill-switch.',
    runbookId: OMEGAFINAL_FULL_PRODUCTION_LIVE_RUNBOOK_ID,
    correlationId,
    executedAt: new Date().toISOString(),
    verificationOnly: true,
    executionStatus: 'COMPLETE_RUNBOOK_CONTROL_REGISTER_EXECUTED',
    registeredDocumentMatched: true,
    verificationScope: 'COMPLETE_142_PHASE_PRODUCTION_LIVE_CONTROL_REGISTER',
    sourceDocument: OMEGAFINAL_SOURCE_DOCUMENT,
    phaseCount: 142,
    phases,
    evidencedPhaseCount,
    stateVocabulary: OMEGAFINAL_STATE_VOCABULARY,
    terminalState: {
      target: 'OMEGAFINAL_PRODUCTION_VERIFIED',
      claimed,
      flags,
      flagEvidence,
      verifiedFlagCount,
      note: claimed
        ? 'All fifteen terminal flags carry byte-exact sealed VERIFIED attestations; the register reports the evidenced state without manufacturing it.'
        : 'Terminal state is never manufactured. OMEGAFINAL_PRODUCTION_VERIFIED and every ' +
          'evidenced flag require byte-exact sealed artifacts that attest the flag as VERIFIED; ' +
          'flags without attesting evidence remain NOT_CLAIMED.',
    },
    delegatedExecution: {
      performsDiscovery: false,
      deploysServices: false,
      finalisesOrSealsGenesis: false,
      executesEternalSeal: false,
      activatesBanksOrRegions: false,
      movesMoney: false,
      note:
        'Discovery, deployment, Genesis, Eternal Seal and activation steps named by the register ' +
        'execute only through their own registered gated runbooks and approved change processes.',
    },
    limitations: [
      'The handler executes the control register but performs no live Azure, Kubernetes, Service Bus, bank or ledger discovery.',
      'Registration is not evidence that any OmegaFinal component is deployed, running, connected, authorised or reconciled.',
      'No terminal state (OMEGAFINAL_PRODUCTION_VERIFIED, GENESIS_FINALISED, GENESIS_SEALED, ETERNAL_SEAL_VERIFIED, PRODUCTION_DATA_AUTHORITY_VERIFIED or any companion flag) is claimed by this execution.',
      'Amendment A1-A42: GENESIS_FINALISED / GENESIS_SEALED additionally require PRODUCTION_DATA_AUTHORITY_VERIFIED — a completed PostgreSQL→SQL migration, source/target + financial reconciliation PASS, application cutover, SQL-only validation, zero unexpected Postgres dependencies and Postgres quarantine — all evidenced by delegated gated runbooks, not asserted here.',
      'Bank capability, evidence and operations-messaging states remain UNKNOWN until independently proven per bank.',
      'Terminal flags upgrade to VERIFIED only from sealed evidence artifacts that hash byte-exact against the supplied digest and explicitly attest the flag; declared digests that do not match fail closed.',
      'Live executor deployment of this registration remains unverified until a governed image rollout and registry query provide receipts.',
    ],
  };
}
