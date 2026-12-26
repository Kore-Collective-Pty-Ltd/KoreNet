import { z } from 'zod';
import type { NcdPortalRolloutResult } from './ncdPortalRolloutRunbook';
export declare const KOREOPS_CREDENTIAL_RUNBOOK_ID = "RB-KOREOPS-CREDENTIAL-PROVISION-001";
export declare const koreopsBindingReferencesSchema: z.ZodObject<{
    issuanceId: z.ZodString;
    jwtVersion: z.ZodString;
    aesVersion: z.ZodString;
    bearerId: z.ZodString;
    bearerVersion: z.ZodString;
}, "strict", z.ZodTypeAny, {
    issuanceId: string;
    jwtVersion: string;
    aesVersion: string;
    bearerId: string;
    bearerVersion: string;
}, {
    issuanceId: string;
    jwtVersion: string;
    aesVersion: string;
    bearerId: string;
    bearerVersion: string;
}>;
export declare function koreopsBindingManifests(input: z.infer<typeof koreopsBindingReferencesSchema>, correlationId: string): {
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
        provider: string;
        parameters: {
            usePodIdentity: string;
            clientID: string;
            keyvaultName: string;
            tenantId: string;
            objects: string;
        };
        secretObjects: {
            secretName: string;
            type: string;
            data: {
                objectName: string;
                key: string;
            }[];
        }[];
    };
}[];
export declare const koreopsCredentialParametersSchema: z.ZodEffects<z.ZodObject<{
    execute: z.ZodDefault<z.ZodBoolean>;
    tokenLifetimeMinutes: z.ZodDefault<z.ZodNumber>;
    renewal: z.ZodOptional<z.ZodObject<{
        issuanceId: z.ZodString;
        jwtVersion: z.ZodString;
        aesVersion: z.ZodString;
    }, "strict", z.ZodTypeAny, {
        issuanceId: string;
        jwtVersion: string;
        aesVersion: string;
    }, {
        issuanceId: string;
        jwtVersion: string;
        aesVersion: string;
    }>>;
    executionIntentObject: z.ZodObject<{
        runbookId: z.ZodLiteral<"RB-KOREOPS-CREDENTIAL-PROVISION-001">;
        requestedAction: z.ZodEnum<["PROVISION_DEDICATED_KOREOPS_CREDENTIALS", "RENEW_KOREOPS_BEARER_ONLY"]>;
        movesMoney: z.ZodLiteral<false>;
    }, "strict", z.ZodTypeAny, {
        runbookId: "RB-KOREOPS-CREDENTIAL-PROVISION-001";
        requestedAction: "PROVISION_DEDICATED_KOREOPS_CREDENTIALS" | "RENEW_KOREOPS_BEARER_ONLY";
        movesMoney: false;
    }, {
        runbookId: "RB-KOREOPS-CREDENTIAL-PROVISION-001";
        requestedAction: "PROVISION_DEDICATED_KOREOPS_CREDENTIALS" | "RENEW_KOREOPS_BEARER_ONLY";
        movesMoney: false;
    }>;
}, "strict", z.ZodTypeAny, {
    executionIntentObject: {
        runbookId: "RB-KOREOPS-CREDENTIAL-PROVISION-001";
        requestedAction: "PROVISION_DEDICATED_KOREOPS_CREDENTIALS" | "RENEW_KOREOPS_BEARER_ONLY";
        movesMoney: false;
    };
    execute: boolean;
    tokenLifetimeMinutes: number;
    renewal?: {
        issuanceId: string;
        jwtVersion: string;
        aesVersion: string;
    } | undefined;
}, {
    executionIntentObject: {
        runbookId: "RB-KOREOPS-CREDENTIAL-PROVISION-001";
        requestedAction: "PROVISION_DEDICATED_KOREOPS_CREDENTIALS" | "RENEW_KOREOPS_BEARER_ONLY";
        movesMoney: false;
    };
    execute?: boolean | undefined;
    tokenLifetimeMinutes?: number | undefined;
    renewal?: {
        issuanceId: string;
        jwtVersion: string;
        aesVersion: string;
    } | undefined;
}>, {
    executionIntentObject: {
        runbookId: "RB-KOREOPS-CREDENTIAL-PROVISION-001";
        requestedAction: "PROVISION_DEDICATED_KOREOPS_CREDENTIALS" | "RENEW_KOREOPS_BEARER_ONLY";
        movesMoney: false;
    };
    execute: boolean;
    tokenLifetimeMinutes: number;
    renewal?: {
        issuanceId: string;
        jwtVersion: string;
        aesVersion: string;
    } | undefined;
}, {
    executionIntentObject: {
        runbookId: "RB-KOREOPS-CREDENTIAL-PROVISION-001";
        requestedAction: "PROVISION_DEDICATED_KOREOPS_CREDENTIALS" | "RENEW_KOREOPS_BEARER_ONLY";
        movesMoney: false;
    };
    execute?: boolean | undefined;
    tokenLifetimeMinutes?: number | undefined;
    renewal?: {
        issuanceId: string;
        jwtVersion: string;
        aesVersion: string;
    } | undefined;
}>;
type SecretMetadata = {
    name: string;
    version?: string;
    tags?: Record<string, string>;
};
export type KoreopsCredentialStore = {
    find: (correlationId: string) => Promise<SecretMetadata[]>;
    read?: (name: string, version: string) => Promise<SecretMetadata & {
        value?: string;
        enabled?: boolean;
        expiresOn?: Date;
        notBefore?: Date;
    }>;
    write: (name: string, value: string, tags: Record<string, string>, expiresOn?: Date) => Promise<SecretMetadata>;
};
export declare function dispatchKoreopsCredentialRunbook(correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>, suppliedStore?: KoreopsCredentialStore): Promise<NcdPortalRolloutResult>;
export {};
//# sourceMappingURL=koreopsCredentialRunbook.d.ts.map