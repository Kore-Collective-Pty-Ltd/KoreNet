export type DuplicateRunbookRegistrationDetail = {
    runbookId: string;
    keptIndex: number;
    suppressedIndexes: number[];
    keptImplementationStatus?: string;
    suppressedImplementationStatuses: Array<string | undefined>;
    keptExecutionPath?: string;
    suppressedExecutionPaths: Array<string | undefined>;
    mergedFields: string[];
};
export type RunbookRegistryDedupeResult<T> = {
    runbooks: T[];
    duplicateRunbookIds: string[];
    suppressedRegistrationCount: number;
    suppressedDuplicates: DuplicateRunbookRegistrationDetail[];
};
/**
 * Canonicalizes the inventory view for exact runbookId collisions. Concrete
 * READY/bound registrations outrank registration-only, pending, sparse, or
 * stale rows; equal-quality rows keep first-seen order. The winning row is
 * then enriched only with fields it does not already define, so a sparse
 * registry shadow cannot erase the executable binding or spec metadata carried
 * by a suppressed duplicate. Conflicting winner values always win. Entries
 * keyed only by runbookIdPattern are not collapsed because they describe
 * templates rather than a concrete registered runbook.
 */
export declare function dedupeRunbookRegistrations<T extends object>(entries: readonly T[]): RunbookRegistryDedupeResult<T>;
//# sourceMappingURL=runbookRegistryDedupe.d.ts.map