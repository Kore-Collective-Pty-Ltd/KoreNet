export declare const FNB_LOCAL_RUNNER_IMAGE = "korenetsacr.azurecr.io/mcp/fnb-worker-local-runner@sha256:5fa1db6a662c4bd759e67194ac804c4547199a62875612dda3d589e935cd32d2";
export declare function prepareFnbWorkerLocalJob(input: unknown): {
    context: string;
    correlationId: string;
    job: {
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
            suspend: boolean;
            backoffLimit: number;
            completions: number;
            parallelism: number;
            activeDeadlineSeconds: number;
            template: {
                metadata: {
                    labels: {
                        'app.kubernetes.io/name': string;
                    };
                };
                spec: {
                    serviceAccountName: string;
                    automountServiceAccountToken: boolean;
                    restartPolicy: string;
                    terminationGracePeriodSeconds: number;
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
                        args: never[];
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
                        env: ({
                            name: string;
                            value: string;
                            valueFrom?: undefined;
                        } | {
                            name: string;
                            valueFrom: {
                                secretKeyRef: {
                                    name: string;
                                    key: string;
                                    optional: boolean;
                                };
                            };
                            value?: undefined;
                        })[];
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
                        projected?: undefined;
                        secret?: undefined;
                    } | {
                        name: string;
                        projected: {
                            defaultMode: number;
                            sources: ({
                                serviceAccountToken: {
                                    path: string;
                                    expirationSeconds: number;
                                };
                                configMap?: undefined;
                                downwardAPI?: undefined;
                            } | {
                                configMap: {
                                    name: string;
                                    items: {
                                        key: string;
                                        path: string;
                                    }[];
                                };
                                serviceAccountToken?: undefined;
                                downwardAPI?: undefined;
                            } | {
                                downwardAPI: {
                                    items: {
                                        path: string;
                                        fieldRef: {
                                            apiVersion: string;
                                            fieldPath: string;
                                        };
                                    }[];
                                };
                                serviceAccountToken?: undefined;
                                configMap?: undefined;
                            })[];
                        };
                        emptyDir?: undefined;
                        secret?: undefined;
                    } | {
                        name: string;
                        projected: {
                            defaultMode: number;
                            sources: {
                                serviceAccountToken: {
                                    path: string;
                                    expirationSeconds: number;
                                    audience: string;
                                };
                            }[];
                        };
                        emptyDir?: undefined;
                        secret?: undefined;
                    } | {
                        name: string;
                        secret: {
                            secretName: string;
                            optional: boolean;
                            defaultMode: number;
                            items: {
                                key: string;
                                path: string;
                            }[];
                        };
                        emptyDir?: undefined;
                        projected?: undefined;
                    })[];
                };
            };
        };
    };
    jobSha256: string;
    executionAuthorized: boolean;
    requiredFederation: {
        tenantId: string;
        clientId: string;
        subject: string;
        audience: string;
    };
    prerequisites: {
        imagePublicationRequired: boolean;
        governanceSecretRequired: boolean;
        namedWorkerRbacRequired: boolean;
        separateBootstrapApprovalRequired: boolean;
        freshApprovalPacketRequired: boolean;
        governedUnsuspendRequired: boolean;
    };
};
//# sourceMappingURL=fnbWorkerLocalJob.d.ts.map