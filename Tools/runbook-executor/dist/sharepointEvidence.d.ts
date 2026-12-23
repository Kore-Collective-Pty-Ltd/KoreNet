export type EvidenceSyncLogger = (severity: 'LOW' | 'MEDIUM' | 'HIGH', message: string, data?: unknown) => void;
type SyncRoot = {
    local: string;
    remotePrefix: string;
};
export type SyncResult = {
    uploaded: number;
    skipped: number;
    errors: number;
    stalled: number;
};
export declare function sharepointEvidenceRoots(repoRoot: string): Promise<SyncRoot[]>;
export declare class SharePointEvidenceSync {
    private readonly logger;
    private credential;
    private token;
    private readonly seen;
    private readonly foldersEnsured;
    private running;
    constructor(logger: EvidenceSyncLogger);
    private accessToken;
    private ensureFolder;
    uploadFile(localPath: string, remoteRelPath: string): Promise<void>;
    syncOnce(roots: SyncRoot[], budgetMs?: number): Promise<SyncResult>;
    runCycle(roots: SyncRoot[]): Promise<void>;
}
/**
 * Starts a periodic evidence sync loop. Returns a stop function.
 * Never throws — all errors are logged and retried on the next cycle.
 */
export declare function startEvidenceSharePointSync(repoRoot: string, logger: EvidenceSyncLogger): () => void;
export {};
//# sourceMappingURL=sharepointEvidence.d.ts.map