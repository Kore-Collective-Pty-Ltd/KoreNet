import { z } from 'zod';
export declare const FABRIC_DB_ORCHESTRATION_ID = "RB-FABRICDB-ORCHESTRATION-001";
export declare const fabricDbOrchestrationSchema: z.ZodObject<{
    tenantId: z.ZodString;
    mode: z.ZodDefault<z.ZodEnum<["plan", "verify"]>>;
    requiredMigrationIds: z.ZodEffects<z.ZodArray<z.ZodString, "many">, string[], string[]>;
    executionIntentObject: z.ZodObject<{
        runbookId: z.ZodLiteral<"RB-FABRICDB-ORCHESTRATION-001">;
        requestedAction: z.ZodLiteral<"VERIFY_FABRICDB_MIGRATION_HISTORY">;
        verificationOnly: z.ZodLiteral<true>;
        movesMoney: z.ZodLiteral<false>;
    }, "strict", z.ZodTypeAny, {
        runbookId: "RB-FABRICDB-ORCHESTRATION-001";
        requestedAction: "VERIFY_FABRICDB_MIGRATION_HISTORY";
        verificationOnly: true;
        movesMoney: false;
    }, {
        runbookId: "RB-FABRICDB-ORCHESTRATION-001";
        requestedAction: "VERIFY_FABRICDB_MIGRATION_HISTORY";
        verificationOnly: true;
        movesMoney: false;
    }>;
}, "strict", z.ZodTypeAny, {
    executionIntentObject: {
        runbookId: "RB-FABRICDB-ORCHESTRATION-001";
        requestedAction: "VERIFY_FABRICDB_MIGRATION_HISTORY";
        verificationOnly: true;
        movesMoney: false;
    };
    tenantId: string;
    mode: "verify" | "plan";
    requiredMigrationIds: string[];
}, {
    executionIntentObject: {
        runbookId: "RB-FABRICDB-ORCHESTRATION-001";
        requestedAction: "VERIFY_FABRICDB_MIGRATION_HISTORY";
        verificationOnly: true;
        movesMoney: false;
    };
    tenantId: string;
    requiredMigrationIds: string[];
    mode?: "verify" | "plan" | undefined;
}>;
type FailureEvent = {
    correlationId: string;
    tenantId: string;
    causationId: string;
    timestampUtc: string;
    source: string;
    severity: 'HIGH';
    eventType: string;
};
type Dependencies = {
    env: NodeJS.ProcessEnv;
    reportFailure(event: FailureEvent): Promise<void>;
};
export declare function dispatchFabricDbOrchestrationRunbook(parameters: unknown, correlationId: string, dependencies: Dependencies): Promise<{
    status: string;
    exitCode: number;
    stderrTail: string;
    stdoutTail: string;
}>;
export {};
//# sourceMappingURL=fabricDbOrchestrationRunbook.d.ts.map