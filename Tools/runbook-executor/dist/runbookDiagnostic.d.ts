import type { ExecutorPersistence } from './executorPersistence';
export declare function sanitizedPcfSchemaDiagnostic(stdoutTail: string, correlationId: string): Record<string, string | boolean>;
export declare function retainPcfFailureDiagnostic(store: Pick<ExecutorPersistence, 'putArtifact'>, tenantId: string, correlationId: string, dispatched: {
    status: string;
    exitCode: number | null;
    stdoutTail: string;
}): Promise<string>;
export declare function sanitizedRunbookReason(stdoutTail: string): string;
//# sourceMappingURL=runbookDiagnostic.d.ts.map