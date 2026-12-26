import { z } from 'zod';
export declare const GENESIS_GAP_CLOSURE_RUNBOOK_ID = "RB-GENESIS-BRIDGE-ARENA-GAP-CLOSURE-001";
declare const parametersSchema: z.ZodObject<{
    stage: z.ZodEnum<["S01", "S02", "S03", "S04", "S05", "S06", "S07", "S08", "S09", "S10"]>;
    evidenceSha256: z.ZodArray<z.ZodString, "many">;
    stageApprovalSha256: z.ZodString;
    priorStageReceiptSha256: z.ZodDefault<z.ZodArray<z.ZodString, "many">>;
    correlationId: z.ZodString;
    execute: z.ZodDefault<z.ZodBoolean>;
    executionIntentObject: z.ZodObject<{
        requestedAction: z.ZodLiteral<"RECORD_GAP_CLOSURE_STAGE">;
        movesMoney: z.ZodLiteral<false>;
        genesisActivation: z.ZodLiteral<false>;
    }, "strict", z.ZodTypeAny, {
        requestedAction: "RECORD_GAP_CLOSURE_STAGE";
        movesMoney: false;
        genesisActivation: false;
    }, {
        requestedAction: "RECORD_GAP_CLOSURE_STAGE";
        movesMoney: false;
        genesisActivation: false;
    }>;
}, "strict", z.ZodTypeAny, {
    executionIntentObject: {
        requestedAction: "RECORD_GAP_CLOSURE_STAGE";
        movesMoney: false;
        genesisActivation: false;
    };
    correlationId: string;
    execute: boolean;
    stage: "S01" | "S02" | "S03" | "S04" | "S05" | "S06" | "S07" | "S08" | "S09" | "S10";
    evidenceSha256: string[];
    stageApprovalSha256: string;
    priorStageReceiptSha256: string[];
}, {
    executionIntentObject: {
        requestedAction: "RECORD_GAP_CLOSURE_STAGE";
        movesMoney: false;
        genesisActivation: false;
    };
    correlationId: string;
    stage: "S01" | "S02" | "S03" | "S04" | "S05" | "S06" | "S07" | "S08" | "S09" | "S10";
    evidenceSha256: string[];
    stageApprovalSha256: string;
    execute?: boolean | undefined;
    priorStageReceiptSha256?: string[] | undefined;
}>;
export type GapClosureParameters = z.infer<typeof parametersSchema>;
export declare function parseGapClosureParameters(correlationId: string, runbookId: string, parameters: Record<string, unknown>): GapClosureParameters;
export type GapClosurePorts = {
    evidence: (digest: string) => Buffer;
    emit: (document: unknown) => string;
    now: () => number;
};
export type GapClosureResult = {
    status: 'COMPLETED' | 'FAILED';
    exitCode: number;
    stdoutTail: string;
    stderrTail: string;
};
export declare function dispatchGenesisGapClosureRunbook(correlationId: string, runbookId: string, parameters: Record<string, unknown>, ports?: GapClosurePorts): Promise<GapClosureResult>;
export {};
//# sourceMappingURL=genesisGapClosureRunbook.d.ts.map