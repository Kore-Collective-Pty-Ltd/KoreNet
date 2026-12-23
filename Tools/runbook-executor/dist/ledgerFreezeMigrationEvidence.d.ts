import type { PoolClient } from './sqlFacade';
import { z } from 'zod';
import { type TrustedAuthority } from './approvalEnvelope';
import { type LedgerFreezeMigrationEvidence, type LedgerFreezeMigrationRequest } from './ledgerFreezeSchemaMigration';
export declare const MIGRATION_EVIDENCE_SOURCE_CHANNEL = "korenet-treasury";
declare const kinds: readonly ["RECOVERY", "AZURE_ACCEPTANCE", "ROLE_REVIEW", "QUIESCENCE"];
export type MigrationEvidenceKind = typeof kinds[number];
declare const claimSchema: z.ZodObject<{
    version: z.ZodLiteral<1>;
    kind: z.ZodEnum<["RECOVERY", "AZURE_ACCEPTANCE", "ROLE_REVIEW", "QUIESCENCE"]>;
    status: z.ZodLiteral<"PASS">;
    tenantId: z.ZodString;
    runbookId: z.ZodLiteral<"RB-LEDGER-FREEZE-SCHEMA-MIGRATE-001">;
    host: z.ZodLiteral<"korenet-sql-san-prod.database.windows.net">;
    database: z.ZodLiteral<"KoreNetProd">;
    migrationSha256: z.ZodString;
    sourceCommit: z.ZodString;
    beforeSchemaSha256: z.ZodString;
    afterSchemaSha256: z.ZodString;
    authorityId: z.ZodString;
    authorityRole: z.ZodString;
    sourceChannel: z.ZodString;
    issuedAt: z.ZodString;
    expiresAt: z.ZodString;
    evidenceReference: z.ZodString;
    evidenceContentSha256: z.ZodString;
}, "strict", z.ZodTypeAny, {
    status: "PASS";
    runbookId: "RB-LEDGER-FREEZE-SCHEMA-MIGRATE-001";
    tenantId: string;
    host: "korenet-sql-san-prod.database.windows.net";
    authorityId: string;
    version: 1;
    authorityRole: string;
    sourceChannel: string;
    issuedAt: string;
    expiresAt: string;
    kind: "RECOVERY" | "AZURE_ACCEPTANCE" | "ROLE_REVIEW" | "QUIESCENCE";
    database: "KoreNetProd";
    migrationSha256: string;
    sourceCommit: string;
    beforeSchemaSha256: string;
    afterSchemaSha256: string;
    evidenceReference: string;
    evidenceContentSha256: string;
}, {
    status: "PASS";
    runbookId: "RB-LEDGER-FREEZE-SCHEMA-MIGRATE-001";
    tenantId: string;
    host: "korenet-sql-san-prod.database.windows.net";
    authorityId: string;
    version: 1;
    authorityRole: string;
    sourceChannel: string;
    issuedAt: string;
    expiresAt: string;
    kind: "RECOVERY" | "AZURE_ACCEPTANCE" | "ROLE_REVIEW" | "QUIESCENCE";
    database: "KoreNetProd";
    migrationSha256: string;
    sourceCommit: string;
    beforeSchemaSha256: string;
    afterSchemaSha256: string;
    evidenceReference: string;
    evidenceContentSha256: string;
}>;
export type MigrationEvidenceClaim = z.infer<typeof claimSchema>;
declare const referencesSchema: z.ZodObject<{
    RECOVERY: z.ZodObject<{
        correlationId: z.ZodString;
        name: z.ZodString;
        allowedIssuerIds: z.ZodArray<z.ZodString, "many">;
        report: z.ZodObject<{
            correlationId: z.ZodString;
            name: z.ZodString;
        }, "strict", z.ZodTypeAny, {
            correlationId: string;
            name: string;
        }, {
            correlationId: string;
            name: string;
        }>;
    }, "strict", z.ZodTypeAny, {
        correlationId: string;
        name: string;
        report: {
            correlationId: string;
            name: string;
        };
        allowedIssuerIds: string[];
    }, {
        correlationId: string;
        name: string;
        report: {
            correlationId: string;
            name: string;
        };
        allowedIssuerIds: string[];
    }>;
    AZURE_ACCEPTANCE: z.ZodObject<{
        correlationId: z.ZodString;
        name: z.ZodString;
        allowedIssuerIds: z.ZodArray<z.ZodString, "many">;
        report: z.ZodObject<{
            correlationId: z.ZodString;
            name: z.ZodString;
        }, "strict", z.ZodTypeAny, {
            correlationId: string;
            name: string;
        }, {
            correlationId: string;
            name: string;
        }>;
    }, "strict", z.ZodTypeAny, {
        correlationId: string;
        name: string;
        report: {
            correlationId: string;
            name: string;
        };
        allowedIssuerIds: string[];
    }, {
        correlationId: string;
        name: string;
        report: {
            correlationId: string;
            name: string;
        };
        allowedIssuerIds: string[];
    }>;
    ROLE_REVIEW: z.ZodObject<{
        correlationId: z.ZodString;
        name: z.ZodString;
        allowedIssuerIds: z.ZodArray<z.ZodString, "many">;
        report: z.ZodObject<{
            correlationId: z.ZodString;
            name: z.ZodString;
        }, "strict", z.ZodTypeAny, {
            correlationId: string;
            name: string;
        }, {
            correlationId: string;
            name: string;
        }>;
    }, "strict", z.ZodTypeAny, {
        correlationId: string;
        name: string;
        report: {
            correlationId: string;
            name: string;
        };
        allowedIssuerIds: string[];
    }, {
        correlationId: string;
        name: string;
        report: {
            correlationId: string;
            name: string;
        };
        allowedIssuerIds: string[];
    }>;
    QUIESCENCE: z.ZodObject<{
        correlationId: z.ZodString;
        name: z.ZodString;
        allowedIssuerIds: z.ZodArray<z.ZodString, "many">;
        report: z.ZodObject<{
            correlationId: z.ZodString;
            name: z.ZodString;
        }, "strict", z.ZodTypeAny, {
            correlationId: string;
            name: string;
        }, {
            correlationId: string;
            name: string;
        }>;
    }, "strict", z.ZodTypeAny, {
        correlationId: string;
        name: string;
        report: {
            correlationId: string;
            name: string;
        };
        allowedIssuerIds: string[];
    }, {
        correlationId: string;
        name: string;
        report: {
            correlationId: string;
            name: string;
        };
        allowedIssuerIds: string[];
    }>;
}, "strict", z.ZodTypeAny, {
    RECOVERY: {
        correlationId: string;
        name: string;
        report: {
            correlationId: string;
            name: string;
        };
        allowedIssuerIds: string[];
    };
    AZURE_ACCEPTANCE: {
        correlationId: string;
        name: string;
        report: {
            correlationId: string;
            name: string;
        };
        allowedIssuerIds: string[];
    };
    ROLE_REVIEW: {
        correlationId: string;
        name: string;
        report: {
            correlationId: string;
            name: string;
        };
        allowedIssuerIds: string[];
    };
    QUIESCENCE: {
        correlationId: string;
        name: string;
        report: {
            correlationId: string;
            name: string;
        };
        allowedIssuerIds: string[];
    };
}, {
    RECOVERY: {
        correlationId: string;
        name: string;
        report: {
            correlationId: string;
            name: string;
        };
        allowedIssuerIds: string[];
    };
    AZURE_ACCEPTANCE: {
        correlationId: string;
        name: string;
        report: {
            correlationId: string;
            name: string;
        };
        allowedIssuerIds: string[];
    };
    ROLE_REVIEW: {
        correlationId: string;
        name: string;
        report: {
            correlationId: string;
            name: string;
        };
        allowedIssuerIds: string[];
    };
    QUIESCENCE: {
        correlationId: string;
        name: string;
        report: {
            correlationId: string;
            name: string;
        };
        allowedIssuerIds: string[];
    };
}>;
export type MigrationEvidenceReferences = z.infer<typeof referencesSchema>;
export declare function migrationEvidenceSigningPayload(claim: MigrationEvidenceClaim): Buffer;
export declare class PersistedLedgerFreezeMigrationEvidence implements LedgerFreezeMigrationEvidence {
    private readonly tenantId;
    private readonly loadCurrentAuthorities;
    private readonly now;
    private readonly references;
    constructor(tenantId: string, references: unknown, loadCurrentAuthorities: () => Promise<readonly TrustedAuthority[]>, now?: () => Date);
    private attestations;
    inspectPrerequisites(request: LedgerFreezeMigrationRequest, artifact: Buffer, client: PoolClient): Promise<{
        verified: boolean;
        checks: {
            kind: MigrationEvidenceKind;
            verified: boolean;
            blocker: string | null;
        }[];
        blockers: string[];
        executionAuthorized: false;
    }>;
    verifyPrerequisites(request: LedgerFreezeMigrationRequest, artifact: Buffer, client: PoolClient): Promise<void>;
    verifyInstalled(request: LedgerFreezeMigrationRequest, client: PoolClient): Promise<void>;
}
export {};
//# sourceMappingURL=ledgerFreezeMigrationEvidence.d.ts.map