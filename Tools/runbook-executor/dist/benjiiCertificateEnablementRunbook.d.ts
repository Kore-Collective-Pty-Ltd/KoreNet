import { z } from 'zod';
export declare const BENJII_CERTIFICATE_ENABLE_RUNBOOK_ID = "RB-BENJII-SIGNING-CERTIFICATE-ENABLE-001";
export declare const BENJII_CERTIFICATE_FLAGS: readonly [{
    readonly name: "RUNBOOK_DISABLE_BENJII_SIGNING_CERTIFICATE";
    readonly value: "false";
}, {
    readonly name: "BENJII_SIGNING_CERTIFICATE_ALLOW_CREATE";
    readonly value: "true";
}];
export declare const certificateEnableParametersSchema: z.ZodObject<{
    image: z.ZodString;
    expectedDeploymentUid: z.ZodString;
    expectedResourceVersion: z.ZodString;
    execute: z.ZodDefault<z.ZodBoolean>;
    executionIntentObject: z.ZodObject<{
        runbookId: z.ZodLiteral<"RB-BENJII-SIGNING-CERTIFICATE-ENABLE-001">;
        requestedAction: z.ZodLiteral<"ENABLE_BENJII_SIGNING_CERTIFICATE_RUNBOOK">;
        movesMoney: z.ZodLiteral<false>;
    }, "strict", z.ZodTypeAny, {
        runbookId: "RB-BENJII-SIGNING-CERTIFICATE-ENABLE-001";
        requestedAction: "ENABLE_BENJII_SIGNING_CERTIFICATE_RUNBOOK";
        movesMoney: false;
    }, {
        runbookId: "RB-BENJII-SIGNING-CERTIFICATE-ENABLE-001";
        requestedAction: "ENABLE_BENJII_SIGNING_CERTIFICATE_RUNBOOK";
        movesMoney: false;
    }>;
}, "strict", z.ZodTypeAny, {
    executionIntentObject: {
        runbookId: "RB-BENJII-SIGNING-CERTIFICATE-ENABLE-001";
        requestedAction: "ENABLE_BENJII_SIGNING_CERTIFICATE_RUNBOOK";
        movesMoney: false;
    };
    image: string;
    execute: boolean;
    expectedDeploymentUid: string;
    expectedResourceVersion: string;
}, {
    executionIntentObject: {
        runbookId: "RB-BENJII-SIGNING-CERTIFICATE-ENABLE-001";
        requestedAction: "ENABLE_BENJII_SIGNING_CERTIFICATE_RUNBOOK";
        movesMoney: false;
    };
    image: string;
    expectedDeploymentUid: string;
    expectedResourceVersion: string;
    execute?: boolean | undefined;
}>;
type PatchOperation = {
    op: 'test' | 'add' | 'replace';
    path: string;
    value: unknown;
};
export declare function planCertificateEnablement(deploymentInput: unknown, parametersInput: unknown): {
    parameters: {
        executionIntentObject: {
            runbookId: "RB-BENJII-SIGNING-CERTIFICATE-ENABLE-001";
            requestedAction: "ENABLE_BENJII_SIGNING_CERTIFICATE_RUNBOOK";
            movesMoney: false;
        };
        image: string;
        execute: boolean;
        expectedDeploymentUid: string;
        expectedResourceVersion: string;
    };
    noOp: boolean;
    apply: PatchOperation[];
    rollback: PatchOperation[];
    image: string;
    changes: ({
        before: string | null;
        name: "RUNBOOK_DISABLE_BENJII_SIGNING_CERTIFICATE";
        value: "false";
    } | {
        before: string | null;
        name: "BENJII_SIGNING_CERTIFICATE_ALLOW_CREATE";
        value: "true";
    })[];
};
export declare function buildCertificateEnablementJob(plan: ReturnType<typeof planCertificateEnablement>, correlationId: string): {
    apiVersion: string;
    kind: string;
    metadata: {
        name: string;
        namespace: string;
        labels: {
            'app.kubernetes.io/name': string;
            'app.kubernetes.io/part-of': string;
        };
        annotations: {
            'korenet.cloud/correlation-id': string;
        };
    };
    spec: {
        backoffLimit: number;
        activeDeadlineSeconds: number;
        ttlSecondsAfterFinished: number;
        template: {
            metadata: {
                labels: {
                    'app.kubernetes.io/name': string;
                };
            };
            spec: {
                restartPolicy: string;
                serviceAccountName: string;
                automountServiceAccountToken: boolean;
                securityContext: {
                    runAsNonRoot: boolean;
                    runAsUser: number;
                    runAsGroup: number;
                    fsGroup: number;
                    seccompProfile: {
                        type: string;
                    };
                };
                containers: {
                    name: string;
                    image: string;
                    imagePullPolicy: string;
                    command: string[];
                    env: {
                        name: string;
                        value: string;
                    }[];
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
export type CertificateEnablementResult = {
    status: 'COMPLETED' | 'ACCEPTED' | 'FAILED';
    exitCode: number;
    stdoutTail: string;
    stderrTail: string;
};
export declare function dispatchCertificateEnablement(correlationId: string, confirmationPhrase: string, parametersInput: Record<string, unknown>, kube: (args: string[], input?: string) => string): CertificateEnablementResult;
export {};
//# sourceMappingURL=benjiiCertificateEnablementRunbook.d.ts.map