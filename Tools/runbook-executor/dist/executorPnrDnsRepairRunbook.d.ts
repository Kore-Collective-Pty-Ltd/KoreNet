import { z } from 'zod';
import { ApprovalEnvelope, TrustedAuthority } from './approvalEnvelope';
declare const parametersSchema: z.ZodObject<{
    execute: z.ZodDefault<z.ZodBoolean>;
    expectedClusterUid: z.ZodString;
    expectedDeploymentUid: z.ZodString;
    expectedResourceVersion: z.ZodString;
    expectedSpecSha256: z.ZodString;
    expectedImage: z.ZodString;
    bundleSha256: z.ZodString;
    emptyEvidenceBundle: z.ZodString;
    exportCorrelationId: z.ZodString;
    executionQuiesced: z.ZodLiteral<true>;
    recoveryCopyVerified: z.ZodLiteral<true>;
    executionIntentObject: z.ZodObject<{
        runbookId: z.ZodLiteral<"RB-EXECUTOR-PNR-DNS-REPAIR-001">;
        requestedAction: z.ZodLiteral<"REPAIR_EXECUTOR_PNR_DNS_ONLY">;
        movesMoney: z.ZodLiteral<false>;
        verificationOnly: z.ZodLiteral<false>;
    }, "strict", z.ZodTypeAny, {
        runbookId: "RB-EXECUTOR-PNR-DNS-REPAIR-001";
        requestedAction: "REPAIR_EXECUTOR_PNR_DNS_ONLY";
        verificationOnly: false;
        movesMoney: false;
    }, {
        runbookId: "RB-EXECUTOR-PNR-DNS-REPAIR-001";
        requestedAction: "REPAIR_EXECUTOR_PNR_DNS_ONLY";
        verificationOnly: false;
        movesMoney: false;
    }>;
}, "strict", z.ZodTypeAny, {
    executionIntentObject: {
        runbookId: "RB-EXECUTOR-PNR-DNS-REPAIR-001";
        requestedAction: "REPAIR_EXECUTOR_PNR_DNS_ONLY";
        verificationOnly: false;
        movesMoney: false;
    };
    execute: boolean;
    expectedClusterUid: string;
    expectedDeploymentUid: string;
    expectedResourceVersion: string;
    expectedSpecSha256: string;
    expectedImage: string;
    exportCorrelationId: string;
    bundleSha256: string;
    executionQuiesced: true;
    recoveryCopyVerified: true;
    emptyEvidenceBundle: string;
}, {
    executionIntentObject: {
        runbookId: "RB-EXECUTOR-PNR-DNS-REPAIR-001";
        requestedAction: "REPAIR_EXECUTOR_PNR_DNS_ONLY";
        verificationOnly: false;
        movesMoney: false;
    };
    expectedClusterUid: string;
    expectedDeploymentUid: string;
    expectedResourceVersion: string;
    expectedSpecSha256: string;
    expectedImage: string;
    exportCorrelationId: string;
    bundleSha256: string;
    executionQuiesced: true;
    recoveryCopyVerified: true;
    emptyEvidenceBundle: string;
    execute?: boolean | undefined;
}>;
type Parameters = z.infer<typeof parametersSchema>;
type Resource = {
    metadata: Record<string, unknown>;
    spec: Record<string, unknown>;
    status: Record<string, unknown>;
};
type EvidenceParameters = Pick<Parameters, 'emptyEvidenceBundle' | 'bundleSha256' | 'exportCorrelationId' | 'expectedDeploymentUid' | 'expectedResourceVersion' | 'expectedImage'>;
export declare function verifyExecutorDnsHandoff(envelope: ApprovalEnvelope, parameters: Record<string, unknown>, correlationId: string, authorities: readonly TrustedAuthority[], now?: number): void;
export declare function verifyExecutorConfigurationHandoff(expectedRunbookId: string, envelope: ApprovalEnvelope, parameters: Record<string, unknown>, correlationId: string, authorities: readonly TrustedAuthority[], now?: number): void;
export type DnsRepairDependencies = {
    kube: (args: string[], input?: string) => string;
    authorize: () => void;
    preflight: (url: string) => Promise<void>;
    audit: (event: string, status: string) => Promise<void>;
};
type Result = {
    status: 'COMPLETED' | 'ACCEPTED' | 'FAILED';
    exitCode: number;
    stdoutTail: string;
    stderrTail: string;
};
export declare function verifyExecutorConfigurationEvidence(deploymentInput: unknown, parameters: EvidenceParameters, kube: DnsRepairDependencies['kube']): void;
export declare function executorDnsRepairJob(correlationId: string, parameters: Record<string, unknown>, envelope: ApprovalEnvelope, deployment: Resource): Record<string, unknown>;
export declare function dispatchExecutorPnrDnsRepair(correlationId: string, confirmationPhrase: string, parameters: Record<string, unknown>, envelope: ApprovalEnvelope, dependencies: DnsRepairDependencies, detached?: boolean): Promise<Result>;
export declare function withExecutorPatchInput<Result>(args: string[], input: string | undefined, invoke: (commandArgs: string[], stdin: string | undefined) => Result): Result;
export declare function executorDnsKube(args: string[], input?: string): string;
export declare function executorDnsPreflight(url: string): Promise<void>;
export declare function runExecutorDnsWorker(): Promise<void>;
export {};
//# sourceMappingURL=executorPnrDnsRepairRunbook.d.ts.map