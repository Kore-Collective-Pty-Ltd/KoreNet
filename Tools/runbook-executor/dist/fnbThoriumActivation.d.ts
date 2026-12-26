import { z } from 'zod';
import { ApprovalEnvelope } from './approvalEnvelope';
import type { ActivationPatchOperation } from './fnbR1Activation';
export declare const FNB_THORIUM_ACTIVATION_RUNBOOK_ID = "RB-FNB-THORIUM-ACTIVATION-001";
export declare const thoriumActivationParametersSchema: z.ZodObject<{
    image: z.ZodString;
    expectedDeploymentUid: z.ZodString;
    expectedResourceVersion: z.ZodString;
    expectedClusterUid: z.ZodString;
    emptyEvidenceBundle: z.ZodString;
    exportCorrelationId: z.ZodString;
    bundleSha256: z.ZodString;
    recoveryCopyVerified: z.ZodLiteral<true>;
    executionQuiesced: z.ZodLiteral<true>;
    execute: z.ZodDefault<z.ZodBoolean>;
    executionIntentObject: z.ZodObject<{
        runbookId: z.ZodLiteral<"RB-FNB-THORIUM-ACTIVATION-001">;
        requestedAction: z.ZodLiteral<"ACTIVATE_FNB_THORIUM_CONFIGURATION">;
        financialExecution: z.ZodLiteral<false>;
    }, "strict", z.ZodTypeAny, {
        runbookId: "RB-FNB-THORIUM-ACTIVATION-001";
        requestedAction: "ACTIVATE_FNB_THORIUM_CONFIGURATION";
        financialExecution: false;
    }, {
        runbookId: "RB-FNB-THORIUM-ACTIVATION-001";
        requestedAction: "ACTIVATE_FNB_THORIUM_CONFIGURATION";
        financialExecution: false;
    }>;
}, "strict", z.ZodTypeAny, {
    executionIntentObject: {
        runbookId: "RB-FNB-THORIUM-ACTIVATION-001";
        requestedAction: "ACTIVATE_FNB_THORIUM_CONFIGURATION";
        financialExecution: false;
    };
    image: string;
    execute: boolean;
    expectedClusterUid: string;
    expectedDeploymentUid: string;
    expectedResourceVersion: string;
    exportCorrelationId: string;
    bundleSha256: string;
    executionQuiesced: true;
    recoveryCopyVerified: true;
    emptyEvidenceBundle: string;
}, {
    executionIntentObject: {
        runbookId: "RB-FNB-THORIUM-ACTIVATION-001";
        requestedAction: "ACTIVATE_FNB_THORIUM_CONFIGURATION";
        financialExecution: false;
    };
    image: string;
    expectedClusterUid: string;
    expectedDeploymentUid: string;
    expectedResourceVersion: string;
    exportCorrelationId: string;
    bundleSha256: string;
    executionQuiesced: true;
    recoveryCopyVerified: true;
    emptyEvidenceBundle: string;
    execute?: boolean | undefined;
}>;
export declare function buildFnbThoriumActivation(deploymentInput: unknown, parametersInput: unknown, correlationId: string): {
    status: "PREPARED_NOT_APPLIED";
    correlationId: string;
    paymentSubmitted: false;
    image: string;
    exportCorrelationId: string;
    bundleSha256: string;
    deploymentPatch: ActivationPatchOperation[];
};
export type ThoriumActivationDependencies = {
    kube: (args: string[], input?: string) => string;
    authorize: () => void;
    preflight: (url: string) => Promise<void>;
    audit: (eventType: string, status: string) => Promise<void>;
};
export declare function buildThoriumActivationJob(deploymentInput: unknown, parameters: Record<string, unknown>, approvalEnvelope: ApprovalEnvelope, correlationId: string): {
    apiVersion: string;
    kind: string;
    metadata: {
        name: string;
        namespace: string;
        annotations: {
            'korenet.cloud/correlation-id': string;
        };
    };
    spec: {
        backoffLimit: number;
        activeDeadlineSeconds: number;
        template: {
            metadata: {
                labels: {
                    'azure.workload.identity/use': string;
                };
            };
            spec: {
                serviceAccountName: string;
                restartPolicy: string;
                automountServiceAccountToken: boolean;
                securityContext: {
                    runAsNonRoot: boolean;
                    runAsUser: number;
                    runAsGroup: number;
                    seccompProfile: {
                        type: string;
                    };
                };
                containers: {
                    name: string;
                    image: string;
                    command: string[];
                    env: Record<string, unknown>[];
                    securityContext: {
                        allowPrivilegeEscalation: boolean;
                        readOnlyRootFilesystem: boolean;
                        capabilities: {
                            drop: string[];
                        };
                    };
                    resources: {
                        requests: {
                            cpu: string;
                            memory: string;
                        };
                        limits: {
                            cpu: string;
                            memory: string;
                        };
                    };
                    volumeMounts: {
                        name: string;
                        mountPath: string;
                    }[];
                }[];
                volumes: {
                    name: string;
                    emptyDir: {};
                }[];
            };
        };
    };
};
export declare function dispatchThoriumActivation(correlationId: string, confirmationPhrase: string, parametersInput: Record<string, unknown>, envelope: ApprovalEnvelope, dependencies: ThoriumActivationDependencies, detached?: boolean): Promise<{
    status: string;
    paymentSubmitted: boolean;
    correlationId: string;
    mode: string;
    plan?: undefined;
    jobName?: undefined;
} | {
    status: string;
    paymentSubmitted: boolean;
    correlationId: string;
    mode: string;
    plan: {
        status: "PREPARED_NOT_APPLIED";
        correlationId: string;
        paymentSubmitted: false;
        image: string;
        exportCorrelationId: string;
        bundleSha256: string;
        deploymentPatch: ActivationPatchOperation[];
    };
    jobName?: undefined;
} | {
    status: string;
    paymentSubmitted: boolean;
    correlationId: string;
    jobName: string;
    mode?: undefined;
    plan?: undefined;
}>;
//# sourceMappingURL=fnbThoriumActivation.d.ts.map