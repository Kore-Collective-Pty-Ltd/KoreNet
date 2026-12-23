export declare const OMEGAFINAL_FULL_PRODUCTION_LIVE_RUNBOOK_ID = "RB-OMEGAFINAL-FULL-PRODUCTION-LIVE-001";
export declare const OMEGAFINAL_SOURCE_DOCUMENT: {
    readonly fileName: "omegafinal-full-production-live-runbook.md";
    readonly repositoryPath: "OMEGAFINAL-LIBRARY/01_RUNBOOKS/omegafinal-full-production-live-runbook.md";
    readonly sha256: "785037a5a978bca3c83ce641f9dae476de26f6c1f1dbea54827b02157e676338";
    readonly sizeBytes: 40841;
    readonly lastModifiedUtc: "2026-10-02T18:47:23.3900298Z";
    readonly documentCorrelationId: "omegafinal-full-production-live-runbook-20261002";
};
export type OmegaFinalDocumentEvidence = {
    fileName: string;
    sha256: string;
    sizeBytes: number;
    lastModifiedUtc: string;
};
export type OmegaFinalPhaseClass = 'DISCOVERY' | 'ANALYSIS' | 'GATE' | 'BASELINE' | 'CONVERGENCE' | 'DEPLOYMENT' | 'DATA_CONVERGENCE' | 'LEDGER_EVIDENCE' | 'GENESIS' | 'BANK' | 'REGIONAL' | 'RESILIENCE' | 'ASSURANCE' | 'ACTIVATION' | 'OPERATIONS' | 'REPORTING' | 'CONTINUOUS';
export declare const OMEGAFINAL_PHASES: readonly [readonly ["0", "Mandatory automatic discovery", "DISCOVERY"], readonly ["0A", "Repository inventory", "DISCOVERY"], readonly ["0B", "Infrastructure-as-code discovery", "DISCOVERY"], readonly ["0C", "Azure actual-state inventory", "DISCOVERY"], readonly ["0D", "AKS / Kubernetes discovery", "DISCOVERY"], readonly ["0E", "Messaging discovery", "DISCOVERY"], readonly ["0F", "Data estate discovery", "DISCOVERY"], readonly ["0G", "Identity / Key Vault discovery", "DISCOVERY"], readonly ["0H", "Network discovery", "DISCOVERY"], readonly ["0I", "Bank Agent discovery", "DISCOVERY"], readonly ["0J", "Bank capability discovery", "DISCOVERY"], readonly ["0K", "Bank evidence discovery", "DISCOVERY"], readonly ["0L", "Bank operations discovery", "DISCOVERY"], readonly ["0M", "Ledger discovery", "DISCOVERY"], readonly ["0N", "Identifier graph", "DISCOVERY"], readonly ["0O", "Genesis Block 07 discovery", "DISCOVERY"], readonly ["0P", "Eternal Seal discovery", "DISCOVERY"], readonly ["0Q", "Regional discovery", "DISCOVERY"], readonly ["0R", "Observability discovery", "DISCOVERY"], readonly ["0S", "Delivery finality discovery", "DISCOVERY"], readonly ["0T", "Security discovery", "DISCOVERY"], readonly ["0U", "DR discovery", "DISCOVERY"], readonly ["0V", "Legacy / duplication discovery", "DISCOVERY"], readonly ["0W", "Discovery output", "DISCOVERY"], readonly ["0X", "Discovery snapshot", "DISCOVERY"], readonly ["0Y", "Existing discovery reuse", "DISCOVERY"], readonly ["0Z", "Discovery failure handling", "DISCOVERY"], readonly ["1", "Actual-to-target gap analysis", "ANALYSIS"], readonly ["2", "Dependency graph", "ANALYSIS"], readonly ["3", "Production blocker gate", "GATE"], readonly ["4", "Freeze baseline", "BASELINE"], readonly ["5", "Backup / recovery checkpoint", "BASELINE"], readonly ["6", "Code convergence", "CONVERGENCE"], readonly ["7", "Infrastructure convergence", "CONVERGENCE"], readonly ["8", "Security / identity convergence", "CONVERGENCE"], readonly ["9", "Deploy core OmegaFinal services", "DEPLOYMENT"], readonly ["10", "Service Bus / event fabric", "DEPLOYMENT"], readonly ["11", "Bank operations messaging", "DEPLOYMENT"], readonly ["12", "Bank evidence gateway", "DEPLOYMENT"], readonly ["13", "Evidence access onboarding", "DEPLOYMENT"], readonly ["14", "Read-only evidence validation", "DEPLOYMENT"], readonly ["15", "Ledger convergence", "LEDGER_EVIDENCE"], readonly ["16", "Flight recorder", "LEDGER_EVIDENCE"], readonly ["17", "Transaction twin", "LEDGER_EVIDENCE"], readonly ["18", "Evidence authority", "LEDGER_EVIDENCE"], readonly ["19", "Delivery finality", "LEDGER_EVIDENCE"], readonly ["20", "Balance / hold awareness", "LEDGER_EVIDENCE"], readonly ["21", "Missing evidence resolver", "LEDGER_EVIDENCE"], readonly ["22", "Evidence vault", "LEDGER_EVIDENCE"], readonly ["DC0", "Datastore discovery (OmegaFinalDataEstateInventory)", "DATA_CONVERGENCE"], readonly ["DC1", "Production data dependency graph", "DATA_CONVERGENCE"], readonly ["DC2", "Data authority classification", "DATA_CONVERGENCE"], readonly ["DC3", "ProductionDataAuthorityRegistry", "DATA_CONVERGENCE"], readonly ["DC4", "SQL target readiness validation", "DATA_CONVERGENCE"], readonly ["DC5", "Schema compatibility + identifier immutability", "DATA_CONVERGENCE"], readonly ["DC6", "Pre-migration data quality + proof", "DATA_CONVERGENCE"], readonly ["DC7", "Verified PostgreSQL backup", "DATA_CONVERGENCE"], readonly ["DC8", "PostgreSQL → SQL migration", "DATA_CONVERGENCE"], readonly ["DC9", "Source/target + financial reconciliation", "DATA_CONVERGENCE"], readonly ["DC10", "Application cutover", "DATA_CONVERGENCE"], readonly ["DC11", "SQL-only validation", "DATA_CONVERGENCE"], readonly ["DC12", "Postgres quarantine + dependency watcher", "DATA_CONVERGENCE"], readonly ["DC13", "OmegaFinal post-SQL reconciliation", "DATA_CONVERGENCE"], readonly ["DC14", "PRODUCTION_DATA_AUTHORITY_VERIFIED gate", "GATE"], readonly ["DC15", "Genesis rediscovery + SQL reconciliation", "DATA_CONVERGENCE"], readonly ["23", "Genesis pre-finality audit", "GENESIS"], readonly ["24", "Genesis reconciliation", "GENESIS"], readonly ["25", "Genesis finalisation", "GENESIS"], readonly ["26", "Genesis seal", "GENESIS"], readonly ["27", "Eternal Seal", "GENESIS"], readonly ["28", "Genesis / seal immutability watch", "GENESIS"], readonly ["29", "Bank Agent deployment", "BANK"], readonly ["30", "Bank Agent readiness", "BANK"], readonly ["31", "Bank execution capability", "BANK"], readonly ["32", "Bank evidence validation", "BANK"], readonly ["33", "Bank ops validation", "BANK"], readonly ["34", "Bank readiness vector", "BANK"], readonly ["35", "Bank classification", "BANK"], readonly ["36", "Regional deployment plan", "REGIONAL"], readonly ["37", "Regional deployment", "REGIONAL"], readonly ["38", "Global service discovery", "REGIONAL"], readonly ["39", "Data replication", "REGIONAL"], readonly ["40", "Multi-region failover", "REGIONAL"], readonly ["41", "DR validation", "RESILIENCE"], readonly ["42", "Correspondent observability", "ASSURANCE"], readonly ["43", "Suspense / repair", "ASSURANCE"], readonly ["44", "Push + pull evidence", "ASSURANCE"], readonly ["45", "Evidence freshness", "ASSURANCE"], readonly ["46", "Data quality", "ASSURANCE"], readonly ["47", "Value conservation", "ASSURANCE"], readonly ["48", "Decimal / currency safety", "ASSURANCE"], readonly ["49", "Time integrity", "ASSURANCE"], readonly ["50", "Event ordering", "ASSURANCE"], readonly ["51", "Idempotency", "ASSURANCE"], readonly ["52", "Financial effect ID", "ASSURANCE"], readonly ["53", "Duplicate value guard", "ASSURANCE"], readonly ["54", "Financial effect lock", "ASSURANCE"], readonly ["55", "Return / reversal model", "ASSURANCE"], readonly ["56", "Safe mode", "ASSURANCE"], readonly ["57", "Bank circuit breaker", "ASSURANCE"], readonly ["58", "Monitor the monitors", "ASSURANCE"], readonly ["59", "Assurance observer", "ASSURANCE"], readonly ["60", "Assurance supervisor", "ASSURANCE"], readonly ["61", "KRPT triggers", "ASSURANCE"], readonly ["62", "Non-value test matrix", "ASSURANCE"], readonly ["63", "Delivery finality tests", "ASSURANCE"], readonly ["64", "Failure testing", "ASSURANCE"], readonly ["65", "Replay verification", "ASSURANCE"], readonly ["66", "Security gate", "GATE"], readonly ["67", "Observability gate", "GATE"], readonly ["68", "Pre-live reconciliation", "GATE"], readonly ["69", "Pre-live assurance", "GATE"], readonly ["70", "Fresh discovery before live", "GATE"], readonly ["71", "Final go / no-go", "GATE"], readonly ["72", "Production activation", "ACTIVATION"], readonly ["73", "Bank-by-bank activation", "ACTIVATION"], readonly ["74", "Regional activation", "ACTIVATION"], readonly ["75", "Protected transaction assurance", "ACTIVATION"], readonly ["76", "Bank case management", "OPERATIONS"], readonly ["77", "Bank-reported resolution", "OPERATIONS"], readonly ["78", "Post-live watch", "OPERATIONS"], readonly ["79", "Zero silent failure", "OPERATIONS"], readonly ["80", "Production transaction observation", "OPERATIONS"], readonly ["81", "Continuous reconciliation", "OPERATIONS"], readonly ["82", "Evidence access attestation", "OPERATIONS"], readonly ["83", "Bank capability change watch", "OPERATIONS"], readonly ["84", "Evidence source health", "OPERATIONS"], readonly ["85", "Rate-limit governor", "OPERATIONS"], readonly ["86", "Data minimisation", "OPERATIONS"], readonly ["87", "Operational ownership", "OPERATIONS"], readonly ["88", "No orphaned exceptions", "OPERATIONS"], readonly ["89", "Delivery finality certificate", "REPORTING"], readonly ["90", "Production evidence package", "REPORTING"], readonly ["91", "Machine-readable manifest", "REPORTING"], readonly ["92", "Bank status report", "REPORTING"], readonly ["93", "Region status report", "REPORTING"], readonly ["94", "Global status", "REPORTING"], readonly ["95", "Final self-audit", "REPORTING"], readonly ["96", "Final production report", "REPORTING"], readonly ["97", "Terminal state", "REPORTING"], readonly ["98", "Blocked completion", "REPORTING"], readonly ["99", "Continuous OmegaFinal", "CONTINUOUS"]];
export declare const OMEGAFINAL_TERMINAL_FLAGS: readonly ["OMEGAFINAL_PRODUCTION_VERIFIED", "GENESIS_FINALISED", "GENESIS_SEALED", "ETERNAL_SEAL_VERIFIED", "CORE_VERIFIED", "REGIONS_VERIFIED", "BANKS_INDEPENDENTLY_CLASSIFIED", "LEDGERS_RECONCILED", "EVIDENCE_VERIFIED", "FLIGHT_RECORDER_VERIFIED", "DELIVERY_FINALITY_READY", "OBSERVABILITY_READY", "SECURITY_VERIFIED", "DR_VERIFIED", "PRODUCTION_DATA_AUTHORITY_VERIFIED"];
export declare const OMEGAFINAL_STATE_VOCABULARY: readonly ["EXISTS_IN_CODE", "DEPLOYED", "RUNNING", "CONNECTED", "AUTHENTICATED", "AUTHORISED", "OBSERVABLE", "RECONCILED", "VERIFIED", "PRODUCTION_READY", "BANK_SIDE_VERIFIED", "LIVE"];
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
    evidenceStatus: 'VERIFIED' | 'NO_EVIDENCE_SUPPLIED' | 'EVIDENCE_NOT_FOUND' | 'ATTESTATION_MISMATCH';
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
export declare function verifyOmegaFinalProductionLiveDocument(options: VerifyOptions): OmegaFinalProductionLiveRunbookResult;
export {};
//# sourceMappingURL=omegaFinalProductionLiveRunbookHandler.d.ts.map