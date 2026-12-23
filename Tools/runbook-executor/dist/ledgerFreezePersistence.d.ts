import { Pool, type PoolClient } from './sqlFacade';
import { type ApprovalEnvelope, type ApprovalNonceStore, type TrustedAuthority } from './approvalEnvelope';
import type { ApprovalReceiptSigner } from './approvalAcceptanceReceipt';
import { type PreflightConfig } from './pnrPreflight';
import { type OwnershipBinding } from './ledgerOwnershipMapping';
export type GateRequest = {
    runbookId: string;
    confirmationPhrase: string;
    envelope: ApprovalEnvelope;
};
export interface LedgerOwnershipEvidenceVerifier {
    verify(input: {
        binding: OwnershipBinding;
        authorityId: string;
        action: string;
        parameters: Record<string, unknown>;
        client: PoolClient;
    }): Promise<void>;
    correction(input: {
        referenceSha256: string;
        binding: OwnershipBinding;
        authorityId: string;
        client: PoolClient;
    }): Promise<{
        reference: string;
        sha256: string;
        contentUtf8: string;
    }>;
}
export type FreezeDependencies = {
    authorities: readonly TrustedAuthority[];
    nonceStore: ApprovalNonceStore;
    receiptSigner: ApprovalReceiptSigner;
    preflight: PreflightConfig;
    runbookIds: {
        enrollment: string;
        release: string;
        correction: string;
    };
    evidence: LedgerOwnershipEvidenceVerifier;
    reportFailure(event: {
        correlationId: string;
        severity: 'HIGH';
        source: string;
        timestampUtc: string;
        eventType: string;
        phase: 'ROLLED_BACK' | 'UNKNOWN';
        approvalAccepted: boolean;
    }): Promise<void>;
};
export declare class LedgerFreezePersistence {
    private readonly pool;
    private readonly dependencies;
    constructor(pool: Pool, dependencies: FreezeDependencies);
    private gate;
    private transaction;
    enroll(input: unknown, gate: GateRequest): Promise<Record<string, unknown>>;
    operate(input: unknown, gate: GateRequest): Promise<Record<string, unknown>>;
    reconcile(input: unknown, authorizeRead: (request: {
        tenantId: string;
        idempotencyKey: string;
        parametersSha256: string;
        correlationId: string;
    }) => Promise<void>): Promise<{
        status: "COMMITTED";
        result: any;
        reason?: undefined;
    } | {
        status: "UNKNOWN";
        reason: string;
        result?: undefined;
    }>;
    deliverOutbox(deliver: (destination: 'EVENTBUS' | 'TEAMS', event: Record<string, unknown>) => Promise<void>): Promise<void>;
}
export declare function ledgerFreezePoolConfig(env: NodeJS.ProcessEnv): import("mssql").config;
//# sourceMappingURL=ledgerFreezePersistence.d.ts.map