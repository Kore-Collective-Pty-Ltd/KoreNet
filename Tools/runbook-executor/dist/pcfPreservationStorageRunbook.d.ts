export declare const PCF_PRESERVATION_STORAGE_ID = "RB-PCF-PRESERVATION-STORAGE-PROVISION-001";
export declare const pcfPreservationStorageRegistration: {
    runbookId: string;
    title: string;
    registered: true;
    eligibleOnlyAfterArming: true;
    executionIntentRequired: true;
    executable: boolean;
    executionPath: string;
    requiredParams: string[];
    optionalParams: string[];
    movesMoney: boolean;
    setsCustomerVisible: boolean;
    directExecutionSupported: boolean;
    pnrPreflightRequired: boolean;
    approvalEnvelopeRequired: boolean;
    risk: "HIGH";
    specPath: string;
    registrationStatus: "ACTIVE";
    implementationStatus: "READY";
    confirmationPhrase: string;
    note: string;
};
type Dependencies = {
    env: NodeJS.ProcessEnv;
    kube: (args: string[], input?: string) => string;
    report: (event: Record<string, unknown>) => Promise<void>;
    beforeCommit?: () => Promise<void>;
    now?: () => number;
};
export declare function pcfPreservationClaim(correlationId: string): {
    apiVersion: string;
    kind: string;
    metadata: {
        name: string;
        namespace: string;
        labels: {
            'app.kubernetes.io/name': string;
            'app.kubernetes.io/part-of': string;
            'app.kubernetes.io/component': string;
        };
        annotations: {
            'helm.sh/resource-policy': string;
            'korenet.cloud/purpose': string;
            'korenet.cloud/correlation-id': string;
        };
    };
    spec: {
        accessModes: string[];
        volumeMode: string;
        storageClassName: string;
        resources: {
            requests: {
                storage: string;
            };
        };
    };
};
export declare function pcfPreservationKube(args: string[], input?: string): string;
export declare function dispatchPcfPreservationStorage(input: unknown, correlationId: string, confirmationPhrase: string, dependencies: Dependencies): Promise<{
    status: string;
    exitCode: number;
    stdoutTail: string;
    stderrTail: string;
}>;
export {};
//# sourceMappingURL=pcfPreservationStorageRunbook.d.ts.map