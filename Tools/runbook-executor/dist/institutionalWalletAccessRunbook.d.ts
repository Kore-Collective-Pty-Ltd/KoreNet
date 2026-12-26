import type { TokenCredential } from '@azure/core-auth';
export declare const INSTITUTIONAL_WALLET_ACCESS_RUNBOOK_ID = "RUNBOOK-INST-WALLET-ACCESS-BRYAN-GOV-20260528";
export type InstitutionalWalletAccessParameters = {
    principal?: unknown;
    role?: unknown;
    storageTarget?: unknown;
    delivery?: unknown;
    secretDisclosure?: unknown;
    depositInitiationScopes?: unknown;
    treasuryApprovalScopes?: unknown;
};
export type InstitutionalWalletAccessResult = {
    status: 'ISSUED';
    runbookId: typeof INSTITUTIONAL_WALLET_ACCESS_RUNBOOK_ID;
    correlationId: string;
    principal: string;
    role: string;
    keyVaultUrl: string;
    issuedAt: string;
    apiCredentials: Array<{
        keyId: string;
        secretName: string;
        scopes: string[];
        secretSha256: string;
    }>;
    breakGlassWalletExport: {
        envelopeId: string;
        secretName: string;
        status: 'PENDING_DUAL_APPROVAL';
        releasePath: 'HSM_KEY_VAULT_ONE_TIME_REVEAL';
    };
    reveal: {
        method: 'AZURE_KEY_VAULT_RBAC_ONE_TIME_OPERATOR_REVEAL';
        recipient: string;
        instructions: string[];
    };
};
export declare function executeInstitutionalWalletAccessRunbook(args: {
    parameters: InstitutionalWalletAccessParameters;
    correlationId: string;
    credential: TokenCredential;
    keyVaultUrl?: string;
}): Promise<InstitutionalWalletAccessResult>;
//# sourceMappingURL=institutionalWalletAccessRunbook.d.ts.map