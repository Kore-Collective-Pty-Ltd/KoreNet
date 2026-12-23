import sql from 'mssql';
export declare const DC10_SQL_TABLES: readonly [{
    readonly domain: "PAYMENT_LIFECYCLE";
    readonly schema: "payments";
    readonly table: "payment_instructions";
}, {
    readonly domain: "SETTLEMENT_STATE";
    readonly schema: "settlement";
    readonly table: "bank_statements";
}, {
    readonly domain: "SETTLEMENT_STATE";
    readonly schema: "settlement";
    readonly table: "bank_statement_entries";
}, {
    readonly domain: "SETTLEMENT_STATE";
    readonly schema: "settlement";
    readonly table: "bank_acknowledgements";
}, {
    readonly domain: "SETTLEMENT_STATE";
    readonly schema: "settlement";
    readonly table: "settlements";
}, {
    readonly domain: "LEDGER_ENTRIES";
    readonly schema: "ledger";
    readonly table: "accounts";
}, {
    readonly domain: "RECONCILIATION_STATE";
    readonly schema: "reconciliation";
    readonly table: "breaks";
}];
export declare function dc10SqlTriggerDefinition(target: typeof DC10_SQL_TABLES[number]): string;
export type Dc10ObservationRuntime = {
    now(): number;
    wait(milliseconds: number, signal?: AbortSignal): Promise<void>;
};
export declare class Dc10SqlWriterControl {
    private readonly pool;
    private readonly expectedDatabase;
    private readonly observation;
    constructor(pool: sql.ConnectionPool, expectedDatabase: string, observation?: Dc10ObservationRuntime);
    freeze(input: {
        domains: string[];
        correlationId: string;
        writerPrincipals: string[];
    }): Promise<{
        correlationId: string;
        database: string;
        provider: string;
        domains: ("PAYMENT_LIFECYCLE" | "SETTLEMENT_STATE" | "LEDGER_ENTRIES" | "RECONCILIATION_STATE")[];
        frozen: boolean;
        generations: any[];
        priorWritersDrained: boolean;
        writerPrincipals: string[];
        writerBypassPermissionsVerified: boolean;
        settleWindowObserved: boolean;
        scope: string;
    }>;
    observeFrozen(input: {
        freezeReceipt: Awaited<ReturnType<Dc10SqlWriterControl['freeze']>>;
        minimumSeconds?: number;
        signal?: AbortSignal;
    }): Promise<{
        correlationId: string;
        database: string;
        provider: string;
        scope: string;
        domains: ("PAYMENT_LIFECYCLE" | "SETTLEMENT_STATE" | "LEDGER_ENTRIES" | "RECONCILIATION_STATE")[];
        generations: {
            generation: string;
            domain: "PAYMENT_LIFECYCLE" | "SETTLEMENT_STATE" | "LEDGER_ENTRIES" | "RECONCILIATION_STATE";
        }[];
        eventType: string;
        startedAt: string;
        timestampUtc: string;
        observedSeconds: number;
        settleWindowObserved: boolean;
        samples: number;
        coveredSqlWritersQuiesced: boolean;
        coveredSqlInFlightMutations: number;
        postgresSourceQuiesced: boolean;
    }>;
}
//# sourceMappingURL=dc10SqlWriterControl.d.ts.map