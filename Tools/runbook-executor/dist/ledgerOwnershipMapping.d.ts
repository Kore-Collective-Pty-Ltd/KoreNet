import { z } from 'zod';
export declare const ownershipBindingSchema: z.ZodObject<{
    tenantId: z.ZodString;
    koreId: z.ZodString;
    operationalRegistry: z.ZodLiteral<"public.Vaults">;
    operationalVaultId: z.ZodString;
    genesisRegistry: z.ZodLiteral<"genesis_finalization.vault_records">;
    genesisVaultId: z.ZodString;
    institutionId: z.ZodString;
    ownerId: z.ZodString;
    signerPolicyRef: z.ZodString;
    action: z.ZodEnum<["RELEASE", "CORRECT"]>;
    ownershipEvidence: z.ZodObject<{
        reference: z.ZodString;
        sha256: z.ZodString;
    }, "strict", z.ZodTypeAny, {
        sha256: string;
        reference: string;
    }, {
        sha256: string;
        reference: string;
    }>;
    delegationEvidence: z.ZodObject<{
        reference: z.ZodString;
        sha256: z.ZodString;
    }, "strict", z.ZodTypeAny, {
        sha256: string;
        reference: string;
    }, {
        sha256: string;
        reference: string;
    }>;
    expiresAt: z.ZodString;
}, "strict", z.ZodTypeAny, {
    tenantId: string;
    expiresAt: string;
    action: "RELEASE" | "CORRECT";
    koreId: string;
    operationalRegistry: "public.Vaults";
    operationalVaultId: string;
    genesisRegistry: "genesis_finalization.vault_records";
    genesisVaultId: string;
    institutionId: string;
    ownerId: string;
    signerPolicyRef: string;
    ownershipEvidence: {
        sha256: string;
        reference: string;
    };
    delegationEvidence: {
        sha256: string;
        reference: string;
    };
}, {
    tenantId: string;
    expiresAt: string;
    action: "RELEASE" | "CORRECT";
    koreId: string;
    operationalRegistry: "public.Vaults";
    operationalVaultId: string;
    genesisRegistry: "genesis_finalization.vault_records";
    genesisVaultId: string;
    institutionId: string;
    ownerId: string;
    signerPolicyRef: string;
    ownershipEvidence: {
        sha256: string;
        reference: string;
    };
    delegationEvidence: {
        sha256: string;
        reference: string;
    };
}>;
export type OwnershipBinding = z.infer<typeof ownershipBindingSchema>;
export declare const mappingStateSchema: z.ZodEnum<["DRAFT", "REVIEWED", "ACTIVE", "SUPERSEDED", "REVOKED"]>;
export type MappingState = z.infer<typeof mappingStateSchema>;
export declare const enrollmentSchema: z.ZodObject<{
    version: z.ZodLiteral<1>;
    mappingId: z.ZodString;
    expectedRevision: z.ZodString;
    state: z.ZodEnum<["DRAFT", "REVIEWED", "ACTIVE", "SUPERSEDED", "REVOKED"]>;
    binding: z.ZodObject<{
        tenantId: z.ZodString;
        koreId: z.ZodString;
        operationalRegistry: z.ZodLiteral<"public.Vaults">;
        operationalVaultId: z.ZodString;
        genesisRegistry: z.ZodLiteral<"genesis_finalization.vault_records">;
        genesisVaultId: z.ZodString;
        institutionId: z.ZodString;
        ownerId: z.ZodString;
        signerPolicyRef: z.ZodString;
        action: z.ZodEnum<["RELEASE", "CORRECT"]>;
        ownershipEvidence: z.ZodObject<{
            reference: z.ZodString;
            sha256: z.ZodString;
        }, "strict", z.ZodTypeAny, {
            sha256: string;
            reference: string;
        }, {
            sha256: string;
            reference: string;
        }>;
        delegationEvidence: z.ZodObject<{
            reference: z.ZodString;
            sha256: z.ZodString;
        }, "strict", z.ZodTypeAny, {
            sha256: string;
            reference: string;
        }, {
            sha256: string;
            reference: string;
        }>;
        expiresAt: z.ZodString;
    }, "strict", z.ZodTypeAny, {
        tenantId: string;
        expiresAt: string;
        action: "RELEASE" | "CORRECT";
        koreId: string;
        operationalRegistry: "public.Vaults";
        operationalVaultId: string;
        genesisRegistry: "genesis_finalization.vault_records";
        genesisVaultId: string;
        institutionId: string;
        ownerId: string;
        signerPolicyRef: string;
        ownershipEvidence: {
            sha256: string;
            reference: string;
        };
        delegationEvidence: {
            sha256: string;
            reference: string;
        };
    }, {
        tenantId: string;
        expiresAt: string;
        action: "RELEASE" | "CORRECT";
        koreId: string;
        operationalRegistry: "public.Vaults";
        operationalVaultId: string;
        genesisRegistry: "genesis_finalization.vault_records";
        genesisVaultId: string;
        institutionId: string;
        ownerId: string;
        signerPolicyRef: string;
        ownershipEvidence: {
            sha256: string;
            reference: string;
        };
        delegationEvidence: {
            sha256: string;
            reference: string;
        };
    }>;
    correlationId: z.ZodString;
    idempotencyKey: z.ZodString;
    reason: z.ZodString;
}, "strict", z.ZodTypeAny, {
    correlationId: string;
    version: 1;
    reason: string;
    expectedRevision: string;
    idempotencyKey: string;
    state: "ACTIVE" | "DRAFT" | "REVIEWED" | "SUPERSEDED" | "REVOKED";
    mappingId: string;
    binding: {
        tenantId: string;
        expiresAt: string;
        action: "RELEASE" | "CORRECT";
        koreId: string;
        operationalRegistry: "public.Vaults";
        operationalVaultId: string;
        genesisRegistry: "genesis_finalization.vault_records";
        genesisVaultId: string;
        institutionId: string;
        ownerId: string;
        signerPolicyRef: string;
        ownershipEvidence: {
            sha256: string;
            reference: string;
        };
        delegationEvidence: {
            sha256: string;
            reference: string;
        };
    };
}, {
    correlationId: string;
    version: 1;
    reason: string;
    expectedRevision: string;
    idempotencyKey: string;
    state: "ACTIVE" | "DRAFT" | "REVIEWED" | "SUPERSEDED" | "REVOKED";
    mappingId: string;
    binding: {
        tenantId: string;
        expiresAt: string;
        action: "RELEASE" | "CORRECT";
        koreId: string;
        operationalRegistry: "public.Vaults";
        operationalVaultId: string;
        genesisRegistry: "genesis_finalization.vault_records";
        genesisVaultId: string;
        institutionId: string;
        ownerId: string;
        signerPolicyRef: string;
        ownershipEvidence: {
            sha256: string;
            reference: string;
        };
        delegationEvidence: {
            sha256: string;
            reference: string;
        };
    };
}>;
export type MappingEnrollment = z.infer<typeof enrollmentSchema>;
export type MappingSnapshot = {
    revision: string;
    state: MappingState;
    binding: OwnershipBinding;
};
export declare function validateMappingTransition(input: unknown, current: MappingSnapshot | null, now: Date): MappingEnrollment;
//# sourceMappingURL=ledgerOwnershipMapping.d.ts.map