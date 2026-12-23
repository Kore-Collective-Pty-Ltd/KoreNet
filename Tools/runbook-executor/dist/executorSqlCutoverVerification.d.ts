type Row = Record<string, unknown>;
export type CutoverReader = (query: string, tenantId: string) => Promise<Row[]>;
export declare function verifyExecutorSqlCutover(input: {
    tenantId: string;
    correlationId: string;
    sourceDatabase: string;
    targetDatabase: string;
    source: CutoverReader;
    target: CutoverReader;
}): Promise<{
    correlationId: string;
    tenantId: string;
    sourceDatabase: string;
    targetDatabase: string;
    eventType: string;
    timestampUtc: string;
    verdict: string;
    tables: {
        table: "runs" | "artifacts" | "operation_claims" | "evidence_exports" | "historical_evidence";
        sourceRows: number;
        targetRows: number;
        matched: boolean;
    }[];
    authorityCutover: boolean;
}>;
export {};
//# sourceMappingURL=executorSqlCutoverVerification.d.ts.map