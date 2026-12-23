import { z } from 'zod';
declare const proposalSchema: z.ZodDiscriminatedUnion<"action", [z.ZodObject<{
    action: z.ZodLiteral<"RELEASE">;
    version: z.ZodLiteral<1>;
    tenantId: z.ZodString;
    koreId: z.ZodString;
    correlationId: z.ZodString;
    idempotencyKey: z.ZodString;
    reason: z.ZodEffects<z.ZodString, string, string>;
    ownershipEvidenceSha256: z.ZodString;
    authorityEvidenceSha256: z.ZodString;
    expectedFreeze: z.ZodObject<{
        state: z.ZodLiteral<"FROZEN">;
        version: z.ZodString;
        evidenceSha256: z.ZodString;
    }, "strict", z.ZodTypeAny, {
        version: string;
        evidenceSha256: string;
        state: "FROZEN";
    }, {
        version: string;
        evidenceSha256: string;
        state: "FROZEN";
    }>;
    records: z.ZodEffects<z.ZodArray<z.ZodObject<{
        recordId: z.ZodString;
        expectedVersion: z.ZodString;
        beforeSha256: z.ZodString;
    }, "strict", z.ZodTypeAny, {
        recordId: string;
        expectedVersion: string;
        beforeSha256: string;
    }, {
        recordId: string;
        expectedVersion: string;
        beforeSha256: string;
    }>, "many">, {
        recordId: string;
        expectedVersion: string;
        beforeSha256: string;
    }[], {
        recordId: string;
        expectedVersion: string;
        beforeSha256: string;
    }[]>;
}, "strict", z.ZodTypeAny, {
    tenantId: string;
    correlationId: string;
    version: 1;
    records: {
        recordId: string;
        expectedVersion: string;
        beforeSha256: string;
    }[];
    reason: string;
    action: "RELEASE";
    idempotencyKey: string;
    koreId: string;
    ownershipEvidenceSha256: string;
    authorityEvidenceSha256: string;
    expectedFreeze: {
        version: string;
        evidenceSha256: string;
        state: "FROZEN";
    };
}, {
    tenantId: string;
    correlationId: string;
    version: 1;
    records: {
        recordId: string;
        expectedVersion: string;
        beforeSha256: string;
    }[];
    reason: string;
    action: "RELEASE";
    idempotencyKey: string;
    koreId: string;
    ownershipEvidenceSha256: string;
    authorityEvidenceSha256: string;
    expectedFreeze: {
        version: string;
        evidenceSha256: string;
        state: "FROZEN";
    };
}>, z.ZodObject<{
    action: z.ZodLiteral<"CORRECT">;
    correctionEvidenceSha256: z.ZodString;
    preserveFreeze: z.ZodLiteral<true>;
    preserveHistory: z.ZodLiteral<true>;
    version: z.ZodLiteral<1>;
    tenantId: z.ZodString;
    koreId: z.ZodString;
    correlationId: z.ZodString;
    idempotencyKey: z.ZodString;
    reason: z.ZodEffects<z.ZodString, string, string>;
    ownershipEvidenceSha256: z.ZodString;
    authorityEvidenceSha256: z.ZodString;
    expectedFreeze: z.ZodObject<{
        state: z.ZodLiteral<"FROZEN">;
        version: z.ZodString;
        evidenceSha256: z.ZodString;
    }, "strict", z.ZodTypeAny, {
        version: string;
        evidenceSha256: string;
        state: "FROZEN";
    }, {
        version: string;
        evidenceSha256: string;
        state: "FROZEN";
    }>;
    records: z.ZodEffects<z.ZodArray<z.ZodObject<{
        recordId: z.ZodString;
        expectedVersion: z.ZodString;
        beforeSha256: z.ZodString;
    }, "strict", z.ZodTypeAny, {
        recordId: string;
        expectedVersion: string;
        beforeSha256: string;
    }, {
        recordId: string;
        expectedVersion: string;
        beforeSha256: string;
    }>, "many">, {
        recordId: string;
        expectedVersion: string;
        beforeSha256: string;
    }[], {
        recordId: string;
        expectedVersion: string;
        beforeSha256: string;
    }[]>;
}, "strict", z.ZodTypeAny, {
    tenantId: string;
    correlationId: string;
    version: 1;
    records: {
        recordId: string;
        expectedVersion: string;
        beforeSha256: string;
    }[];
    reason: string;
    action: "CORRECT";
    idempotencyKey: string;
    koreId: string;
    ownershipEvidenceSha256: string;
    authorityEvidenceSha256: string;
    expectedFreeze: {
        version: string;
        evidenceSha256: string;
        state: "FROZEN";
    };
    correctionEvidenceSha256: string;
    preserveFreeze: true;
    preserveHistory: true;
}, {
    tenantId: string;
    correlationId: string;
    version: 1;
    records: {
        recordId: string;
        expectedVersion: string;
        beforeSha256: string;
    }[];
    reason: string;
    action: "CORRECT";
    idempotencyKey: string;
    koreId: string;
    ownershipEvidenceSha256: string;
    authorityEvidenceSha256: string;
    expectedFreeze: {
        version: string;
        evidenceSha256: string;
        state: "FROZEN";
    };
    correctionEvidenceSha256: string;
    preserveFreeze: true;
    preserveHistory: true;
}>]>;
export type LedgerFreezeProposal = z.infer<typeof proposalSchema>;
export declare function prepareLedgerFreezeProposal(input: unknown): {
    status: "PREPARED_NOT_AUTHORIZED";
    executable: false;
    parameters: {
        tenantId: string;
        correlationId: string;
        version: 1;
        records: {
            recordId: string;
            expectedVersion: string;
            beforeSha256: string;
        }[];
        reason: string;
        action: "RELEASE";
        idempotencyKey: string;
        koreId: string;
        ownershipEvidenceSha256: string;
        authorityEvidenceSha256: string;
        expectedFreeze: {
            version: string;
            evidenceSha256: string;
            state: "FROZEN";
        };
    } | {
        tenantId: string;
        correlationId: string;
        version: 1;
        records: {
            recordId: string;
            expectedVersion: string;
            beforeSha256: string;
        }[];
        reason: string;
        action: "CORRECT";
        idempotencyKey: string;
        koreId: string;
        ownershipEvidenceSha256: string;
        authorityEvidenceSha256: string;
        expectedFreeze: {
            version: string;
            evidenceSha256: string;
            state: "FROZEN";
        };
        correctionEvidenceSha256: string;
        preserveFreeze: true;
        preserveHistory: true;
    };
    parametersSha256: string;
};
export {};
//# sourceMappingURL=ledgerFreezeProposal.d.ts.map