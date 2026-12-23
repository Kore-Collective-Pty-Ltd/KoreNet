import { z } from 'zod';
import type { ReleaseDatabase } from './teamsR1ReviewReleaseRunbook';
/**
 * Produces the restore evidence RB-TEAMS-R1-REVIEW-RELEASE-001 requires by checking a
 * restored copy. It never performs a backup or restore and never reads row contents.
 */
export declare const REQUIRED_TABLES: readonly ["teams.teams_case", "teams.teams_approval", "teams.teams_approval_decision", "teams.teams_audit_log"];
export declare const backupEvidenceRequestSchema: z.ZodEffects<z.ZodObject<{
    sourceHost: z.ZodString;
    restoredHost: z.ZodString;
    sourceSha: z.ZodString;
    evidenceId: z.ZodString;
}, "strict", z.ZodTypeAny, {
    sourceSha: string;
    evidenceId: string;
    sourceHost: string;
    restoredHost: string;
}, {
    sourceSha: string;
    evidenceId: string;
    sourceHost: string;
    restoredHost: string;
}>, {
    sourceSha: string;
    evidenceId: string;
    sourceHost: string;
    restoredHost: string;
}, {
    sourceSha: string;
    evidenceId: string;
    sourceHost: string;
    restoredHost: string;
}>;
export interface BackupEvidenceDependencies {
    database(restoredHost: string): ReleaseDatabase;
    now(): Date;
}
export declare function buildTeamsRestoreEvidence(input: unknown, dependencies?: BackupEvidenceDependencies): Promise<{
    evidence: {
        database: "KoreNetProd";
        host: string;
        restoreVerified: true;
        verifiedAtUtc: string;
        sourceSha: string;
        evidenceId: string;
    };
    serialized: string;
    sha256: string;
    restoredHost: string;
    tableCounts: Record<string, number>;
}>;
//# sourceMappingURL=teamsReviewBackupEvidence.d.ts.map