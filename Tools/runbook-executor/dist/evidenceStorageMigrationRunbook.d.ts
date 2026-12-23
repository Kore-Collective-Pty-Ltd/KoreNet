import { z } from 'zod';
export declare const EVIDENCE_STORAGE_MIGRATION_RUNBOOK_ID = "RB-EXECUTOR-EVIDENCE-STORAGE-MIGRATE-001";
declare const resource: z.ZodObject<{
    metadata: z.ZodObject<{
        name: z.ZodString;
        namespace: z.ZodOptional<z.ZodString>;
        uid: z.ZodString;
        resourceVersion: z.ZodString;
        deletionTimestamp: z.ZodOptional<z.ZodString>;
        generation: z.ZodOptional<z.ZodNumber>;
    }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
        name: z.ZodString;
        namespace: z.ZodOptional<z.ZodString>;
        uid: z.ZodString;
        resourceVersion: z.ZodString;
        deletionTimestamp: z.ZodOptional<z.ZodString>;
        generation: z.ZodOptional<z.ZodNumber>;
    }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
        name: z.ZodString;
        namespace: z.ZodOptional<z.ZodString>;
        uid: z.ZodString;
        resourceVersion: z.ZodString;
        deletionTimestamp: z.ZodOptional<z.ZodString>;
        generation: z.ZodOptional<z.ZodNumber>;
    }, z.ZodTypeAny, "passthrough">>;
    spec: z.ZodRecord<z.ZodString, z.ZodUnknown>;
    status: z.ZodOptional<z.ZodRecord<z.ZodString, z.ZodUnknown>>;
}, "passthrough", z.ZodTypeAny, z.objectOutputType<{
    metadata: z.ZodObject<{
        name: z.ZodString;
        namespace: z.ZodOptional<z.ZodString>;
        uid: z.ZodString;
        resourceVersion: z.ZodString;
        deletionTimestamp: z.ZodOptional<z.ZodString>;
        generation: z.ZodOptional<z.ZodNumber>;
    }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
        name: z.ZodString;
        namespace: z.ZodOptional<z.ZodString>;
        uid: z.ZodString;
        resourceVersion: z.ZodString;
        deletionTimestamp: z.ZodOptional<z.ZodString>;
        generation: z.ZodOptional<z.ZodNumber>;
    }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
        name: z.ZodString;
        namespace: z.ZodOptional<z.ZodString>;
        uid: z.ZodString;
        resourceVersion: z.ZodString;
        deletionTimestamp: z.ZodOptional<z.ZodString>;
        generation: z.ZodOptional<z.ZodNumber>;
    }, z.ZodTypeAny, "passthrough">>;
    spec: z.ZodRecord<z.ZodString, z.ZodUnknown>;
    status: z.ZodOptional<z.ZodRecord<z.ZodString, z.ZodUnknown>>;
}, z.ZodTypeAny, "passthrough">, z.objectInputType<{
    metadata: z.ZodObject<{
        name: z.ZodString;
        namespace: z.ZodOptional<z.ZodString>;
        uid: z.ZodString;
        resourceVersion: z.ZodString;
        deletionTimestamp: z.ZodOptional<z.ZodString>;
        generation: z.ZodOptional<z.ZodNumber>;
    }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
        name: z.ZodString;
        namespace: z.ZodOptional<z.ZodString>;
        uid: z.ZodString;
        resourceVersion: z.ZodString;
        deletionTimestamp: z.ZodOptional<z.ZodString>;
        generation: z.ZodOptional<z.ZodNumber>;
    }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
        name: z.ZodString;
        namespace: z.ZodOptional<z.ZodString>;
        uid: z.ZodString;
        resourceVersion: z.ZodString;
        deletionTimestamp: z.ZodOptional<z.ZodString>;
        generation: z.ZodOptional<z.ZodNumber>;
    }, z.ZodTypeAny, "passthrough">>;
    spec: z.ZodRecord<z.ZodString, z.ZodUnknown>;
    status: z.ZodOptional<z.ZodRecord<z.ZodString, z.ZodUnknown>>;
}, z.ZodTypeAny, "passthrough">>;
type Resource = z.infer<typeof resource>;
type Result = {
    status: string;
    exitCode: number;
    stdoutTail: string;
    stderrTail: string;
};
export type MigrationDependencies = {
    kube: (args: string[], input?: string) => string;
    verifier: () => string;
    preflight: () => void;
};
export declare function evidenceMigrationJob(correlationId: string, parameters: Record<string, unknown>): Record<string, unknown>;
export declare function evidenceVolumePatch(deployment: Resource, expectedUid: string, expectedVersion: string): unknown[];
export declare function dispatchEvidenceStorageMigrationRunbook(correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>, dependencies?: MigrationDependencies, detached?: boolean): Result;
export declare function runEvidenceMigrationWorker(): Promise<void>;
export {};
//# sourceMappingURL=evidenceStorageMigrationRunbook.d.ts.map