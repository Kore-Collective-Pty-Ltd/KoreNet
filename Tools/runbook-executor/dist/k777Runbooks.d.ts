import { type AsyncProcessResult } from './asyncProcess';
export declare const K777_RUNBOOK_IDS: {
    readonly mapping: "RB-K777-LIVE-AZURE-MAPPING-VALIDATION-AFTER-APPROVAL";
    readonly deployShared: "RB-K777-DEPLOY-FOUNDATION-SHARED-CONTRACTS";
    readonly deployTreasury: "RB-K777-DEPLOY-TREASURY-WORKFLOW";
    readonly deployNcd: "RB-K777-DEPLOY-NCD";
    readonly deployCard: "RB-K777-DEPLOY-CARD-CONTROL";
    readonly deployPayroll: "RB-K777-DEPLOY-PAYROLL-WORKFLOW";
    readonly deployKcm1: "RB-K777-DEPLOY-KCM1";
    readonly deployKcm2: "RB-K777-DEPLOY-KCM2";
    readonly deployCrm: "RB-K777-DEPLOY-CRM-CONTROL-CENTRE";
    readonly traffic: "RB-K777-ENABLE-ONLY-VERIFIED-TRAFFIC";
    readonly publish: "RB-K777-PUBLISH-MULTI-SITE-GO-LIVE-RECEIPT";
    readonly rollback: "RB-K777-ROLLBACK";
    readonly treasuryReserve: "RB-K777-TREASURY-RESERVE";
    readonly treasuryInstruct: "RB-K777-TREASURY-INSTRUCT";
    readonly payrollReserve: "RB-K777-PAYROLL-RESERVE";
    readonly payrollRelease: "RB-K777-PAYROLL-RELEASE";
};
export declare const K777_DEPLOY_UNITS: Readonly<Record<string, string>>;
type MoneyStep = {
    artifactId: 'KORENET-TREASURY-777-WORKFLOW' | 'KORENET-PAYROLL-777-WORKFLOW';
    action: 'RESERVE' | 'INSTRUCT';
    from: string;
    to: string;
    errorTopic: 'korenet-settlement-errors' | 'korenet-payment-errors';
};
export declare const K777_MONEY_STEPS: Readonly<Record<string, MoneyStep>>;
export declare const ALL_K777_RUNBOOK_IDS: ReadonlySet<string>;
export declare function isK777RunbookId(runbookId: string): boolean;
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
export declare function k777RunbookRegistrations(isDisabled: (envName: string) => boolean): K777Registration[];
export type K777Status = 'COMPLETED' | 'FAILED' | 'RECONCILING' | 'UNKNOWN';
export type K777ReceiptRequest = {
    kind: string;
    scope: string;
    stage: string;
    status: 'PASS' | 'FAIL';
    evidence: Record<string, unknown>;
    reason?: string;
};
export type K777Step = {
    name: string;
    status: 'OK' | 'FAILED' | 'SKIPPED';
    detail: string;
};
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
export type KubeRunner = (args: string[], timeoutMs?: number) => Promise<AsyncProcessResult>;
export type HttpResponse = {
    status: number;
    body: string;
};
export type HttpClient = (url: string, init: {
    method: string;
    headers: Record<string, string>;
    body?: string;
}) => Promise<HttpResponse>;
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
export declare function defaultK777Deps(repoRoot: string, store?: {
    getRun: RunRecordReader;
    putArtifact: ArtifactWriter;
}): K777Deps;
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
export declare const K777_ADOPTION_UNITS: ReadonlySet<string>;
/**
 * SHARED, TREASURY and PAYROLL are not standalone services: the manifest's architecture
 * principle forbids duplicate sources of truth, and the workflow artifacts name the
 * sites that own them. A binding activates the shipped contract against those owners.
 */
export type K777Binding = {
    kind: 'WorkflowBinding';
    contract: 'SHARED_CONTRACTS' | 'WORKFLOW';
    artifact?: {
        file: string;
        artifactId: string;
    };
    owners: string[];
};
export type K777Entry = K777Target | K777Binding | null;
export declare const K777_BINDING_UNITS: ReadonlySet<string>;
export declare const K777_DEPLOY_TARGETS_PATH: string;
export declare const SLOT_SUFFIX = "-k777";
export declare const CANDIDATE_SERVICE_SUFFIX = "-k777-candidate";
export declare const PREVIOUS_SELECTOR_ANNOTATION = "korenet.cloud/k777-previous-selector";
export declare function loadK777Targets(repoRoot: string): Record<string, K777Entry>;
export declare function executeK777Runbook(options: {
    runbookId: string;
    parameters: Record<string, unknown>;
    correlationId: string;
    deps: K777Deps;
    isRegisteredRail: (runbookId: string) => boolean;
}): Promise<K777RunbookResult>;
export {};
//# sourceMappingURL=k777Runbooks.d.ts.map