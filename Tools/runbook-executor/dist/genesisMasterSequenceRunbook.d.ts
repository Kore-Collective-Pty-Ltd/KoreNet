import { z } from 'zod';
export declare const GENESIS_MASTER_SEQUENCE_RUNBOOK_ID = "RB-GENESIS-MASTER-SEQUENCE-001";
declare const parametersSchema: z.ZodObject<{
    mode: z.ZodEnum<["EVALUATE", "EXECUTE"]>;
    correlationId: z.ZodString;
    context: z.ZodString;
    namespace: z.ZodString;
    evidenceConfigMapName: z.ZodDefault<z.ZodString>;
    roleMappingSha256: z.ZodString;
    monetaryDefinitionsSha256: z.ZodString;
    stageEvidence: z.ZodDefault<z.ZodRecord<z.ZodEnum<["1", "2", "3", "4", "6", "7", "8", "9", "11"]>, z.ZodString>>;
    execute: z.ZodDefault<z.ZodBoolean>;
    executionIntentObject: z.ZodObject<{
        requestedAction: z.ZodLiteral<"RUN_GENESIS_MASTER_SEQUENCE">;
        movesMoney: z.ZodLiteral<true>;
    }, "strict", z.ZodTypeAny, {
        requestedAction: "RUN_GENESIS_MASTER_SEQUENCE";
        movesMoney: true;
    }, {
        requestedAction: "RUN_GENESIS_MASTER_SEQUENCE";
        movesMoney: true;
    }>;
}, "strict", z.ZodTypeAny, {
    executionIntentObject: {
        requestedAction: "RUN_GENESIS_MASTER_SEQUENCE";
        movesMoney: true;
    };
    correlationId: string;
    execute: boolean;
    namespace: string;
    mode: "EXECUTE" | "EVALUATE";
    stageEvidence: Partial<Record<"1" | "2" | "3" | "4" | "6" | "7" | "8" | "9" | "11", string>>;
    context: string;
    evidenceConfigMapName: string;
    roleMappingSha256: string;
    monetaryDefinitionsSha256: string;
}, {
    executionIntentObject: {
        requestedAction: "RUN_GENESIS_MASTER_SEQUENCE";
        movesMoney: true;
    };
    correlationId: string;
    namespace: string;
    mode: "EXECUTE" | "EVALUATE";
    context: string;
    roleMappingSha256: string;
    monetaryDefinitionsSha256: string;
    execute?: boolean | undefined;
    stageEvidence?: Partial<Record<"1" | "2" | "3" | "4" | "6" | "7" | "8" | "9" | "11", string>> | undefined;
    evidenceConfigMapName?: string | undefined;
}>;
export type GenesisMasterSequenceParameters = z.infer<typeof parametersSchema>;
export declare function parseGenesisMasterSequenceParameters(correlationId: string, runbookId: string, parameters: Record<string, unknown>): GenesisMasterSequenceParameters;
export type JsonRpc = (method: string, params: unknown[]) => Promise<unknown>;
export type GenesisMasterSequencePorts = {
    command: (program: string, args: string[]) => string;
    rpc: JsonRpc;
    evidence: (digest: string) => Buffer;
    evidencePath: (digest: string) => string;
    writeEvidence: (name: string, buffer: Buffer) => string;
    now: () => number;
};
export type GenesisStageState = {
    order: number;
    runbookId?: string;
    name: string;
    status: 'EVIDENCED' | 'VERIFIED_ON_CHAIN' | 'PENDING' | 'OWNER_GATED';
    detail: string;
    evidenceDigest?: string;
};
export type GenesisMasterSequenceResult = {
    status: 'COMPLETED' | 'FAILED';
    exitCode: number;
    stdoutTail: string;
    stderrTail: string;
};
export declare function dispatchGenesisMasterSequenceRunbook(correlationId: string, runbookId: string, parameters: Record<string, unknown>, ports?: GenesisMasterSequencePorts): Promise<GenesisMasterSequenceResult>;
export {};
//# sourceMappingURL=genesisMasterSequenceRunbook.d.ts.map