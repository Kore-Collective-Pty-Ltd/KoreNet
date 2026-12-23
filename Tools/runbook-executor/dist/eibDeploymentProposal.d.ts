export declare const EIB_DEPLOYMENT_PROPOSAL_ID = "RB-EIB-INTEGRATION-ROLLOUT-001";
export declare const EIB_DEPLOYMENT_NAME = "emirates-islamic-integration";
export declare const EIB_CREDENTIAL_SETTINGS: readonly ["EIB_FLEXCUBE_ENDPOINT", "EIB_FLEXCUBE_API_KEY", "EIB_PAYMENT_ENDPOINT", "EIB_PAYMENT_API_KEY", "EIB_WEBHOOK_SECRET", "JWT__SecretKey", "ConnectionStrings__Redis"];
type CredentialSetting = typeof EIB_CREDENTIAL_SETTINGS[number];
type SecretReference = Readonly<{
    name: string;
    key: string;
}>;
export type EibDeploymentInputs = Readonly<{
    correlationId: string;
    image: string;
    serviceAccount: string;
    secretProviderClass: string;
    serviceBusNamespace: string;
    credentialReferences: Readonly<Record<CredentialSetting, SecretReference>>;
}>;
export declare function prepareEibDeploymentProposal(input: EibDeploymentInputs): {
    correlationId: string;
    causationId: string;
    timestampUtc: string;
    eventType: string;
    runbookId: string;
    status: string;
    registered: boolean;
    executable: boolean;
    resources: {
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
    preservesExistingWorkloads: string[];
    requiredReview: string[];
    executionAttempted: boolean;
    bankAuthenticationVerified: boolean;
};
export {};
//# sourceMappingURL=eibDeploymentProposal.d.ts.map