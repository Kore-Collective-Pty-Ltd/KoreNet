import type { Pool } from './sqlFacade';
export declare function validateEvidenceExport(raw: Buffer, expectedSha256: string, expectedDeploymentUid: string): {
    bundle: {
        correlationId: string;
        timestampUtc: string;
        deployment: "mcp-runbook-executor";
        version: 1;
        namespace: "korenet-copilot";
        context: "akskoreneet";
        root: "/var/lib/runbook-executor/evidence";
        quiescenceAttested: true;
        inventory: {
            pods: {
                name: string;
                uid: string;
                node: string;
                imageID: string;
                restartCount: number;
            }[];
            deploymentUid: string;
            deploymentResourceVersion: string;
        };
        exports: {
            pod: {
                name: string;
                uid: string;
                node: string;
                imageID: string;
                restartCount: number;
            };
            files: {
                data: string;
                path: string;
                sha256: string;
                size: number;
            }[];
        }[];
    };
    files: {
        podUid: string;
        path: string;
        content: Buffer;
        sha256: string;
    }[];
    sha256: string;
};
export declare function importExecutorEvidence(options: {
    pool: Pool;
    database: string;
    tenantId: string;
    raw: Buffer;
    expectedSha256: string;
    expectedDeploymentUid: string;
}): Promise<{
    bundleSha256: string;
    fileCopies: number;
    verified: true;
}>;
//# sourceMappingURL=executorEvidenceImport.d.ts.map