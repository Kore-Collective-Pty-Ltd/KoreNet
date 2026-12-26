import { z } from 'zod';
import type { NcdPortalCommandResult, NcdPortalRolloutResult } from './ncdPortalRolloutRunbook';
export declare const KOREOPS_READONLY_RUNBOOK_ID = "RB-KOREOPS-READONLY-ROLLOUT-001";
export declare const koreopsReadonlyParametersSchema: z.ZodEffects<z.ZodEffects<z.ZodObject<{
    phase: z.ZodEnum<["bindings", "backend", "mcp"]>;
    execute: z.ZodDefault<z.ZodBoolean>;
    mountCredentialBindings: z.ZodDefault<z.ZodBoolean>;
    bindingReferences: z.ZodOptional<z.ZodObject<{
        issuanceId: z.ZodString;
        jwtVersion: z.ZodString;
        aesVersion: z.ZodString;
        bearerId: z.ZodString;
        bearerVersion: z.ZodString;
    }, "strict", z.ZodTypeAny, {
        issuanceId: string;
        jwtVersion: string;
        aesVersion: string;
        bearerId: string;
        bearerVersion: string;
    }, {
        issuanceId: string;
        jwtVersion: string;
        aesVersion: string;
        bearerId: string;
        bearerVersion: string;
    }>>;
    sourceCommit: z.ZodString;
    expectedMcpImage: z.ZodOptional<z.ZodString>;
    backendImage: z.ZodOptional<z.ZodString>;
    mcpImage: z.ZodOptional<z.ZodString>;
    serviceAccountName: z.ZodLiteral<"mcp-readonly-sa">;
    credentials: z.ZodObject<{
        postgres: z.ZodObject<{
            name: z.ZodString;
            key: z.ZodString;
        }, "strict", z.ZodTypeAny, {
            name: string;
            key: string;
        }, {
            name: string;
            key: string;
        }>;
        jwt: z.ZodObject<{
            name: z.ZodString;
            key: z.ZodString;
        }, "strict", z.ZodTypeAny, {
            name: string;
            key: string;
        }, {
            name: string;
            key: string;
        }>;
        serviceBus: z.ZodObject<{
            name: z.ZodString;
            key: z.ZodString;
        }, "strict", z.ZodTypeAny, {
            name: string;
            key: string;
        }, {
            name: string;
            key: string;
        }>;
        encryption: z.ZodObject<{
            name: z.ZodString;
            key: z.ZodString;
        }, "strict", z.ZodTypeAny, {
            name: string;
            key: string;
        }, {
            name: string;
            key: string;
        }>;
        bearer: z.ZodObject<{
            name: z.ZodString;
            key: z.ZodString;
        }, "strict", z.ZodTypeAny, {
            name: string;
            key: string;
        }, {
            name: string;
            key: string;
        }>;
    }, "strict", z.ZodTypeAny, {
        jwt: {
            name: string;
            key: string;
        };
        postgres: {
            name: string;
            key: string;
        };
        serviceBus: {
            name: string;
            key: string;
        };
        encryption: {
            name: string;
            key: string;
        };
        bearer: {
            name: string;
            key: string;
        };
    }, {
        jwt: {
            name: string;
            key: string;
        };
        postgres: {
            name: string;
            key: string;
        };
        serviceBus: {
            name: string;
            key: string;
        };
        encryption: {
            name: string;
            key: string;
        };
        bearer: {
            name: string;
            key: string;
        };
    }>;
    executionIntentObject: z.ZodObject<{
        runbookId: z.ZodLiteral<"RB-KOREOPS-READONLY-ROLLOUT-001">;
        requestedAction: z.ZodLiteral<"DEPLOY_INTERNAL_KOREOPS">;
        movesMoney: z.ZodLiteral<false>;
    }, "strict", z.ZodTypeAny, {
        runbookId: "RB-KOREOPS-READONLY-ROLLOUT-001";
        requestedAction: "DEPLOY_INTERNAL_KOREOPS";
        movesMoney: false;
    }, {
        runbookId: "RB-KOREOPS-READONLY-ROLLOUT-001";
        requestedAction: "DEPLOY_INTERNAL_KOREOPS";
        movesMoney: false;
    }>;
}, "strict", z.ZodTypeAny, {
    executionIntentObject: {
        runbookId: "RB-KOREOPS-READONLY-ROLLOUT-001";
        requestedAction: "DEPLOY_INTERNAL_KOREOPS";
        movesMoney: false;
    };
    execute: boolean;
    phase: "backend" | "mcp" | "bindings";
    serviceAccountName: "mcp-readonly-sa";
    sourceCommit: string;
    mountCredentialBindings: boolean;
    credentials: {
        jwt: {
            name: string;
            key: string;
        };
        postgres: {
            name: string;
            key: string;
        };
        serviceBus: {
            name: string;
            key: string;
        };
        encryption: {
            name: string;
            key: string;
        };
        bearer: {
            name: string;
            key: string;
        };
    };
    bindingReferences?: {
        issuanceId: string;
        jwtVersion: string;
        aesVersion: string;
        bearerId: string;
        bearerVersion: string;
    } | undefined;
    expectedMcpImage?: string | undefined;
    backendImage?: string | undefined;
    mcpImage?: string | undefined;
}, {
    executionIntentObject: {
        runbookId: "RB-KOREOPS-READONLY-ROLLOUT-001";
        requestedAction: "DEPLOY_INTERNAL_KOREOPS";
        movesMoney: false;
    };
    phase: "backend" | "mcp" | "bindings";
    serviceAccountName: "mcp-readonly-sa";
    sourceCommit: string;
    credentials: {
        jwt: {
            name: string;
            key: string;
        };
        postgres: {
            name: string;
            key: string;
        };
        serviceBus: {
            name: string;
            key: string;
        };
        encryption: {
            name: string;
            key: string;
        };
        bearer: {
            name: string;
            key: string;
        };
    };
    execute?: boolean | undefined;
    bindingReferences?: {
        issuanceId: string;
        jwtVersion: string;
        aesVersion: string;
        bearerId: string;
        bearerVersion: string;
    } | undefined;
    mountCredentialBindings?: boolean | undefined;
    expectedMcpImage?: string | undefined;
    backendImage?: string | undefined;
    mcpImage?: string | undefined;
}>, {
    executionIntentObject: {
        runbookId: "RB-KOREOPS-READONLY-ROLLOUT-001";
        requestedAction: "DEPLOY_INTERNAL_KOREOPS";
        movesMoney: false;
    };
    execute: boolean;
    phase: "backend" | "mcp" | "bindings";
    serviceAccountName: "mcp-readonly-sa";
    sourceCommit: string;
    mountCredentialBindings: boolean;
    credentials: {
        jwt: {
            name: string;
            key: string;
        };
        postgres: {
            name: string;
            key: string;
        };
        serviceBus: {
            name: string;
            key: string;
        };
        encryption: {
            name: string;
            key: string;
        };
        bearer: {
            name: string;
            key: string;
        };
    };
    bindingReferences?: {
        issuanceId: string;
        jwtVersion: string;
        aesVersion: string;
        bearerId: string;
        bearerVersion: string;
    } | undefined;
    expectedMcpImage?: string | undefined;
    backendImage?: string | undefined;
    mcpImage?: string | undefined;
}, {
    executionIntentObject: {
        runbookId: "RB-KOREOPS-READONLY-ROLLOUT-001";
        requestedAction: "DEPLOY_INTERNAL_KOREOPS";
        movesMoney: false;
    };
    phase: "backend" | "mcp" | "bindings";
    serviceAccountName: "mcp-readonly-sa";
    sourceCommit: string;
    credentials: {
        jwt: {
            name: string;
            key: string;
        };
        postgres: {
            name: string;
            key: string;
        };
        serviceBus: {
            name: string;
            key: string;
        };
        encryption: {
            name: string;
            key: string;
        };
        bearer: {
            name: string;
            key: string;
        };
    };
    execute?: boolean | undefined;
    bindingReferences?: {
        issuanceId: string;
        jwtVersion: string;
        aesVersion: string;
        bearerId: string;
        bearerVersion: string;
    } | undefined;
    mountCredentialBindings?: boolean | undefined;
    expectedMcpImage?: string | undefined;
    backendImage?: string | undefined;
    mcpImage?: string | undefined;
}>, {
    executionIntentObject: {
        runbookId: "RB-KOREOPS-READONLY-ROLLOUT-001";
        requestedAction: "DEPLOY_INTERNAL_KOREOPS";
        movesMoney: false;
    };
    execute: boolean;
    phase: "backend" | "mcp" | "bindings";
    serviceAccountName: "mcp-readonly-sa";
    sourceCommit: string;
    mountCredentialBindings: boolean;
    credentials: {
        jwt: {
            name: string;
            key: string;
        };
        postgres: {
            name: string;
            key: string;
        };
        serviceBus: {
            name: string;
            key: string;
        };
        encryption: {
            name: string;
            key: string;
        };
        bearer: {
            name: string;
            key: string;
        };
    };
    bindingReferences?: {
        issuanceId: string;
        jwtVersion: string;
        aesVersion: string;
        bearerId: string;
        bearerVersion: string;
    } | undefined;
    expectedMcpImage?: string | undefined;
    backendImage?: string | undefined;
    mcpImage?: string | undefined;
}, {
    executionIntentObject: {
        runbookId: "RB-KOREOPS-READONLY-ROLLOUT-001";
        requestedAction: "DEPLOY_INTERNAL_KOREOPS";
        movesMoney: false;
    };
    phase: "backend" | "mcp" | "bindings";
    serviceAccountName: "mcp-readonly-sa";
    sourceCommit: string;
    credentials: {
        jwt: {
            name: string;
            key: string;
        };
        postgres: {
            name: string;
            key: string;
        };
        serviceBus: {
            name: string;
            key: string;
        };
        encryption: {
            name: string;
            key: string;
        };
        bearer: {
            name: string;
            key: string;
        };
    };
    execute?: boolean | undefined;
    bindingReferences?: {
        issuanceId: string;
        jwtVersion: string;
        aesVersion: string;
        bearerId: string;
        bearerVersion: string;
    } | undefined;
    mountCredentialBindings?: boolean | undefined;
    expectedMcpImage?: string | undefined;
    backendImage?: string | undefined;
    mcpImage?: string | undefined;
}>;
export type KoreopsReadonlyKubectlRunner = (args: string[], input?: string) => NcdPortalCommandResult;
export declare function koreopsConnectionArgs(environment?: NodeJS.ProcessEnv, readNamespace?: () => string): string[];
export declare function dispatchKoreopsReadonlyRunbook(correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>, runner?: KoreopsReadonlyKubectlRunner): NcdPortalRolloutResult;
//# sourceMappingURL=koreopsReadonlyRunbook.d.ts.map