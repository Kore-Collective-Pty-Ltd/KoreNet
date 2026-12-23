export declare const MCP_CATALOG_SYNC_RUNBOOK_ID = "RB-MCP-CATALOG-SYNC-001";
export type McpCatalogSyncResult = {
    status: 'COMPLETED' | 'FAILED';
    exitCode: number;
    stdoutTail: string;
    stderrTail: string;
};
type CommandResult = {
    status: number | null;
    stdout: string;
    stderr: string;
};
export type CatalogKubectlRunner = (args: string[]) => CommandResult;
export type CatalogHttpRunner = (url: string) => CommandResult;
export type CatalogSleeper = (seconds: number) => void;
export declare function dispatchMcpCatalogSyncRunbook(correlationId: string, runbookId: string, parameters: Record<string, unknown>, kubectlRunner?: CatalogKubectlRunner, httpRunner?: CatalogHttpRunner, sleeper?: CatalogSleeper): McpCatalogSyncResult;
export {};
//# sourceMappingURL=mcpCatalogSyncRunbook.d.ts.map