export declare const GRAPH_CLIENT_SECRET_RECOVERY_RUNBOOK_ID = "RB-KORENET-GRAPH-CLIENT-SECRET-RECOVERY-001";
export declare const GRAPH_CLIENT_SECRET_RECOVERY_METADATA: Readonly<{
    tenantId: "c44685be-fd01-4433-a3b6-c46d3e11b82c";
    applicationClientId: "806affba-91cf-427b-b5bd-2442e24b4961";
    applicationObjectId: "96d81e5d-0a57-4d1a-8c57-5e52ae092b04";
    namespace: "korenet";
    kubernetesSecret: "korenet-secrets";
    kubernetesKey: "MicrosoftGraph__ClientSecret";
    tenantKey: "MicrosoftGraph__TenantId";
    clientIdKey: "MicrosoftGraph__ClientId";
    keyVaultUrl: "https://koreconfigsa.vault.azure.net";
    keyVaultSecret: "microsoft-graph-client-secret";
    deployment: "korenet-akskoreneet-sa-payment-visibility";
}>;
export type GraphClientSecretRecoveryResult = {
    status: 'COMPLETED' | 'FAILED';
    exitCode: number;
    stdoutTail: string;
    stderrTail: string;
};
export type KubectlRunner = (args: string[], stdin?: string) => Promise<{
    status: number;
    stdout: string;
    stderr: string;
}>;
export type GraphCredential = {
    keyId: string;
    secretText: string;
    expiresAt: string;
};
export type GraphCredentialPort = {
    validate: (secretText: string) => Promise<boolean>;
    listRecoveryCredentials: () => Promise<string[]>;
    create: () => Promise<GraphCredential>;
    remove: (keyId: string) => Promise<void>;
};
export type Delay = (milliseconds: number) => Promise<void>;
export type KeyVaultPort = {
    read: () => Promise<{
        value: string;
        version?: string;
    } | undefined>;
    write: (value: string) => Promise<{
        version?: string;
    }>;
};
/**
 * Error carrying the Microsoft Graph failure code so callers can branch on it
 * without parsing the message text.
 */
export declare class GraphRequestError extends Error {
    readonly status: number;
    readonly code: string;
    constructor(message: string, status: number, code: string);
}
export declare function validateGraphClientSecretRecoveryParameters(runbookId: string, parameters: Record<string, unknown>): string | undefined;
export declare function dispatchGraphClientSecretRecoveryRunbook(correlationId: string, runbookId: string, parameters: Record<string, unknown>, kubectl?: KubectlRunner, graph?: GraphCredentialPort, keyVault?: KeyVaultPort, delay?: Delay): Promise<GraphClientSecretRecoveryResult>;
//# sourceMappingURL=graphClientSecretRecoveryRunbook.d.ts.map