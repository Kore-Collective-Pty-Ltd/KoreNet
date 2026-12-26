export declare const CRM_MAIL_SENDER_PROVISION_RUNBOOK_ID = "RB-CRM-MAIL-SENDER-PROVISION-001";
export declare const CRM_MAIL_SENDER_PROVISION_METADATA: Readonly<{
    keyVaultUrl: "https://koreconfigsa.vault.azure.net";
    keyVaultSecret: "CRM-MAIL-SENDER-UPN";
    namespace: "default";
    kubernetesSecret: "korenet-secrets";
    kubernetesSecretKey: "CRM_MAIL_SENDER_UPN";
    deployment: "crm-portal";
    container: "crm-portal";
    environmentVariable: "MAIL_SENDER_UPN";
    healthUrl: "kubernetes://default/endpoints/crm-portal?port=8080";
    publicHealthUrl: "https://crm.korenet.cloud/health";
}>;
export type CrmMailSenderProvisionResult = {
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
export type KeyVaultSnapshot = {
    exists: boolean;
    recoverable?: boolean;
    value?: string;
};
export type KeyVaultPort = {
    read: () => Promise<KeyVaultSnapshot>;
    recover: () => Promise<void>;
    write: (value: string) => Promise<void>;
    beginDelete: () => Promise<void>;
};
export type HealthChecker = (url: string) => Promise<number>;
export type SenderDirectoryChecker = (senderUpn: string) => Promise<{
    accountEnabled: boolean;
    licensed: boolean;
    mailMatches: boolean;
    upnMatches: boolean;
}>;
export declare function evaluateCrmEndpointHealth(raw: string): number;
export declare function validateCrmMailSenderProvisionParameters(runbookId: string, parameters: Record<string, unknown>): string | undefined;
export declare function dispatchCrmMailSenderProvisionRunbook(correlationId: string, runbookId: string, parameters: Record<string, unknown>, kubectl?: KubectlRunner, keyVault?: KeyVaultPort, healthCheck?: HealthChecker, checkSenderDirectory?: SenderDirectoryChecker): Promise<CrmMailSenderProvisionResult>;
//# sourceMappingURL=crmMailSenderProvisionRunbook.d.ts.map