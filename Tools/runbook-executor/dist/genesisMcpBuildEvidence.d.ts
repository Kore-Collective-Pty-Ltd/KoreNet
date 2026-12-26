import { z } from 'zod';
export type GenesisBuildEvidence = {
    image: string;
    sourceCommit: string;
    sourceTree: string;
    runtimeSha256: string;
    workflowRunId: string;
};
export type GenesisBuildReader = {
    github: (path: string) => Promise<unknown>;
    manifest: (digest: string) => Promise<Buffer>;
    blob: (digest: string) => Promise<Buffer>;
};
export declare const genesisImageSchema: z.ZodString;
export declare function parseGenesisImageReference(image: string): {
    repository: "mcp/genesis" | "genesis";
    digest: string;
};
export declare function runtimeHashInLayer(bytes: Buffer, mediaType: string): Promise<string | undefined>;
export declare function verifyGenesisBuildEvidence(build: GenesisBuildEvidence, supplied?: GenesisBuildReader): Promise<void>;
//# sourceMappingURL=genesisMcpBuildEvidence.d.ts.map