import { z } from 'zod';
export declare const TEAMS_R1_REVIEW_RELEASE_RUNBOOK_ID = "RB-TEAMS-R1-REVIEW-RELEASE-001";
export declare const teamsR1ReviewReleaseSchema: z.ZodObject<{
    sourceSha: z.ZodString;
    expectedClusterUid: z.ZodString;
    service: z.ZodObject<{
        uid: z.ZodString;
        resourceVersion: z.ZodString;
        templateSha256: z.ZodString;
    }, "strict", z.ZodTypeAny, {
        uid: string;
        resourceVersion: string;
        templateSha256: string;
    }, {
        uid: string;
        resourceVersion: string;
        templateSha256: string;
    }>;
    bot: z.ZodObject<{
        uid: z.ZodString;
        resourceVersion: z.ZodString;
        templateSha256: z.ZodString;
    }, "strict", z.ZodTypeAny, {
        uid: string;
        resourceVersion: string;
        templateSha256: string;
    }, {
        uid: string;
        resourceVersion: string;
        templateSha256: string;
    }>;
    serviceImage: z.ZodEffects<z.ZodString, string, string>;
    botImage: z.ZodEffects<z.ZodString, string, string>;
    serviceRollbackImage: z.ZodEffects<z.ZodString, string, string>;
    botRollbackImage: z.ZodEffects<z.ZodString, string, string>;
    expectedDatabaseHost: z.ZodString;
    expectedDatabaseName: z.ZodLiteral<"KoreNetProd">;
    migrationSha256: z.ZodString;
    backupEvidenceSha256: z.ZodString;
    authenticationConfigurationSha256: z.ZodString;
    configuration: z.ZodObject<{
        tenantId: z.ZodLiteral<"c44685be-fd01-4433-a3b6-c46d3e11b82c">;
        audience: z.ZodString;
        scope: z.ZodString;
        oauthConnectionName: z.ZodString;
        bridgeEndpoint: z.ZodEffects<z.ZodString, string, string>;
        database: z.ZodObject<{
            name: z.ZodString;
            key: z.ZodString;
        }, "strict", z.ZodTypeAny, {
            name: string;
            key: string;
        }, {
            name: string;
            key: string;
        }>;
        cardSigningKey: z.ZodObject<{
            name: z.ZodString;
            key: z.ZodString;
        }, "strict", z.ZodTypeAny, {
            name: string;
            key: string;
        }, {
            name: string;
            key: string;
        }>;
        notificationWebhook: z.ZodObject<{
            name: z.ZodString;
            key: z.ZodString;
        }, "strict", z.ZodTypeAny, {
            name: string;
            key: string;
        }, {
            name: string;
            key: string;
        }>;
        serviceBusNamespace: z.ZodString;
    }, "strict", z.ZodTypeAny, {
        tenantId: "c44685be-fd01-4433-a3b6-c46d3e11b82c";
        scope: string;
        database: {
            name: string;
            key: string;
        };
        serviceBusNamespace: string;
        audience: string;
        oauthConnectionName: string;
        bridgeEndpoint: string;
        cardSigningKey: {
            name: string;
            key: string;
        };
        notificationWebhook: {
            name: string;
            key: string;
        };
    }, {
        tenantId: "c44685be-fd01-4433-a3b6-c46d3e11b82c";
        scope: string;
        database: {
            name: string;
            key: string;
        };
        serviceBusNamespace: string;
        audience: string;
        oauthConnectionName: string;
        bridgeEndpoint: string;
        cardSigningKey: {
            name: string;
            key: string;
        };
        notificationWebhook: {
            name: string;
            key: string;
        };
    }>;
    execute: z.ZodDefault<z.ZodBoolean>;
    executionIntentObject: z.ZodObject<{
        runbookId: z.ZodLiteral<"RB-TEAMS-R1-REVIEW-RELEASE-001">;
        requestedAction: z.ZodLiteral<"RELEASE_TEAMS_R1_REVIEW">;
        financialExecution: z.ZodLiteral<false>;
    }, "strict", z.ZodTypeAny, {
        runbookId: "RB-TEAMS-R1-REVIEW-RELEASE-001";
        requestedAction: "RELEASE_TEAMS_R1_REVIEW";
        financialExecution: false;
    }, {
        runbookId: "RB-TEAMS-R1-REVIEW-RELEASE-001";
        requestedAction: "RELEASE_TEAMS_R1_REVIEW";
        financialExecution: false;
    }>;
}, "strict", z.ZodTypeAny, {
    executionIntentObject: {
        runbookId: "RB-TEAMS-R1-REVIEW-RELEASE-001";
        requestedAction: "RELEASE_TEAMS_R1_REVIEW";
        financialExecution: false;
    };
    execute: boolean;
    expectedClusterUid: string;
    sourceSha: string;
    backupEvidenceSha256: string;
    service: {
        uid: string;
        resourceVersion: string;
        templateSha256: string;
    };
    configuration: {
        tenantId: "c44685be-fd01-4433-a3b6-c46d3e11b82c";
        scope: string;
        database: {
            name: string;
            key: string;
        };
        serviceBusNamespace: string;
        audience: string;
        oauthConnectionName: string;
        bridgeEndpoint: string;
        cardSigningKey: {
            name: string;
            key: string;
        };
        notificationWebhook: {
            name: string;
            key: string;
        };
    };
    migrationSha256: string;
    bot: {
        uid: string;
        resourceVersion: string;
        templateSha256: string;
    };
    serviceImage: string;
    botImage: string;
    serviceRollbackImage: string;
    botRollbackImage: string;
    expectedDatabaseHost: string;
    expectedDatabaseName: "KoreNetProd";
    authenticationConfigurationSha256: string;
}, {
    executionIntentObject: {
        runbookId: "RB-TEAMS-R1-REVIEW-RELEASE-001";
        requestedAction: "RELEASE_TEAMS_R1_REVIEW";
        financialExecution: false;
    };
    expectedClusterUid: string;
    sourceSha: string;
    backupEvidenceSha256: string;
    service: {
        uid: string;
        resourceVersion: string;
        templateSha256: string;
    };
    configuration: {
        tenantId: "c44685be-fd01-4433-a3b6-c46d3e11b82c";
        scope: string;
        database: {
            name: string;
            key: string;
        };
        serviceBusNamespace: string;
        audience: string;
        oauthConnectionName: string;
        bridgeEndpoint: string;
        cardSigningKey: {
            name: string;
            key: string;
        };
        notificationWebhook: {
            name: string;
            key: string;
        };
    };
    migrationSha256: string;
    bot: {
        uid: string;
        resourceVersion: string;
        templateSha256: string;
    };
    serviceImage: string;
    botImage: string;
    serviceRollbackImage: string;
    botRollbackImage: string;
    expectedDatabaseHost: string;
    expectedDatabaseName: "KoreNetProd";
    authenticationConfigurationSha256: string;
    execute?: boolean | undefined;
}>;
export interface ReleaseDatabase {
    connect(): Promise<unknown>;
    query(sql: string, values?: unknown[]): Promise<{
        rows: Record<string, unknown>[];
    }>;
    end(): Promise<void>;
}
export interface TeamsReleaseDependencies {
    command(args: string[]): Promise<string>;
    readArtifact(kind: 'migration' | 'backup'): Promise<string>;
    database(role: 'migration' | 'application', expectedHost: string): ReleaseDatabase;
    now(): Date;
}
export declare function dispatchTeamsR1ReviewRelease(correlationId: string, confirmationPhrase: string, runbookId: string, input: unknown, dependencies?: TeamsReleaseDependencies): Promise<{
    status: string;
    exitCode: number;
    stderrTail: string;
    stdoutTail: string;
}>;
//# sourceMappingURL=teamsR1ReviewReleaseRunbook.d.ts.map