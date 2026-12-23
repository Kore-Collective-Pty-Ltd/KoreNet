import { z } from 'zod';
export declare const KORECHAIN_GENESIS_RESET_RUNBOOK_ID = "RB-KORECHAIN-GENESIS-RESET-001";
declare const parametersSchema: z.ZodEffects<z.ZodObject<{
    archiveEvidenceSha256: z.ZodString;
    dataPreserveEvidenceSha256: z.ZodString;
    newGenesisConfigMapSha256: z.ZodString;
    previousGenesisHash: z.ZodString;
    expectedNewGenesisHash: z.ZodString;
    newSignerAddress: z.ZodString;
    expectedChainId: z.ZodLiteral<7777>;
    workload: z.ZodObject<{
        kind: z.ZodEnum<["Deployment", "StatefulSet"]>;
        name: z.ZodString;
        namespace: z.ZodString;
        context: z.ZodString;
    }, "strict", z.ZodTypeAny, {
        name: string;
        kind: "Deployment" | "StatefulSet";
        namespace: string;
        context: string;
    }, {
        name: string;
        kind: "Deployment" | "StatefulSet";
        namespace: string;
        context: string;
    }>;
    pvcName: z.ZodString;
    pvcNames: z.ZodOptional<z.ZodArray<z.ZodString, "many">>;
    replicas: z.ZodDefault<z.ZodNumber>;
    newSignerAddresses: z.ZodOptional<z.ZodArray<z.ZodString, "many">>;
    correlationId: z.ZodString;
    execute: z.ZodDefault<z.ZodBoolean>;
    executionIntentObject: z.ZodObject<{
        requestedAction: z.ZodLiteral<"RESET_KORECHAIN_GENESIS">;
        movesMoney: z.ZodLiteral<false>;
    }, "strict", z.ZodTypeAny, {
        requestedAction: "RESET_KORECHAIN_GENESIS";
        movesMoney: false;
    }, {
        requestedAction: "RESET_KORECHAIN_GENESIS";
        movesMoney: false;
    }>;
}, "strict", z.ZodTypeAny, {
    executionIntentObject: {
        requestedAction: "RESET_KORECHAIN_GENESIS";
        movesMoney: false;
    };
    correlationId: string;
    execute: boolean;
    replicas: number;
    archiveEvidenceSha256: string;
    dataPreserveEvidenceSha256: string;
    newGenesisConfigMapSha256: string;
    previousGenesisHash: string;
    expectedNewGenesisHash: string;
    newSignerAddress: string;
    expectedChainId: 7777;
    workload: {
        name: string;
        kind: "Deployment" | "StatefulSet";
        namespace: string;
        context: string;
    };
    pvcName: string;
    pvcNames?: string[] | undefined;
    newSignerAddresses?: string[] | undefined;
}, {
    executionIntentObject: {
        requestedAction: "RESET_KORECHAIN_GENESIS";
        movesMoney: false;
    };
    correlationId: string;
    archiveEvidenceSha256: string;
    dataPreserveEvidenceSha256: string;
    newGenesisConfigMapSha256: string;
    previousGenesisHash: string;
    expectedNewGenesisHash: string;
    newSignerAddress: string;
    expectedChainId: 7777;
    workload: {
        name: string;
        kind: "Deployment" | "StatefulSet";
        namespace: string;
        context: string;
    };
    pvcName: string;
    execute?: boolean | undefined;
    replicas?: number | undefined;
    pvcNames?: string[] | undefined;
    newSignerAddresses?: string[] | undefined;
}>, {
    executionIntentObject: {
        requestedAction: "RESET_KORECHAIN_GENESIS";
        movesMoney: false;
    };
    correlationId: string;
    execute: boolean;
    replicas: number;
    archiveEvidenceSha256: string;
    dataPreserveEvidenceSha256: string;
    newGenesisConfigMapSha256: string;
    previousGenesisHash: string;
    expectedNewGenesisHash: string;
    newSignerAddress: string;
    expectedChainId: 7777;
    workload: {
        name: string;
        kind: "Deployment" | "StatefulSet";
        namespace: string;
        context: string;
    };
    pvcName: string;
    pvcNames?: string[] | undefined;
    newSignerAddresses?: string[] | undefined;
}, {
    executionIntentObject: {
        requestedAction: "RESET_KORECHAIN_GENESIS";
        movesMoney: false;
    };
    correlationId: string;
    archiveEvidenceSha256: string;
    dataPreserveEvidenceSha256: string;
    newGenesisConfigMapSha256: string;
    previousGenesisHash: string;
    expectedNewGenesisHash: string;
    newSignerAddress: string;
    expectedChainId: 7777;
    workload: {
        name: string;
        kind: "Deployment" | "StatefulSet";
        namespace: string;
        context: string;
    };
    pvcName: string;
    execute?: boolean | undefined;
    replicas?: number | undefined;
    pvcNames?: string[] | undefined;
    newSignerAddresses?: string[] | undefined;
}>;
export type GenesisResetParameters = z.infer<typeof parametersSchema>;
export declare function parseGenesisResetParameters(correlationId: string, runbookId: string, parameters: Record<string, unknown>): GenesisResetParameters;
export type JsonRpc = (method: string, params: unknown[]) => Promise<unknown>;
export type GenesisResetPorts = {
    command: (program: string, args: string[]) => string;
    rpc: JsonRpc;
    evidence: (digest: string) => Buffer;
    evidencePath: (digest: string) => string;
    now: () => number;
};
export type GenesisResetResult = {
    status: 'COMPLETED' | 'FAILED';
    exitCode: number;
    stdoutTail: string;
    stderrTail: string;
};
export declare function dispatchKorechainGenesisResetRunbook(correlationId: string, runbookId: string, parameters: Record<string, unknown>, ports?: GenesisResetPorts): Promise<GenesisResetResult>;
export {};
//# sourceMappingURL=korechainGenesisResetRunbook.d.ts.map