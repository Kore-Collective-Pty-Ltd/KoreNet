export declare const BLOCKSCOUT_DUPLICATE_RELEASE_RUNBOOK_ID = "RB-BLOCKSCOUT-DUPLICATE-RELEASE-RETIRE-001";
export declare const BLOCKSCOUT_DUPLICATE_RELEASES: readonly ["korenet-akskoreneet-korechain-blockscout-backend", "korenet-akskoreneet-explorer"];
type ReleaseName = typeof BLOCKSCOUT_DUPLICATE_RELEASES[number];
type Target = {
    kind: string;
    name: string;
    resource: string;
    apiPath: string;
    helmStorage?: boolean;
};
export declare const blockscoutDuplicateTargets: (releaseName: ReleaseName) => readonly Target[];
export declare const BLOCKSCOUT_DUPLICATE_TARGETS: readonly Target[];
type Result = {
    status: string;
    exitCode: number;
    stdoutTail: string;
    stderrTail: string;
};
export declare function dispatchBlockscoutDuplicateReleaseRunbook(correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>): Result;
export {};
//# sourceMappingURL=blockscoutDuplicateReleaseRunbook.d.ts.map