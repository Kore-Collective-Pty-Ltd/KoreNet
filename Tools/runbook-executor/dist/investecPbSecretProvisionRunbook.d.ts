export declare const INVESTEC_PB_SECRET_PROVISION_RUNBOOK_ID = "RB-INVESTEC-PB-SECRET-PROVISION-001";
export declare const INVESTEC_PB_ACTIVATION_METADATA: Readonly<{
    namespace: "default";
    deployment: "investec-pb";
    container: "investec-pb";
    serviceAccount: "investec-pb";
    secretProviderClass: "investec-pb-spc";
    kubernetesSecret: "investec-pb-secrets";
    keyVaultName: "koreconfigsa";
    tenantId: "c44685be-fd01-4433-a3b6-c46d3e11b82c";
    userAssignedIdentityClientId: "71ab2b92-a0c1-4c66-a3c7-868df99a822b";
    csiDriver: "secrets-store.csi.k8s.io";
    keyVaultObjects: readonly string[];
}>;
export type InvestecPbSecretProvisionResult = {
    status: 'COMPLETED' | 'FAILED';
    exitCode: number | null;
    stdoutTail: string;
    stderrTail: string;
};
export type InvestecPbProcessRunner = (command: string, args: string[], options: {
    env: NodeJS.ProcessEnv;
    timeoutMs: number;
}) => Promise<InvestecPbSecretProvisionResult>;
export declare function validateInvestecPbSecretProvisionParameters(runbookId: string, parameters: Record<string, unknown>): string | undefined;
export declare function dispatchInvestecPbSecretProvisionRunbook(correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>, runner?: InvestecPbProcessRunner): Promise<InvestecPbSecretProvisionResult>;
//# sourceMappingURL=investecPbSecretProvisionRunbook.d.ts.map