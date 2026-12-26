import { DefaultAzureCredential } from '@azure/identity';
import { type CertificatePolicy, type KeyVaultCertificateWithPolicy } from '@azure/keyvault-certificates';
import { type KeyVaultKey } from '@azure/keyvault-keys';
import type { ExecutorPersistence } from './executorPersistence';
export declare const BENJII_SIGNING_CERTIFICATE_RUNBOOK_ID = "RB-BENJII-SIGNING-CERTIFICATE-001";
export declare const BENJII_SIGNING_CERTIFICATE_NAME = "benjii-prime-evidence-signing";
export declare const BENJII_ATTESTATION_KEY_NAME = "agent-benjii-prime-attestation";
export declare function benjiiSigningCertificatePolicy(): CertificatePolicy;
export declare function publicKeySha256(key: KeyVaultKey): string;
export type CertificateProvisioningPort = {
    getKey(name: string): Promise<KeyVaultKey | null>;
    getCertificate(): Promise<KeyVaultCertificateWithPolicy | null>;
    hasPendingCertificate(): Promise<boolean>;
    hasSecretVersions(): Promise<boolean>;
    createCertificate(policy: CertificatePolicy, correlationId: string): Promise<KeyVaultCertificateWithPolicy>;
};
export declare function hasPendingCertificateRequest(credential: Pick<DefaultAzureCredential, 'getToken'>, request?: typeof fetch): Promise<boolean>;
declare function validateCertificate(certificate: KeyVaultCertificateWithPolicy, key: KeyVaultKey, now: Date): {
    certificateId: string | undefined;
    keyId: string;
    certificateSha256: string;
    publicCertificatePem: string;
    publicKeySha256: string;
    notBefore: string;
    notAfter: string;
};
export type BenjiiCertificateResult = {
    status: 'COMPLETED' | 'FAILED';
    runbookId: typeof BENJII_SIGNING_CERTIFICATE_RUNBOOK_ID;
    correlationId: string;
    executedAt: string;
    certificateProvisioning: true;
    executionStatus: 'PLAN_ONLY' | 'ISSUED_PENDING_TRUST_REVIEW' | 'EXISTING_PENDING_TRUST_REVIEW' | 'UNKNOWN';
    mutationAttempted: boolean;
    existingAttestationKeyPreserved: boolean | null;
    failureStage?: 'CREATE_OR_POLL' | 'VERIFY_NEW_CERTIFICATE' | 'VERIFY_ORIGINAL_KEY';
    trustActivated: false;
    signingAuthorityGranted: false;
    certificateName: string;
    publicEvidence?: ReturnType<typeof validateCertificate>;
};
export declare function provisionBenjiiSigningCertificate(options: {
    parameters: unknown;
    correlationId: string;
    env?: NodeJS.ProcessEnv;
    port?: CertificateProvisioningPort;
    now?: Date;
    persistence?: Pick<ExecutorPersistence, 'claimOperation' | 'putArtifact'>;
}): Promise<BenjiiCertificateResult>;
export {};
//# sourceMappingURL=benjiiSigningCertificateRunbook.d.ts.map