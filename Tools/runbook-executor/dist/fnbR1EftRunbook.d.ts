import type { ExecutorPersistence } from './executorPersistence';
export declare const FNB_R1_EFT_RUNBOOK_ID = "RB-FNB-BW-MAIDEN-ZAR1-EFT-TRIAL-001";
export declare function prepareFnbR1BindingFromSpec(specification: unknown, beneficiaryRecord: unknown, sourceAccount: string | undefined, validUntil: string, now?: Date): string;
export declare function prepareFnbR1Eft(parameters: unknown, bindingJson: string, now?: Date): {
    request: {
        executionIntentObject: {
            runbookId: "RB-FNB-BW-MAIDEN-ZAR1-EFT-TRIAL-001";
            requestedAction: "FNB_R1_EFT_TRIAL";
        };
        tenantId: "c44685be-fd01-4433-a3b6-c46d3e11b82c";
        causationId: string;
        execute: boolean;
        idempotencyId: string;
        bindingSha256: string;
        amount: "1.00";
        currency: "ZAR";
        reference: string;
        environment: "QA" | "LIVE";
        creationDateTime: string;
    };
    body: string;
    payloadSha256: string;
    paymentBacking: {
        tenantId: "c44685be-fd01-4433-a3b6-c46d3e11b82c";
        currency: "ZAR";
        evidenceSha256: string;
        paymentKoreId: string;
        masterVaultId: string;
        escrowVaultId: string;
        insuranceVaultId: string;
    } | undefined;
};
export declare function prepareFnbR1Parameters(input: {
    environment: 'QA' | 'LIVE';
    reference: string;
    idempotencyId: string;
    causationId: string;
    execute: boolean;
}, bindingJson: string, now?: Date): {
    executionIntentObject: {
        runbookId: "RB-FNB-BW-MAIDEN-ZAR1-EFT-TRIAL-001";
        requestedAction: "FNB_R1_EFT_TRIAL";
    };
    tenantId: "c44685be-fd01-4433-a3b6-c46d3e11b82c";
    causationId: string;
    execute: boolean;
    idempotencyId: string;
    bindingSha256: string;
    amount: "1.00";
    currency: "ZAR";
    reference: string;
    environment: "QA" | "LIVE";
    creationDateTime: string;
};
export type FnbEftResult<RunbookId extends string> = {
    status: 'COMPLETED' | 'FAILED';
    runbookId: RunbookId;
    correlationId: string;
    executedAt: string;
    executionStatus: 'VALIDATED_NOT_SUBMITTED' | 'UNKNOWN';
    submissionAttempted: boolean;
    movementExecuted: false | null;
    beneficiaryCreditConfirmed: false;
    environment: 'QA' | 'LIVE';
    payloadSha256: string;
    responseSha256?: string;
    upstreamStatus?: number;
    evidenceId?: string;
};
export type FnbR1EftResult = FnbEftResult<typeof FNB_R1_EFT_RUNBOOK_ID>;
export type PreparedFnbEft = Omit<ReturnType<typeof prepareFnbR1Eft>, 'request'> & {
    request: Omit<ReturnType<typeof prepareFnbR1Eft>['request'], 'amount' | 'executionIntentObject'> & {
        amount: string;
    };
};
type Options = {
    parameters: Record<string, unknown>;
    correlationId: string;
    env?: NodeJS.ProcessEnv;
    request?: typeof fetch;
    now?: Date;
    persistence?: Pick<ExecutorPersistence, 'claimOperation' | 'putArtifact'>;
};
export declare function executeFnbR1Eft(options: Options): Promise<FnbR1EftResult>;
export declare function executePreparedFnbEft<RunbookId extends string>(options: Options, prepared: PreparedFnbEft, runbookId: RunbookId, sendEnableVariable: string): Promise<FnbEftResult<RunbookId>>;
export {};
//# sourceMappingURL=fnbR1EftRunbook.d.ts.map