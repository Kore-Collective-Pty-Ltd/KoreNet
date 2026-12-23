import { type ApprovalEnvelope, type ApprovalNonceStore, type TrustedAuthority } from './approvalEnvelope';
import type { ApprovalReceiptSigner } from './approvalAcceptanceReceipt';
import { type PreflightConfig } from './pnrPreflight';
import { type AsyncProcessResult } from './asyncProcess';
export declare const FNB_WORKER_ROLLOUT_ID = "RB-FNB-LEDGER-SYNC-WORKER-ROLLOUT-001";
export declare const FNB_WORKER_IMAGE = "korenetsacr.azurecr.io/fnb-agent-node@sha256:950015796213012942511a31ebac1172089a7febd0a9da55f4b05f8d4d45a4af";
export type FnbWorkerRolloutReport = {
    correlationId: string;
    causationId: string;
    tenantId: string;
    runbookId: string;
    eventType: string;
    timestampUtc: string;
    severity: 'LOW' | 'HIGH';
    outcome: string;
    image: string;
    financialExecution: false;
};
type Report = FnbWorkerRolloutReport;
export declare function dispatchLocalFnbWorkerRollout(input: unknown, correlationId: string, confirmationPhrase: string, envelope: ApprovalEnvelope, dependencies: {
    env: NodeJS.ProcessEnv;
    report(event: Report): Promise<void>;
    preflight: PreflightConfig;
    currentAuthorities(): Promise<readonly TrustedAuthority[]>;
    nonceStore: ApprovalNonceStore;
    receiptSigner: ApprovalReceiptSigner;
}): Promise<AsyncProcessResult>;
export declare function dispatchFnbWorkerRollout(input: unknown, correlationId: string, confirmationPhrase: string, dependencies: {
    env: NodeJS.ProcessEnv;
    report(event: Report): Promise<void>;
}): Promise<AsyncProcessResult>;
export {};
//# sourceMappingURL=fnbWorkerRolloutRunbook.d.ts.map