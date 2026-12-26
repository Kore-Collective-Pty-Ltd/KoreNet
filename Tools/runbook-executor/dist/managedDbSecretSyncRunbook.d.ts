export declare const MANAGED_DB_SECRET_SYNC_RUNBOOK_ID = "RB-KORENET-MANAGED-DB-SECRET-SYNC-001";
export declare const MANAGED_DB_SECRET_SYNC_METADATA: Readonly<{
    namespace: "korenet";
    kubernetesSecret: "korenet-secrets";
    keyVaultUrl: "https://koreconfigsa.vault.azure.net";
    keyVaultSecret: "FabricDb-ConnectionString";
    aliases: readonly string[];
}>;
export type ManagedDbSecretSyncResult = {
    status: 'COMPLETED' | 'FAILED';
    exitCode: number;
    stdoutTail: string;
    stderrTail: string;
};
export type KubectlResult = {
    status: number;
    stdout: string;
    stderr: string;
};
export type KubectlRunner = (args: string[], stdin?: string) => Promise<KubectlResult>;
export type KeyVaultSecretReader = () => Promise<string>;
export declare function validateManagedDbSecretSyncParameters(runbookId: string, parameters: Record<string, unknown>): string | undefined;
export declare function dispatchManagedDbSecretSyncRunbook(correlationId: string, runbookId: string, parameters: Record<string, unknown>, kubectl?: KubectlRunner, readSecret?: KeyVaultSecretReader): Promise<ManagedDbSecretSyncResult>;
//# sourceMappingURL=managedDbSecretSyncRunbook.d.ts.map