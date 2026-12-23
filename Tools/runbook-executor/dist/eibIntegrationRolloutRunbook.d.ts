import { z } from 'zod';
import { EIB_DEPLOYMENT_PROPOSAL_ID, EibDeploymentInputs } from './eibDeploymentProposal';
export declare const eibIntegrationRolloutInputSchema: z.ZodEffects<z.ZodObject<{
    correlationId: z.ZodString;
    image: z.ZodString;
    serviceAccount: z.ZodString;
    secretProviderClass: z.ZodString;
    serviceBusNamespace: z.ZodString;
    credentialReferences: z.ZodObject<{
        EIB_FLEXCUBE_ENDPOINT: z.ZodObject<{
            name: z.ZodString;
            key: z.ZodString;
        }, "strict", z.ZodTypeAny, {
            name: string;
            key: string;
        }, {
            name: string;
            key: string;
        }>;
        EIB_FLEXCUBE_API_KEY: z.ZodObject<{
            name: z.ZodString;
            key: z.ZodString;
        }, "strict", z.ZodTypeAny, {
            name: string;
            key: string;
        }, {
            name: string;
            key: string;
        }>;
        EIB_PAYMENT_ENDPOINT: z.ZodObject<{
            name: z.ZodString;
            key: z.ZodString;
        }, "strict", z.ZodTypeAny, {
            name: string;
            key: string;
        }, {
            name: string;
            key: string;
        }>;
        EIB_PAYMENT_API_KEY: z.ZodObject<{
            name: z.ZodString;
            key: z.ZodString;
        }, "strict", z.ZodTypeAny, {
            name: string;
            key: string;
        }, {
            name: string;
            key: string;
        }>;
        EIB_WEBHOOK_SECRET: z.ZodObject<{
            name: z.ZodString;
            key: z.ZodString;
        }, "strict", z.ZodTypeAny, {
            name: string;
            key: string;
        }, {
            name: string;
            key: string;
        }>;
        JWT__SecretKey: z.ZodObject<{
            name: z.ZodString;
            key: z.ZodString;
        }, "strict", z.ZodTypeAny, {
            name: string;
            key: string;
        }, {
            name: string;
            key: string;
        }>;
        ConnectionStrings__Redis: z.ZodObject<{
            name: z.ZodString;
            key: z.ZodString;
        }, "strict", z.ZodTypeAny, {
            name: string;
            key: string;
        }, {
            name: string;
            key: string;
        }>;
    }, "strict", z.ZodTypeAny, {
        ConnectionStrings__Redis: {
            name: string;
            key: string;
        };
        EIB_FLEXCUBE_ENDPOINT: {
            name: string;
            key: string;
        };
        EIB_FLEXCUBE_API_KEY: {
            name: string;
            key: string;
        };
        EIB_PAYMENT_ENDPOINT: {
            name: string;
            key: string;
        };
        EIB_PAYMENT_API_KEY: {
            name: string;
            key: string;
        };
        EIB_WEBHOOK_SECRET: {
            name: string;
            key: string;
        };
        JWT__SecretKey: {
            name: string;
            key: string;
        };
    }, {
        ConnectionStrings__Redis: {
            name: string;
            key: string;
        };
        EIB_FLEXCUBE_ENDPOINT: {
            name: string;
            key: string;
        };
        EIB_FLEXCUBE_API_KEY: {
            name: string;
            key: string;
        };
        EIB_PAYMENT_ENDPOINT: {
            name: string;
            key: string;
        };
        EIB_PAYMENT_API_KEY: {
            name: string;
            key: string;
        };
        EIB_WEBHOOK_SECRET: {
            name: string;
            key: string;
        };
        JWT__SecretKey: {
            name: string;
            key: string;
        };
    }>;
    executionIntentObject: z.ZodObject<{
        runbookId: z.ZodLiteral<"RB-EIB-INTEGRATION-ROLLOUT-001">;
        movesMoney: z.ZodLiteral<false>;
        requestedAction: z.ZodLiteral<"DEPLOY_ISOLATED_EIB_SERVICE">;
    }, "strict", z.ZodTypeAny, {
        runbookId: "RB-EIB-INTEGRATION-ROLLOUT-001";
        requestedAction: "DEPLOY_ISOLATED_EIB_SERVICE";
        movesMoney: false;
    }, {
        runbookId: "RB-EIB-INTEGRATION-ROLLOUT-001";
        requestedAction: "DEPLOY_ISOLATED_EIB_SERVICE";
        movesMoney: false;
    }>;
    manifestSha256: z.ZodString;
    expectedClusterUid: z.ZodString;
    provenance: z.ZodObject<{
        image: z.ZodString;
        sourceSnapshotSha256: z.ZodString;
        reviewReceiptSha256: z.ZodString;
    }, "strict", z.ZodTypeAny, {
        image: string;
        sourceSnapshotSha256: string;
        reviewReceiptSha256: string;
    }, {
        image: string;
        sourceSnapshotSha256: string;
        reviewReceiptSha256: string;
    }>;
    execute: z.ZodDefault<z.ZodBoolean>;
}, "strict", z.ZodTypeAny, {
    executionIntentObject: {
        runbookId: "RB-EIB-INTEGRATION-ROLLOUT-001";
        requestedAction: "DEPLOY_ISOLATED_EIB_SERVICE";
        movesMoney: false;
    };
    correlationId: string;
    image: string;
    execute: boolean;
    expectedClusterUid: string;
    manifestSha256: string;
    serviceAccount: string;
    secretProviderClass: string;
    serviceBusNamespace: string;
    credentialReferences: {
        ConnectionStrings__Redis: {
            name: string;
            key: string;
        };
        EIB_FLEXCUBE_ENDPOINT: {
            name: string;
            key: string;
        };
        EIB_FLEXCUBE_API_KEY: {
            name: string;
            key: string;
        };
        EIB_PAYMENT_ENDPOINT: {
            name: string;
            key: string;
        };
        EIB_PAYMENT_API_KEY: {
            name: string;
            key: string;
        };
        EIB_WEBHOOK_SECRET: {
            name: string;
            key: string;
        };
        JWT__SecretKey: {
            name: string;
            key: string;
        };
    };
    provenance: {
        image: string;
        sourceSnapshotSha256: string;
        reviewReceiptSha256: string;
    };
}, {
    executionIntentObject: {
        runbookId: "RB-EIB-INTEGRATION-ROLLOUT-001";
        requestedAction: "DEPLOY_ISOLATED_EIB_SERVICE";
        movesMoney: false;
    };
    correlationId: string;
    image: string;
    expectedClusterUid: string;
    manifestSha256: string;
    serviceAccount: string;
    secretProviderClass: string;
    serviceBusNamespace: string;
    credentialReferences: {
        ConnectionStrings__Redis: {
            name: string;
            key: string;
        };
        EIB_FLEXCUBE_ENDPOINT: {
            name: string;
            key: string;
        };
        EIB_FLEXCUBE_API_KEY: {
            name: string;
            key: string;
        };
        EIB_PAYMENT_ENDPOINT: {
            name: string;
            key: string;
        };
        EIB_PAYMENT_API_KEY: {
            name: string;
            key: string;
        };
        EIB_WEBHOOK_SECRET: {
            name: string;
            key: string;
        };
        JWT__SecretKey: {
            name: string;
            key: string;
        };
    };
    provenance: {
        image: string;
        sourceSnapshotSha256: string;
        reviewReceiptSha256: string;
    };
    execute?: boolean | undefined;
}>, {
    executionIntentObject: {
        runbookId: "RB-EIB-INTEGRATION-ROLLOUT-001";
        requestedAction: "DEPLOY_ISOLATED_EIB_SERVICE";
        movesMoney: false;
    };
    correlationId: string;
    image: string;
    execute: boolean;
    expectedClusterUid: string;
    manifestSha256: string;
    serviceAccount: string;
    secretProviderClass: string;
    serviceBusNamespace: string;
    credentialReferences: {
        ConnectionStrings__Redis: {
            name: string;
            key: string;
        };
        EIB_FLEXCUBE_ENDPOINT: {
            name: string;
            key: string;
        };
        EIB_FLEXCUBE_API_KEY: {
            name: string;
            key: string;
        };
        EIB_PAYMENT_ENDPOINT: {
            name: string;
            key: string;
        };
        EIB_PAYMENT_API_KEY: {
            name: string;
            key: string;
        };
        EIB_WEBHOOK_SECRET: {
            name: string;
            key: string;
        };
        JWT__SecretKey: {
            name: string;
            key: string;
        };
    };
    provenance: {
        image: string;
        sourceSnapshotSha256: string;
        reviewReceiptSha256: string;
    };
}, {
    executionIntentObject: {
        runbookId: "RB-EIB-INTEGRATION-ROLLOUT-001";
        requestedAction: "DEPLOY_ISOLATED_EIB_SERVICE";
        movesMoney: false;
    };
    correlationId: string;
    image: string;
    expectedClusterUid: string;
    manifestSha256: string;
    serviceAccount: string;
    secretProviderClass: string;
    serviceBusNamespace: string;
    credentialReferences: {
        ConnectionStrings__Redis: {
            name: string;
            key: string;
        };
        EIB_FLEXCUBE_ENDPOINT: {
            name: string;
            key: string;
        };
        EIB_FLEXCUBE_API_KEY: {
            name: string;
            key: string;
        };
        EIB_PAYMENT_ENDPOINT: {
            name: string;
            key: string;
        };
        EIB_PAYMENT_API_KEY: {
            name: string;
            key: string;
        };
        EIB_WEBHOOK_SECRET: {
            name: string;
            key: string;
        };
        JWT__SecretKey: {
            name: string;
            key: string;
        };
    };
    provenance: {
        image: string;
        sourceSnapshotSha256: string;
        reviewReceiptSha256: string;
    };
    execute?: boolean | undefined;
}>;
export type EibIntegrationRolloutInput = z.infer<typeof eibIntegrationRolloutInputSchema>;
export type EibKubectlResult = Readonly<{
    exitCode: number | null;
    stdout: string;
    stderr?: string;
    outcomeUnknown?: boolean;
}>;
export type EibKubectlRunner = (args: readonly string[], options: Readonly<{
    stdin?: string;
    timeoutMs: number;
    maxBuffer: number;
}>) => Promise<EibKubectlResult>;
export type EibIntegrationRolloutDependencies = Readonly<{
    kubectl?: EibKubectlRunner;
    beforeCommit?: (context: Readonly<{
        correlationId: string;
        runbookId: typeof EIB_DEPLOYMENT_PROPOSAL_ID;
        phase: 'SERVER_DRY_RUN' | 'CREATE' | 'CLEANUP';
        resource?: 'Deployment' | 'Service';
    }>) => Promise<boolean>;
}>;
export type EibIntegrationRolloutStatus = 'REJECTED' | 'METADATA_VERIFIED_NO_EXECUTION' | 'COMPLETED' | 'FAILED' | 'FAILED_CLEANED_UP' | 'OUTCOME_UNKNOWN' | 'PARTIAL_FAILURE_REQUIRES_RECONCILIATION';
type Kind = 'Deployment' | 'Service';
type Created = {
    kind: Kind;
    uid: string;
};
export type EibIntegrationRolloutResult = Readonly<{
    status: EibIntegrationRolloutStatus;
    code: string;
    correlationId: string;
    causationId: string;
    timestampUtc: string;
    eventType: 'eib.rollout.result';
    runbookId: typeof EIB_DEPLOYMENT_PROPOSAL_ID;
    movesMoney: false;
    secretValuesRead: false;
    bankAuthenticationVerified: false;
    provenanceExternallyVerified: false;
    provenanceBinding: 'OPERATOR_BOUND_CLAIMS_ONLY';
    executionAttempted: boolean;
    created: readonly Created[];
    cleanedUp: readonly Created[];
    cleanupCode?: string;
}>;
export declare function canonicalEibJson(value: unknown): string;
export declare function renderEibIntegrationRolloutManifest(input: EibDeploymentInputs): {
    apiVersion: string;
    kind: string;
    items: ({
        apiVersion: string;
        kind: string;
        metadata: {
            name: string;
            namespace: string;
        };
        spec: {
            replicas: number;
            selector: {
                matchLabels: {
                    app: string;
                };
            };
            strategy: {
                type: string;
                rollingUpdate: {
                    maxSurge: number;
                    maxUnavailable: number;
                };
            };
            template: {
                metadata: {
                    labels: {
                        'azure.workload.identity/use': string;
                        app: string;
                    };
                };
                spec: {
                    serviceAccountName: string;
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
                        ports: {
                            name: string;
                            containerPort: number;
                        }[];
                        env: ({
                            name: "ConnectionStrings__Redis" | "EIB_FLEXCUBE_ENDPOINT" | "EIB_FLEXCUBE_API_KEY" | "EIB_PAYMENT_ENDPOINT" | "EIB_PAYMENT_API_KEY" | "EIB_WEBHOOK_SECRET" | "JWT__SecretKey";
                            valueFrom: {
                                secretKeyRef: {
                                    optional: boolean;
                                    name: string;
                                    key: string;
                                };
                            };
                        } | {
                            name: string;
                            value: string;
                        })[];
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
                        startupProbe: {
                            httpGet: {
                                path: string;
                                port: string;
                            };
                            periodSeconds: number;
                            failureThreshold: number;
                        };
                        livenessProbe: {
                            httpGet: {
                                path: string;
                                port: string;
                            };
                            periodSeconds: number;
                        };
                        readinessProbe: {
                            httpGet: {
                                path: string;
                                port: string;
                            };
                            periodSeconds: number;
                        };
                        volumeMounts: ({
                            name: string;
                            mountPath: string;
                            readOnly?: undefined;
                        } | {
                            name: string;
                            mountPath: string;
                            readOnly: boolean;
                        })[];
                    }[];
                    volumes: ({
                        name: string;
                        emptyDir: {
                            medium: string;
                            sizeLimit: string;
                        };
                        csi?: undefined;
                    } | {
                        name: string;
                        csi: {
                            driver: string;
                            readOnly: boolean;
                            volumeAttributes: {
                                secretProviderClass: string;
                            };
                        };
                        emptyDir?: undefined;
                    })[];
                };
            };
            type?: undefined;
            ports?: undefined;
        };
    } | {
        apiVersion: string;
        kind: string;
        metadata: {
            name: string;
            namespace: string;
        };
        spec: {
            type: string;
            selector: {
                app: string;
            };
            ports: {
                name: string;
                port: number;
                targetPort: string;
            }[];
            replicas?: undefined;
            strategy?: undefined;
            template?: undefined;
        };
    })[];
};
export declare function hashEibIntegrationRolloutManifest(input: EibDeploymentInputs): string;
export declare function dispatchEibIntegrationRolloutRunbookAsync(value: unknown, deps?: EibIntegrationRolloutDependencies): Promise<EibIntegrationRolloutResult>;
export {};
//# sourceMappingURL=eibIntegrationRolloutRunbook.d.ts.map