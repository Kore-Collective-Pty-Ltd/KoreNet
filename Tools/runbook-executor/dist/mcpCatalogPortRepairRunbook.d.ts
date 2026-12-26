export declare const MCP_CATALOG_PORT_REPAIR_RUNBOOK_ID = "RB-MCP-CATALOG-PORT-REPAIR-001";
export type McpCatalogPortRepairResult = {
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
export type PortRepairKubectlRunner = (args: string[]) => CommandResult;
export type PortRepairPlanEntry = {
    key: string;
    service: string;
    namespace: string;
    urlPort: number;
    servicePorts: number[];
    action: 'REPAIR' | 'OK' | 'SERVICE_MISSING' | 'OUT_OF_SCOPE' | 'AMBIGUOUS';
    newBaseUrl?: string;
};
/** Parse ``http(s)://<svc>.<ns>.svc.cluster.local[:port][/path]``; null for anything else. */
export declare function parseClusterUrl(url: unknown): {
    service: string;
    namespace: string;
    port: number;
    rebuild: (port: number) => string;
} | null;
export declare function planRepairs(servers: Array<Record<string, unknown>>, runner: PortRepairKubectlRunner): PortRepairPlanEntry[];
export declare function dispatchMcpCatalogPortRepairRunbook(correlationId: string, runbookId: string, parameters: Record<string, unknown>, kubectlRunner?: PortRepairKubectlRunner): McpCatalogPortRepairResult;
export {};
//# sourceMappingURL=mcpCatalogPortRepairRunbook.d.ts.map