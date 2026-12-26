import { z } from 'zod';
export declare const KORECHAIN_MONETARY_REDEPLOY_RUNBOOK_ID = "RB-KORECHAIN-MONETARY-REDEPLOY-001";
declare const parametersSchema: z.ZodEffects<z.ZodObject<{
    mode: z.ZodEnum<["PREDEPLOYED", "DEPLOY_JOB"]>;
    m1Address: z.ZodString;
    expectedRuntimeCodeSha256: z.ZodString;
    expectedDecimals: z.ZodNumber;
    adminAddress: z.ZodString;
    supplyScheduleSha256: z.ZodString;
    estateContracts: z.ZodDefault<z.ZodArray<z.ZodObject<{
        name: z.ZodString;
        address: z.ZodString;
        expectedRuntimeCodeSha256: z.ZodString;
        expectedDecimals: z.ZodOptional<z.ZodNumber>;
        adminAddress: z.ZodOptional<z.ZodString>;
    }, "strict", z.ZodTypeAny, {
        name: string;
        address: string;
        expectedRuntimeCodeSha256: string;
        expectedDecimals?: number | undefined;
        adminAddress?: string | undefined;
    }, {
        name: string;
        address: string;
        expectedRuntimeCodeSha256: string;
        expectedDecimals?: number | undefined;
        adminAddress?: string | undefined;
    }>, "many">>;
    windowCritical: z.ZodDefault<z.ZodBoolean>;
    deployJobManifestSha256: z.ZodOptional<z.ZodString>;
    deployJobName: z.ZodOptional<z.ZodString>;
    evidenceConfigMapName: z.ZodOptional<z.ZodString>;
    context: z.ZodString;
    namespace: z.ZodString;
    correlationId: z.ZodString;
    execute: z.ZodDefault<z.ZodBoolean>;
    executionIntentObject: z.ZodObject<{
        requestedAction: z.ZodLiteral<"REDEPLOY_KORECHAIN_MONETARY">;
        movesMoney: z.ZodLiteral<true>;
    }, "strict", z.ZodTypeAny, {
        requestedAction: "REDEPLOY_KORECHAIN_MONETARY";
        movesMoney: true;
    }, {
        requestedAction: "REDEPLOY_KORECHAIN_MONETARY";
        movesMoney: true;
    }>;
}, "strict", z.ZodTypeAny, {
    executionIntentObject: {
        requestedAction: "REDEPLOY_KORECHAIN_MONETARY";
        movesMoney: true;
    };
    correlationId: string;
    execute: boolean;
    namespace: string;
    mode: "PREDEPLOYED" | "DEPLOY_JOB";
    context: string;
    expectedRuntimeCodeSha256: string;
    expectedDecimals: number;
    adminAddress: string;
    m1Address: string;
    supplyScheduleSha256: string;
    estateContracts: {
        name: string;
        address: string;
        expectedRuntimeCodeSha256: string;
        expectedDecimals?: number | undefined;
        adminAddress?: string | undefined;
    }[];
    windowCritical: boolean;
    evidenceConfigMapName?: string | undefined;
    deployJobManifestSha256?: string | undefined;
    deployJobName?: string | undefined;
}, {
    executionIntentObject: {
        requestedAction: "REDEPLOY_KORECHAIN_MONETARY";
        movesMoney: true;
    };
    correlationId: string;
    namespace: string;
    mode: "PREDEPLOYED" | "DEPLOY_JOB";
    context: string;
    expectedRuntimeCodeSha256: string;
    expectedDecimals: number;
    adminAddress: string;
    m1Address: string;
    supplyScheduleSha256: string;
    execute?: boolean | undefined;
    evidenceConfigMapName?: string | undefined;
    estateContracts?: {
        name: string;
        address: string;
        expectedRuntimeCodeSha256: string;
        expectedDecimals?: number | undefined;
        adminAddress?: string | undefined;
    }[] | undefined;
    windowCritical?: boolean | undefined;
    deployJobManifestSha256?: string | undefined;
    deployJobName?: string | undefined;
}>, {
    executionIntentObject: {
        requestedAction: "REDEPLOY_KORECHAIN_MONETARY";
        movesMoney: true;
    };
    correlationId: string;
    execute: boolean;
    namespace: string;
    mode: "PREDEPLOYED" | "DEPLOY_JOB";
    context: string;
    expectedRuntimeCodeSha256: string;
    expectedDecimals: number;
    adminAddress: string;
    m1Address: string;
    supplyScheduleSha256: string;
    estateContracts: {
        name: string;
        address: string;
        expectedRuntimeCodeSha256: string;
        expectedDecimals?: number | undefined;
        adminAddress?: string | undefined;
    }[];
    windowCritical: boolean;
    evidenceConfigMapName?: string | undefined;
    deployJobManifestSha256?: string | undefined;
    deployJobName?: string | undefined;
}, {
    executionIntentObject: {
        requestedAction: "REDEPLOY_KORECHAIN_MONETARY";
        movesMoney: true;
    };
    correlationId: string;
    namespace: string;
    mode: "PREDEPLOYED" | "DEPLOY_JOB";
    context: string;
    expectedRuntimeCodeSha256: string;
    expectedDecimals: number;
    adminAddress: string;
    m1Address: string;
    supplyScheduleSha256: string;
    execute?: boolean | undefined;
    evidenceConfigMapName?: string | undefined;
    estateContracts?: {
        name: string;
        address: string;
        expectedRuntimeCodeSha256: string;
        expectedDecimals?: number | undefined;
        adminAddress?: string | undefined;
    }[] | undefined;
    windowCritical?: boolean | undefined;
    deployJobManifestSha256?: string | undefined;
    deployJobName?: string | undefined;
}>;
export type MonetaryRedeployParameters = z.infer<typeof parametersSchema>;
export declare function parseMonetaryRedeployParameters(correlationId: string, runbookId: string, parameters: Record<string, unknown>): MonetaryRedeployParameters;
export type JsonRpc = (method: string, params: unknown[]) => Promise<unknown>;
export type MonetaryRedeployPorts = {
    command: (program: string, args: string[]) => string;
    rpc: JsonRpc;
    evidence: (digest: string) => Buffer;
    evidencePath: (digest: string) => string;
    now: () => number;
};
export type MonetaryRedeployResult = {
    status: 'COMPLETED' | 'FAILED';
    exitCode: number;
    stdoutTail: string;
    stderrTail: string;
};
export declare function dispatchKorechainMonetaryRedeployRunbook(correlationId: string, runbookId: string, parameters: Record<string, unknown>, ports?: MonetaryRedeployPorts): Promise<MonetaryRedeployResult>;
export {};
//# sourceMappingURL=korechainMonetaryRedeployRunbook.d.ts.map