import { z } from 'zod';
import { type GenesisPodEndpoint } from './genesisMcpRolloutProbe';
import { type GenesisBuildEvidence } from './genesisMcpBuildEvidence';
export declare const MCP_GENESIS_ROLLOUT_RUNBOOK_ID = "RB-MCP-GENESIS-ROLLOUT-001";
export declare const GENESIS_TARGET: Readonly<{
    context: "akskoreneet";
    namespace: "korenet-copilot";
    deployment: "mcp-genesis";
    container: "mcp-genesis";
    endpoint: "https://mcp-genesis.korenet.cloud";
}>;
declare const parametersSchema: z.ZodEffects<z.ZodObject<{
    image: z.ZodString;
    rollbackImage: z.ZodString;
    sourceCommit: z.ZodString;
    expectedSnapshotSha256: z.ZodString;
    buildEvidenceSha256: z.ZodString;
    rollbackEvidenceSha256: z.ZodString;
    correlationId: z.ZodString;
    rollbackOnFailure: z.ZodLiteral<true>;
    execute: z.ZodDefault<z.ZodBoolean>;
    executionIntentObject: z.ZodObject<{
        requestedAction: z.ZodLiteral<"ROLLOUT_MCP_GENESIS">;
        movesMoney: z.ZodLiteral<false>;
        genesisActivation: z.ZodLiteral<false>;
    }, "strict", z.ZodTypeAny, {
        requestedAction: "ROLLOUT_MCP_GENESIS";
        movesMoney: false;
        genesisActivation: false;
    }, {
        requestedAction: "ROLLOUT_MCP_GENESIS";
        movesMoney: false;
        genesisActivation: false;
    }>;
}, "strict", z.ZodTypeAny, {
    executionIntentObject: {
        requestedAction: "ROLLOUT_MCP_GENESIS";
        movesMoney: false;
        genesisActivation: false;
    };
    correlationId: string;
    image: string;
    rollbackImage: string;
    execute: boolean;
    expectedSnapshotSha256: string;
    sourceCommit: string;
    buildEvidenceSha256: string;
    rollbackEvidenceSha256: string;
    rollbackOnFailure: true;
}, {
    executionIntentObject: {
        requestedAction: "ROLLOUT_MCP_GENESIS";
        movesMoney: false;
        genesisActivation: false;
    };
    correlationId: string;
    image: string;
    rollbackImage: string;
    expectedSnapshotSha256: string;
    sourceCommit: string;
    buildEvidenceSha256: string;
    rollbackEvidenceSha256: string;
    rollbackOnFailure: true;
    execute?: boolean | undefined;
}>, {
    executionIntentObject: {
        requestedAction: "ROLLOUT_MCP_GENESIS";
        movesMoney: false;
        genesisActivation: false;
    };
    correlationId: string;
    image: string;
    rollbackImage: string;
    execute: boolean;
    expectedSnapshotSha256: string;
    sourceCommit: string;
    buildEvidenceSha256: string;
    rollbackEvidenceSha256: string;
    rollbackOnFailure: true;
}, {
    executionIntentObject: {
        requestedAction: "ROLLOUT_MCP_GENESIS";
        movesMoney: false;
        genesisActivation: false;
    };
    correlationId: string;
    image: string;
    rollbackImage: string;
    expectedSnapshotSha256: string;
    sourceCommit: string;
    buildEvidenceSha256: string;
    rollbackEvidenceSha256: string;
    rollbackOnFailure: true;
    execute?: boolean | undefined;
}>;
export type GenesisRolloutParameters = z.infer<typeof parametersSchema>;
export declare function parseGenesisRolloutParameters(correlationId: string, runbookId: string, parameters: Record<string, unknown>): GenesisRolloutParameters;
declare const deploymentSchema: z.ZodObject<{
    metadata: z.ZodObject<{
        name: z.ZodString;
        uid: z.ZodString;
        resourceVersion: z.ZodString;
        generation: z.ZodOptional<z.ZodNumber>;
        deletionTimestamp: z.ZodOptional<z.ZodString>;
        ownerReferences: z.ZodOptional<z.ZodArray<z.ZodObject<{
            uid: z.ZodString;
            kind: z.ZodString;
            controller: z.ZodOptional<z.ZodBoolean>;
        }, "strip", z.ZodTypeAny, {
            kind: string;
            uid: string;
            controller?: boolean | undefined;
        }, {
            kind: string;
            uid: string;
            controller?: boolean | undefined;
        }>, "many">>;
    }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
        name: z.ZodString;
        uid: z.ZodString;
        resourceVersion: z.ZodString;
        generation: z.ZodOptional<z.ZodNumber>;
        deletionTimestamp: z.ZodOptional<z.ZodString>;
        ownerReferences: z.ZodOptional<z.ZodArray<z.ZodObject<{
            uid: z.ZodString;
            kind: z.ZodString;
            controller: z.ZodOptional<z.ZodBoolean>;
        }, "strip", z.ZodTypeAny, {
            kind: string;
            uid: string;
            controller?: boolean | undefined;
        }, {
            kind: string;
            uid: string;
            controller?: boolean | undefined;
        }>, "many">>;
    }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
        name: z.ZodString;
        uid: z.ZodString;
        resourceVersion: z.ZodString;
        generation: z.ZodOptional<z.ZodNumber>;
        deletionTimestamp: z.ZodOptional<z.ZodString>;
        ownerReferences: z.ZodOptional<z.ZodArray<z.ZodObject<{
            uid: z.ZodString;
            kind: z.ZodString;
            controller: z.ZodOptional<z.ZodBoolean>;
        }, "strip", z.ZodTypeAny, {
            kind: string;
            uid: string;
            controller?: boolean | undefined;
        }, {
            kind: string;
            uid: string;
            controller?: boolean | undefined;
        }>, "many">>;
    }, z.ZodTypeAny, "passthrough">>;
    spec: z.ZodObject<{
        replicas: z.ZodNumber;
        template: z.ZodObject<{
            spec: z.ZodObject<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">>;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            spec: z.ZodObject<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">>;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            spec: z.ZodObject<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">>;
        }, z.ZodTypeAny, "passthrough">>;
    }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
        replicas: z.ZodNumber;
        template: z.ZodObject<{
            spec: z.ZodObject<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">>;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            spec: z.ZodObject<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">>;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            spec: z.ZodObject<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">>;
        }, z.ZodTypeAny, "passthrough">>;
    }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
        replicas: z.ZodNumber;
        template: z.ZodObject<{
            spec: z.ZodObject<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">>;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            spec: z.ZodObject<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">>;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            spec: z.ZodObject<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">>;
        }, z.ZodTypeAny, "passthrough">>;
    }, z.ZodTypeAny, "passthrough">>;
    status: z.ZodOptional<z.ZodObject<{
        observedGeneration: z.ZodNumber;
        updatedReplicas: z.ZodNumber;
        readyReplicas: z.ZodNumber;
        availableReplicas: z.ZodNumber;
        replicas: z.ZodNumber;
    }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
        observedGeneration: z.ZodNumber;
        updatedReplicas: z.ZodNumber;
        readyReplicas: z.ZodNumber;
        availableReplicas: z.ZodNumber;
        replicas: z.ZodNumber;
    }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
        observedGeneration: z.ZodNumber;
        updatedReplicas: z.ZodNumber;
        readyReplicas: z.ZodNumber;
        availableReplicas: z.ZodNumber;
        replicas: z.ZodNumber;
    }, z.ZodTypeAny, "passthrough">>>;
}, "passthrough", z.ZodTypeAny, z.objectOutputType<{
    metadata: z.ZodObject<{
        name: z.ZodString;
        uid: z.ZodString;
        resourceVersion: z.ZodString;
        generation: z.ZodOptional<z.ZodNumber>;
        deletionTimestamp: z.ZodOptional<z.ZodString>;
        ownerReferences: z.ZodOptional<z.ZodArray<z.ZodObject<{
            uid: z.ZodString;
            kind: z.ZodString;
            controller: z.ZodOptional<z.ZodBoolean>;
        }, "strip", z.ZodTypeAny, {
            kind: string;
            uid: string;
            controller?: boolean | undefined;
        }, {
            kind: string;
            uid: string;
            controller?: boolean | undefined;
        }>, "many">>;
    }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
        name: z.ZodString;
        uid: z.ZodString;
        resourceVersion: z.ZodString;
        generation: z.ZodOptional<z.ZodNumber>;
        deletionTimestamp: z.ZodOptional<z.ZodString>;
        ownerReferences: z.ZodOptional<z.ZodArray<z.ZodObject<{
            uid: z.ZodString;
            kind: z.ZodString;
            controller: z.ZodOptional<z.ZodBoolean>;
        }, "strip", z.ZodTypeAny, {
            kind: string;
            uid: string;
            controller?: boolean | undefined;
        }, {
            kind: string;
            uid: string;
            controller?: boolean | undefined;
        }>, "many">>;
    }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
        name: z.ZodString;
        uid: z.ZodString;
        resourceVersion: z.ZodString;
        generation: z.ZodOptional<z.ZodNumber>;
        deletionTimestamp: z.ZodOptional<z.ZodString>;
        ownerReferences: z.ZodOptional<z.ZodArray<z.ZodObject<{
            uid: z.ZodString;
            kind: z.ZodString;
            controller: z.ZodOptional<z.ZodBoolean>;
        }, "strip", z.ZodTypeAny, {
            kind: string;
            uid: string;
            controller?: boolean | undefined;
        }, {
            kind: string;
            uid: string;
            controller?: boolean | undefined;
        }>, "many">>;
    }, z.ZodTypeAny, "passthrough">>;
    spec: z.ZodObject<{
        replicas: z.ZodNumber;
        template: z.ZodObject<{
            spec: z.ZodObject<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">>;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            spec: z.ZodObject<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">>;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            spec: z.ZodObject<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">>;
        }, z.ZodTypeAny, "passthrough">>;
    }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
        replicas: z.ZodNumber;
        template: z.ZodObject<{
            spec: z.ZodObject<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">>;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            spec: z.ZodObject<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">>;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            spec: z.ZodObject<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">>;
        }, z.ZodTypeAny, "passthrough">>;
    }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
        replicas: z.ZodNumber;
        template: z.ZodObject<{
            spec: z.ZodObject<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">>;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            spec: z.ZodObject<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">>;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            spec: z.ZodObject<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">>;
        }, z.ZodTypeAny, "passthrough">>;
    }, z.ZodTypeAny, "passthrough">>;
    status: z.ZodOptional<z.ZodObject<{
        observedGeneration: z.ZodNumber;
        updatedReplicas: z.ZodNumber;
        readyReplicas: z.ZodNumber;
        availableReplicas: z.ZodNumber;
        replicas: z.ZodNumber;
    }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
        observedGeneration: z.ZodNumber;
        updatedReplicas: z.ZodNumber;
        readyReplicas: z.ZodNumber;
        availableReplicas: z.ZodNumber;
        replicas: z.ZodNumber;
    }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
        observedGeneration: z.ZodNumber;
        updatedReplicas: z.ZodNumber;
        readyReplicas: z.ZodNumber;
        availableReplicas: z.ZodNumber;
        replicas: z.ZodNumber;
    }, z.ZodTypeAny, "passthrough">>>;
}, z.ZodTypeAny, "passthrough">, z.objectInputType<{
    metadata: z.ZodObject<{
        name: z.ZodString;
        uid: z.ZodString;
        resourceVersion: z.ZodString;
        generation: z.ZodOptional<z.ZodNumber>;
        deletionTimestamp: z.ZodOptional<z.ZodString>;
        ownerReferences: z.ZodOptional<z.ZodArray<z.ZodObject<{
            uid: z.ZodString;
            kind: z.ZodString;
            controller: z.ZodOptional<z.ZodBoolean>;
        }, "strip", z.ZodTypeAny, {
            kind: string;
            uid: string;
            controller?: boolean | undefined;
        }, {
            kind: string;
            uid: string;
            controller?: boolean | undefined;
        }>, "many">>;
    }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
        name: z.ZodString;
        uid: z.ZodString;
        resourceVersion: z.ZodString;
        generation: z.ZodOptional<z.ZodNumber>;
        deletionTimestamp: z.ZodOptional<z.ZodString>;
        ownerReferences: z.ZodOptional<z.ZodArray<z.ZodObject<{
            uid: z.ZodString;
            kind: z.ZodString;
            controller: z.ZodOptional<z.ZodBoolean>;
        }, "strip", z.ZodTypeAny, {
            kind: string;
            uid: string;
            controller?: boolean | undefined;
        }, {
            kind: string;
            uid: string;
            controller?: boolean | undefined;
        }>, "many">>;
    }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
        name: z.ZodString;
        uid: z.ZodString;
        resourceVersion: z.ZodString;
        generation: z.ZodOptional<z.ZodNumber>;
        deletionTimestamp: z.ZodOptional<z.ZodString>;
        ownerReferences: z.ZodOptional<z.ZodArray<z.ZodObject<{
            uid: z.ZodString;
            kind: z.ZodString;
            controller: z.ZodOptional<z.ZodBoolean>;
        }, "strip", z.ZodTypeAny, {
            kind: string;
            uid: string;
            controller?: boolean | undefined;
        }, {
            kind: string;
            uid: string;
            controller?: boolean | undefined;
        }>, "many">>;
    }, z.ZodTypeAny, "passthrough">>;
    spec: z.ZodObject<{
        replicas: z.ZodNumber;
        template: z.ZodObject<{
            spec: z.ZodObject<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">>;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            spec: z.ZodObject<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">>;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            spec: z.ZodObject<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">>;
        }, z.ZodTypeAny, "passthrough">>;
    }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
        replicas: z.ZodNumber;
        template: z.ZodObject<{
            spec: z.ZodObject<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">>;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            spec: z.ZodObject<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">>;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            spec: z.ZodObject<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">>;
        }, z.ZodTypeAny, "passthrough">>;
    }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
        replicas: z.ZodNumber;
        template: z.ZodObject<{
            spec: z.ZodObject<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">>;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            spec: z.ZodObject<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">>;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            spec: z.ZodObject<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                containers: z.ZodArray<z.ZodObject<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    name: z.ZodString;
                    image: z.ZodString;
                }, z.ZodTypeAny, "passthrough">>, "many">;
            }, z.ZodTypeAny, "passthrough">>;
        }, z.ZodTypeAny, "passthrough">>;
    }, z.ZodTypeAny, "passthrough">>;
    status: z.ZodOptional<z.ZodObject<{
        observedGeneration: z.ZodNumber;
        updatedReplicas: z.ZodNumber;
        readyReplicas: z.ZodNumber;
        availableReplicas: z.ZodNumber;
        replicas: z.ZodNumber;
    }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
        observedGeneration: z.ZodNumber;
        updatedReplicas: z.ZodNumber;
        readyReplicas: z.ZodNumber;
        availableReplicas: z.ZodNumber;
        replicas: z.ZodNumber;
    }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
        observedGeneration: z.ZodNumber;
        updatedReplicas: z.ZodNumber;
        readyReplicas: z.ZodNumber;
        availableReplicas: z.ZodNumber;
        replicas: z.ZodNumber;
    }, z.ZodTypeAny, "passthrough">>>;
}, z.ZodTypeAny, "passthrough">>;
declare const podSchema: z.ZodObject<{
    metadata: z.ZodObject<{
        name: z.ZodString;
        uid: z.ZodString;
        resourceVersion: z.ZodString;
        generation: z.ZodOptional<z.ZodNumber>;
        deletionTimestamp: z.ZodOptional<z.ZodString>;
        ownerReferences: z.ZodOptional<z.ZodArray<z.ZodObject<{
            uid: z.ZodString;
            kind: z.ZodString;
            controller: z.ZodOptional<z.ZodBoolean>;
        }, "strip", z.ZodTypeAny, {
            kind: string;
            uid: string;
            controller?: boolean | undefined;
        }, {
            kind: string;
            uid: string;
            controller?: boolean | undefined;
        }>, "many">>;
    }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
        name: z.ZodString;
        uid: z.ZodString;
        resourceVersion: z.ZodString;
        generation: z.ZodOptional<z.ZodNumber>;
        deletionTimestamp: z.ZodOptional<z.ZodString>;
        ownerReferences: z.ZodOptional<z.ZodArray<z.ZodObject<{
            uid: z.ZodString;
            kind: z.ZodString;
            controller: z.ZodOptional<z.ZodBoolean>;
        }, "strip", z.ZodTypeAny, {
            kind: string;
            uid: string;
            controller?: boolean | undefined;
        }, {
            kind: string;
            uid: string;
            controller?: boolean | undefined;
        }>, "many">>;
    }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
        name: z.ZodString;
        uid: z.ZodString;
        resourceVersion: z.ZodString;
        generation: z.ZodOptional<z.ZodNumber>;
        deletionTimestamp: z.ZodOptional<z.ZodString>;
        ownerReferences: z.ZodOptional<z.ZodArray<z.ZodObject<{
            uid: z.ZodString;
            kind: z.ZodString;
            controller: z.ZodOptional<z.ZodBoolean>;
        }, "strip", z.ZodTypeAny, {
            kind: string;
            uid: string;
            controller?: boolean | undefined;
        }, {
            kind: string;
            uid: string;
            controller?: boolean | undefined;
        }>, "many">>;
    }, z.ZodTypeAny, "passthrough">>;
    status: z.ZodObject<{
        phase: z.ZodOptional<z.ZodString>;
        podIP: z.ZodOptional<z.ZodString>;
        conditions: z.ZodOptional<z.ZodArray<z.ZodObject<{
            type: z.ZodString;
            status: z.ZodString;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            type: z.ZodString;
            status: z.ZodString;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            type: z.ZodString;
            status: z.ZodString;
        }, z.ZodTypeAny, "passthrough">>, "many">>;
        containerStatuses: z.ZodOptional<z.ZodArray<z.ZodObject<{
            name: z.ZodString;
            ready: z.ZodBoolean;
            imageID: z.ZodString;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            name: z.ZodString;
            ready: z.ZodBoolean;
            imageID: z.ZodString;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            name: z.ZodString;
            ready: z.ZodBoolean;
            imageID: z.ZodString;
        }, z.ZodTypeAny, "passthrough">>, "many">>;
    }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
        phase: z.ZodOptional<z.ZodString>;
        podIP: z.ZodOptional<z.ZodString>;
        conditions: z.ZodOptional<z.ZodArray<z.ZodObject<{
            type: z.ZodString;
            status: z.ZodString;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            type: z.ZodString;
            status: z.ZodString;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            type: z.ZodString;
            status: z.ZodString;
        }, z.ZodTypeAny, "passthrough">>, "many">>;
        containerStatuses: z.ZodOptional<z.ZodArray<z.ZodObject<{
            name: z.ZodString;
            ready: z.ZodBoolean;
            imageID: z.ZodString;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            name: z.ZodString;
            ready: z.ZodBoolean;
            imageID: z.ZodString;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            name: z.ZodString;
            ready: z.ZodBoolean;
            imageID: z.ZodString;
        }, z.ZodTypeAny, "passthrough">>, "many">>;
    }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
        phase: z.ZodOptional<z.ZodString>;
        podIP: z.ZodOptional<z.ZodString>;
        conditions: z.ZodOptional<z.ZodArray<z.ZodObject<{
            type: z.ZodString;
            status: z.ZodString;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            type: z.ZodString;
            status: z.ZodString;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            type: z.ZodString;
            status: z.ZodString;
        }, z.ZodTypeAny, "passthrough">>, "many">>;
        containerStatuses: z.ZodOptional<z.ZodArray<z.ZodObject<{
            name: z.ZodString;
            ready: z.ZodBoolean;
            imageID: z.ZodString;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            name: z.ZodString;
            ready: z.ZodBoolean;
            imageID: z.ZodString;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            name: z.ZodString;
            ready: z.ZodBoolean;
            imageID: z.ZodString;
        }, z.ZodTypeAny, "passthrough">>, "many">>;
    }, z.ZodTypeAny, "passthrough">>;
}, "passthrough", z.ZodTypeAny, z.objectOutputType<{
    metadata: z.ZodObject<{
        name: z.ZodString;
        uid: z.ZodString;
        resourceVersion: z.ZodString;
        generation: z.ZodOptional<z.ZodNumber>;
        deletionTimestamp: z.ZodOptional<z.ZodString>;
        ownerReferences: z.ZodOptional<z.ZodArray<z.ZodObject<{
            uid: z.ZodString;
            kind: z.ZodString;
            controller: z.ZodOptional<z.ZodBoolean>;
        }, "strip", z.ZodTypeAny, {
            kind: string;
            uid: string;
            controller?: boolean | undefined;
        }, {
            kind: string;
            uid: string;
            controller?: boolean | undefined;
        }>, "many">>;
    }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
        name: z.ZodString;
        uid: z.ZodString;
        resourceVersion: z.ZodString;
        generation: z.ZodOptional<z.ZodNumber>;
        deletionTimestamp: z.ZodOptional<z.ZodString>;
        ownerReferences: z.ZodOptional<z.ZodArray<z.ZodObject<{
            uid: z.ZodString;
            kind: z.ZodString;
            controller: z.ZodOptional<z.ZodBoolean>;
        }, "strip", z.ZodTypeAny, {
            kind: string;
            uid: string;
            controller?: boolean | undefined;
        }, {
            kind: string;
            uid: string;
            controller?: boolean | undefined;
        }>, "many">>;
    }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
        name: z.ZodString;
        uid: z.ZodString;
        resourceVersion: z.ZodString;
        generation: z.ZodOptional<z.ZodNumber>;
        deletionTimestamp: z.ZodOptional<z.ZodString>;
        ownerReferences: z.ZodOptional<z.ZodArray<z.ZodObject<{
            uid: z.ZodString;
            kind: z.ZodString;
            controller: z.ZodOptional<z.ZodBoolean>;
        }, "strip", z.ZodTypeAny, {
            kind: string;
            uid: string;
            controller?: boolean | undefined;
        }, {
            kind: string;
            uid: string;
            controller?: boolean | undefined;
        }>, "many">>;
    }, z.ZodTypeAny, "passthrough">>;
    status: z.ZodObject<{
        phase: z.ZodOptional<z.ZodString>;
        podIP: z.ZodOptional<z.ZodString>;
        conditions: z.ZodOptional<z.ZodArray<z.ZodObject<{
            type: z.ZodString;
            status: z.ZodString;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            type: z.ZodString;
            status: z.ZodString;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            type: z.ZodString;
            status: z.ZodString;
        }, z.ZodTypeAny, "passthrough">>, "many">>;
        containerStatuses: z.ZodOptional<z.ZodArray<z.ZodObject<{
            name: z.ZodString;
            ready: z.ZodBoolean;
            imageID: z.ZodString;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            name: z.ZodString;
            ready: z.ZodBoolean;
            imageID: z.ZodString;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            name: z.ZodString;
            ready: z.ZodBoolean;
            imageID: z.ZodString;
        }, z.ZodTypeAny, "passthrough">>, "many">>;
    }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
        phase: z.ZodOptional<z.ZodString>;
        podIP: z.ZodOptional<z.ZodString>;
        conditions: z.ZodOptional<z.ZodArray<z.ZodObject<{
            type: z.ZodString;
            status: z.ZodString;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            type: z.ZodString;
            status: z.ZodString;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            type: z.ZodString;
            status: z.ZodString;
        }, z.ZodTypeAny, "passthrough">>, "many">>;
        containerStatuses: z.ZodOptional<z.ZodArray<z.ZodObject<{
            name: z.ZodString;
            ready: z.ZodBoolean;
            imageID: z.ZodString;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            name: z.ZodString;
            ready: z.ZodBoolean;
            imageID: z.ZodString;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            name: z.ZodString;
            ready: z.ZodBoolean;
            imageID: z.ZodString;
        }, z.ZodTypeAny, "passthrough">>, "many">>;
    }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
        phase: z.ZodOptional<z.ZodString>;
        podIP: z.ZodOptional<z.ZodString>;
        conditions: z.ZodOptional<z.ZodArray<z.ZodObject<{
            type: z.ZodString;
            status: z.ZodString;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            type: z.ZodString;
            status: z.ZodString;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            type: z.ZodString;
            status: z.ZodString;
        }, z.ZodTypeAny, "passthrough">>, "many">>;
        containerStatuses: z.ZodOptional<z.ZodArray<z.ZodObject<{
            name: z.ZodString;
            ready: z.ZodBoolean;
            imageID: z.ZodString;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            name: z.ZodString;
            ready: z.ZodBoolean;
            imageID: z.ZodString;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            name: z.ZodString;
            ready: z.ZodBoolean;
            imageID: z.ZodString;
        }, z.ZodTypeAny, "passthrough">>, "many">>;
    }, z.ZodTypeAny, "passthrough">>;
}, z.ZodTypeAny, "passthrough">, z.objectInputType<{
    metadata: z.ZodObject<{
        name: z.ZodString;
        uid: z.ZodString;
        resourceVersion: z.ZodString;
        generation: z.ZodOptional<z.ZodNumber>;
        deletionTimestamp: z.ZodOptional<z.ZodString>;
        ownerReferences: z.ZodOptional<z.ZodArray<z.ZodObject<{
            uid: z.ZodString;
            kind: z.ZodString;
            controller: z.ZodOptional<z.ZodBoolean>;
        }, "strip", z.ZodTypeAny, {
            kind: string;
            uid: string;
            controller?: boolean | undefined;
        }, {
            kind: string;
            uid: string;
            controller?: boolean | undefined;
        }>, "many">>;
    }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
        name: z.ZodString;
        uid: z.ZodString;
        resourceVersion: z.ZodString;
        generation: z.ZodOptional<z.ZodNumber>;
        deletionTimestamp: z.ZodOptional<z.ZodString>;
        ownerReferences: z.ZodOptional<z.ZodArray<z.ZodObject<{
            uid: z.ZodString;
            kind: z.ZodString;
            controller: z.ZodOptional<z.ZodBoolean>;
        }, "strip", z.ZodTypeAny, {
            kind: string;
            uid: string;
            controller?: boolean | undefined;
        }, {
            kind: string;
            uid: string;
            controller?: boolean | undefined;
        }>, "many">>;
    }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
        name: z.ZodString;
        uid: z.ZodString;
        resourceVersion: z.ZodString;
        generation: z.ZodOptional<z.ZodNumber>;
        deletionTimestamp: z.ZodOptional<z.ZodString>;
        ownerReferences: z.ZodOptional<z.ZodArray<z.ZodObject<{
            uid: z.ZodString;
            kind: z.ZodString;
            controller: z.ZodOptional<z.ZodBoolean>;
        }, "strip", z.ZodTypeAny, {
            kind: string;
            uid: string;
            controller?: boolean | undefined;
        }, {
            kind: string;
            uid: string;
            controller?: boolean | undefined;
        }>, "many">>;
    }, z.ZodTypeAny, "passthrough">>;
    status: z.ZodObject<{
        phase: z.ZodOptional<z.ZodString>;
        podIP: z.ZodOptional<z.ZodString>;
        conditions: z.ZodOptional<z.ZodArray<z.ZodObject<{
            type: z.ZodString;
            status: z.ZodString;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            type: z.ZodString;
            status: z.ZodString;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            type: z.ZodString;
            status: z.ZodString;
        }, z.ZodTypeAny, "passthrough">>, "many">>;
        containerStatuses: z.ZodOptional<z.ZodArray<z.ZodObject<{
            name: z.ZodString;
            ready: z.ZodBoolean;
            imageID: z.ZodString;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            name: z.ZodString;
            ready: z.ZodBoolean;
            imageID: z.ZodString;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            name: z.ZodString;
            ready: z.ZodBoolean;
            imageID: z.ZodString;
        }, z.ZodTypeAny, "passthrough">>, "many">>;
    }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
        phase: z.ZodOptional<z.ZodString>;
        podIP: z.ZodOptional<z.ZodString>;
        conditions: z.ZodOptional<z.ZodArray<z.ZodObject<{
            type: z.ZodString;
            status: z.ZodString;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            type: z.ZodString;
            status: z.ZodString;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            type: z.ZodString;
            status: z.ZodString;
        }, z.ZodTypeAny, "passthrough">>, "many">>;
        containerStatuses: z.ZodOptional<z.ZodArray<z.ZodObject<{
            name: z.ZodString;
            ready: z.ZodBoolean;
            imageID: z.ZodString;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            name: z.ZodString;
            ready: z.ZodBoolean;
            imageID: z.ZodString;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            name: z.ZodString;
            ready: z.ZodBoolean;
            imageID: z.ZodString;
        }, z.ZodTypeAny, "passthrough">>, "many">>;
    }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
        phase: z.ZodOptional<z.ZodString>;
        podIP: z.ZodOptional<z.ZodString>;
        conditions: z.ZodOptional<z.ZodArray<z.ZodObject<{
            type: z.ZodString;
            status: z.ZodString;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            type: z.ZodString;
            status: z.ZodString;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            type: z.ZodString;
            status: z.ZodString;
        }, z.ZodTypeAny, "passthrough">>, "many">>;
        containerStatuses: z.ZodOptional<z.ZodArray<z.ZodObject<{
            name: z.ZodString;
            ready: z.ZodBoolean;
            imageID: z.ZodString;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            name: z.ZodString;
            ready: z.ZodBoolean;
            imageID: z.ZodString;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            name: z.ZodString;
            ready: z.ZodBoolean;
            imageID: z.ZodString;
        }, z.ZodTypeAny, "passthrough">>, "many">>;
    }, z.ZodTypeAny, "passthrough">>;
}, z.ZodTypeAny, "passthrough">>;
export type GenesisDeployment = z.infer<typeof deploymentSchema>;
type GenesisPod = z.infer<typeof podSchema>;
export type GenesisSnapshot = {
    observedAt: string;
    deployment: GenesisDeployment;
    pods: GenesisPod[];
};
export type GenesisCommand = (program: string, args: string[]) => string;
export type GenesisRolloutPorts = {
    command: GenesisCommand;
    verifyBuild: (build: GenesisBuildEvidence) => Promise<void>;
    evidence: (digest: string) => Buffer;
    readiness: () => Promise<void>;
    protocol: (correlationId: string, pods: GenesisPodEndpoint[]) => Promise<void>;
    now: () => number;
};
export type GenesisRolloutResult = {
    status: 'COMPLETED' | 'FAILED';
    exitCode: number;
    stdoutTail: string;
    stderrTail: string;
    rollback?: 'VERIFIED' | 'FAILED' | 'NOT_ATTEMPTED';
};
export declare function genesisEvidenceHash(value: unknown): string;
export declare function dispatchGenesisMcpRolloutRunbook(correlationId: string, runbookId: string, parameters: Record<string, unknown>, ports?: GenesisRolloutPorts): Promise<GenesisRolloutResult>;
export {};
//# sourceMappingURL=genesisMcpRolloutRunbook.d.ts.map