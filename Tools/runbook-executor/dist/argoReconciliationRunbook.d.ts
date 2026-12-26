import { z } from 'zod';
export type ArgoControlResult = {
    status: 'COMPLETED' | 'FAILED';
    exitCode: number;
    stdoutTail: string;
    stderrTail: string;
};
export declare const ARGO_RECONCILIATION_RUNBOOK_ID = "RB-ARGO-RECONCILIATION-CONTROL-001";
declare const recordSchema: z.ZodObject<{
    suspensionId: z.ZodString;
    controllers: z.ZodArray<z.ZodObject<{
        kind: z.ZodEnum<["deployment", "statefulset"]>;
        name: z.ZodString;
        uid: z.ZodString;
        replicas: z.ZodNumber;
        specSha256: z.ZodString;
    }, "strip", z.ZodTypeAny, {
        name: string;
        kind: "deployment" | "statefulset";
        uid: string;
        replicas: number;
        specSha256: string;
    }, {
        name: string;
        kind: "deployment" | "statefulset";
        uid: string;
        replicas: number;
        specSha256: string;
    }>, "many">;
    startedAt: z.ZodString;
    deadline: z.ZodString;
}, "strict", z.ZodTypeAny, {
    startedAt: string;
    deadline: string;
    suspensionId: string;
    controllers: {
        name: string;
        kind: "deployment" | "statefulset";
        uid: string;
        replicas: number;
        specSha256: string;
    }[];
}, {
    startedAt: string;
    deadline: string;
    suspensionId: string;
    controllers: {
        name: string;
        kind: "deployment" | "statefulset";
        uid: string;
        replicas: number;
        specSha256: string;
    }[];
}>;
type Suspension = z.infer<typeof recordSchema>;
export declare function argoHash(value: unknown): string;
export type ArgoDependencies = {
    now?: () => Date;
    run: (args: string[], input?: string) => Promise<string>;
    load: () => Promise<Suspension | null>;
    save: (record: Suspension) => Promise<void>;
    clear: () => Promise<void>;
    lock: () => Promise<() => Promise<void>>;
};
export declare const runArgoKubectl: ArgoDependencies['run'];
export declare function readArgoSnapshot(run: ArgoDependencies['run']): Promise<{
    snapshot: {
        controllers: {
            name: string;
            kind: "deployment" | "statefulset";
            uid: string;
            replicas: number;
            specSha256: string;
        }[];
        applications: {
            name: string;
            uid: string;
            specSha256: string;
        }[];
        applicationSets: {
            name: string;
            uid: string;
            specSha256: string;
        }[];
    };
    snapshotSha256: string;
    activeApplications: string[];
    documents: {
        metadata: {
            name: string;
            namespace: "argocd";
            uid: string;
            resourceVersion: string;
        };
        spec: Record<string, unknown>;
        status?: z.objectOutputType<{
            operationState: z.ZodOptional<z.ZodObject<{
                phase: z.ZodString;
            }, "strip", z.ZodTypeAny, {
                phase: string;
            }, {
                phase: string;
            }>>;
        }, z.ZodTypeAny, "passthrough"> | undefined;
        operation?: unknown;
    }[];
}>;
export declare function dispatchArgoReconciliationRunbook(correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>, dependencies?: ArgoDependencies): Promise<ArgoControlResult>;
export {};
//# sourceMappingURL=argoReconciliationRunbook.d.ts.map