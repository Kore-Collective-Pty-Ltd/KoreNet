import { z } from 'zod';
import { type ApprovalEnvelope, type ApprovalNonceStore } from './approvalEnvelope';
import type { ApprovalReceiptSigner } from './approvalAcceptanceReceipt';
import type { ExecutorPersistence } from './executorPersistence';
import { type PreflightDecision } from './pnrPreflight';
export declare const REGISTRY_SHAPE_RECOVERY_RUNBOOK_ID = "RB-TRUSTED-AUTHORITY-REGISTRY-SHAPE-RECOVER-001";
export declare const REGISTRY_SHAPE_RECOVERY_SECRET = "KORENET-TRUSTED-AUTHORITY-REGISTRY-JSON";
export declare const REGISTRY_SHAPE_RECOVERY_VAULT = "https://koreconfigsa.vault.azure.net";
export declare const registryShapeRecoveryRequestSchema: z.ZodObject<{
    expectedVersion: z.ZodString;
    expectedSourceSha256: z.ZodString;
    expectedAuthoritySetSha256: z.ZodString;
    tenantId: z.ZodString;
    causationId: z.ZodString;
    idempotencyId: z.ZodString;
    execute: z.ZodDefault<z.ZodBoolean>;
    executionIntentObject: z.ZodObject<{
        runbookId: z.ZodLiteral<"RB-TRUSTED-AUTHORITY-REGISTRY-SHAPE-RECOVER-001">;
        requestedAction: z.ZodLiteral<"RECOVER_TRUSTED_AUTHORITY_REGISTRY_ARRAY_SHAPE">;
    }, "strict", z.ZodTypeAny, {
        runbookId: "RB-TRUSTED-AUTHORITY-REGISTRY-SHAPE-RECOVER-001";
        requestedAction: "RECOVER_TRUSTED_AUTHORITY_REGISTRY_ARRAY_SHAPE";
    }, {
        runbookId: "RB-TRUSTED-AUTHORITY-REGISTRY-SHAPE-RECOVER-001";
        requestedAction: "RECOVER_TRUSTED_AUTHORITY_REGISTRY_ARRAY_SHAPE";
    }>;
}, "strict", z.ZodTypeAny, {
    executionIntentObject: {
        runbookId: "RB-TRUSTED-AUTHORITY-REGISTRY-SHAPE-RECOVER-001";
        requestedAction: "RECOVER_TRUSTED_AUTHORITY_REGISTRY_ARRAY_SHAPE";
    };
    tenantId: string;
    causationId: string;
    execute: boolean;
    idempotencyId: string;
    expectedVersion: string;
    expectedSourceSha256: string;
    expectedAuthoritySetSha256: string;
}, {
    executionIntentObject: {
        runbookId: "RB-TRUSTED-AUTHORITY-REGISTRY-SHAPE-RECOVER-001";
        requestedAction: "RECOVER_TRUSTED_AUTHORITY_REGISTRY_ARRAY_SHAPE";
    };
    tenantId: string;
    causationId: string;
    idempotencyId: string;
    expectedVersion: string;
    expectedSourceSha256: string;
    expectedAuthoritySetSha256: string;
    execute?: boolean | undefined;
}>;
export type RegistryShapeRecoveryRequest = z.infer<typeof registryShapeRecoveryRequestSchema>;
export type RegistrySnapshot = {
    version: string;
    value: string;
    enabled: boolean;
    contentType?: string;
    tags?: Record<string, string>;
    expiresOn?: Date;
    notBefore?: Date;
};
export declare function registryAuthoritySetSha256(registryJson: string): string;
export declare function planRegistryShapeRecovery(parameters: unknown, snapshot: RegistrySnapshot, trustedRegistryJson: string): {
    sourceVersion: string;
    sourceSha256: string;
    candidateSha256: string;
    authoritySetSha256: string;
    requiresWrite: boolean;
    candidateJson: string;
};
export interface RegistryRecoveryPort {
    readLatest(): Promise<RegistrySnapshot>;
    readVersion(version: string): Promise<RegistrySnapshot>;
    writeVersion(value: string, properties: RegistrySnapshot): Promise<RegistrySnapshot>;
}
export type RegistryRecoveryEvent = {
    eventType: 'registry.shape.recovery';
    correlationId: string;
    causationId: string;
    timestampUtc: string;
    severity: 'LOW' | 'HIGH';
    source: string;
    topic: 'korenet-vault-errors' | 'korenet-audit-events';
    stage: string;
    sourceVersion?: string;
    writtenVersion?: string;
    rollbackVersion?: string;
};
export type RegistryRecoveryResult = {
    runbookId: typeof REGISTRY_SHAPE_RECOVERY_RUNBOOK_ID;
    correlationId: string;
    status: 'PLAN_ONLY' | 'ALREADY_VALID' | 'RECOVERED' | 'ROLLED_BACK' | 'MANUAL_RECONCILIATION_REQUIRED';
    sourceVersion: string;
    sourceSha256: string;
    candidateSha256: string;
    authoritySetSha256: string;
    mutationAttempted: boolean;
    writtenVersion?: string;
    rollbackVersion?: string;
};
export type RegistryRecoveryServices = {
    tenantId: string;
    trustedRegistryJson: string;
    independentRegistryJson: string;
    nonceStore: ApprovalNonceStore;
    receiptSigner: ApprovalReceiptSigner;
    persistence: Pick<ExecutorPersistence, 'assertReady' | 'claimOperation' | 'putArtifact'>;
    registry: RegistryRecoveryPort;
    exclusive: <Result>(operation: () => Promise<Result>) => Promise<Result>;
    audit: {
        log(event: RegistryRecoveryEvent): void;
        publish(event: RegistryRecoveryEvent): Promise<void>;
        notify(event: RegistryRecoveryEvent): Promise<void>;
    };
    preflight?: () => Promise<PreflightDecision>;
    env?: NodeJS.ProcessEnv;
    now?: () => Date;
};
export declare function recoverRegistryArrayShape(input: {
    parameters: unknown;
    correlationId: string;
    confirmationPhrase: string;
    approval: ApprovalEnvelope;
    attestation: ApprovalEnvelope;
}, services: RegistryRecoveryServices): Promise<RegistryRecoveryResult>;
//# sourceMappingURL=trustedAuthorityRegistryShapeRecovery.d.ts.map