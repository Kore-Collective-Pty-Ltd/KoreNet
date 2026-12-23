import { z } from 'zod';
export declare const APPROVAL_GRAPH_FEDERATION_RUNBOOK_ID = "RB-APPROVAL-GRAPH-FEDERATION-REPAIR-001";
export declare const approvalGraphFederationTarget: {
    readonly applicationClientId: "806affba-91cf-427b-b5bd-2442e24b4961";
    readonly name: "approval-restore-korenet-deploy";
    readonly issuer: "https://eastus.oic.prod-aks.azure.com/c44685be-fd01-4433-a3b6-c46d3e11b82c/8bed9bfc-568e-4ab7-b0f1-566e87288a6d/";
    readonly subject: "system:serviceaccount:korenet:korenet-deploy";
    readonly audiences: readonly ["api://AzureADTokenExchange"];
};
declare const recordSchema: z.ZodObject<{
    id: z.ZodString;
    name: z.ZodString;
    issuer: z.ZodString;
    subject: z.ZodString;
    audiences: z.ZodArray<z.ZodString, "many">;
}, "strip", z.ZodTypeAny, {
    name: string;
    id: string;
    issuer: string;
    subject: string;
    audiences: string[];
}, {
    name: string;
    id: string;
    issuer: string;
    subject: string;
    audiences: string[];
}>;
export type FederationRecord = z.infer<typeof recordSchema>;
export declare const approvalGraphFederationParametersSchema: z.ZodEffects<z.ZodObject<{
    execute: z.ZodDefault<z.ZodBoolean>;
    observedFederationSha256: z.ZodOptional<z.ZodString>;
    executionIntentObject: z.ZodObject<{
        runbookId: z.ZodLiteral<"RB-APPROVAL-GRAPH-FEDERATION-REPAIR-001">;
        requestedAction: z.ZodLiteral<"REPAIR_APPROVAL_GRAPH_FEDERATION">;
        sharedServiceAccountReviewed: z.ZodLiteral<true>;
        reviewReference: z.ZodString;
        movesMoney: z.ZodLiteral<false>;
        deploymentPerformed: z.ZodLiteral<false>;
        roleGrantsChanged: z.ZodLiteral<false>;
    }, "strict", z.ZodTypeAny, {
        runbookId: "RB-APPROVAL-GRAPH-FEDERATION-REPAIR-001";
        requestedAction: "REPAIR_APPROVAL_GRAPH_FEDERATION";
        movesMoney: false;
        sharedServiceAccountReviewed: true;
        reviewReference: string;
        deploymentPerformed: false;
        roleGrantsChanged: false;
    }, {
        runbookId: "RB-APPROVAL-GRAPH-FEDERATION-REPAIR-001";
        requestedAction: "REPAIR_APPROVAL_GRAPH_FEDERATION";
        movesMoney: false;
        sharedServiceAccountReviewed: true;
        reviewReference: string;
        deploymentPerformed: false;
        roleGrantsChanged: false;
    }>;
}, "strict", z.ZodTypeAny, {
    executionIntentObject: {
        runbookId: "RB-APPROVAL-GRAPH-FEDERATION-REPAIR-001";
        requestedAction: "REPAIR_APPROVAL_GRAPH_FEDERATION";
        movesMoney: false;
        sharedServiceAccountReviewed: true;
        reviewReference: string;
        deploymentPerformed: false;
        roleGrantsChanged: false;
    };
    execute: boolean;
    observedFederationSha256?: string | undefined;
}, {
    executionIntentObject: {
        runbookId: "RB-APPROVAL-GRAPH-FEDERATION-REPAIR-001";
        requestedAction: "REPAIR_APPROVAL_GRAPH_FEDERATION";
        movesMoney: false;
        sharedServiceAccountReviewed: true;
        reviewReference: string;
        deploymentPerformed: false;
        roleGrantsChanged: false;
    };
    execute?: boolean | undefined;
    observedFederationSha256?: string | undefined;
}>, {
    executionIntentObject: {
        runbookId: "RB-APPROVAL-GRAPH-FEDERATION-REPAIR-001";
        requestedAction: "REPAIR_APPROVAL_GRAPH_FEDERATION";
        movesMoney: false;
        sharedServiceAccountReviewed: true;
        reviewReference: string;
        deploymentPerformed: false;
        roleGrantsChanged: false;
    };
    execute: boolean;
    observedFederationSha256?: string | undefined;
}, {
    executionIntentObject: {
        runbookId: "RB-APPROVAL-GRAPH-FEDERATION-REPAIR-001";
        requestedAction: "REPAIR_APPROVAL_GRAPH_FEDERATION";
        movesMoney: false;
        sharedServiceAccountReviewed: true;
        reviewReference: string;
        deploymentPerformed: false;
        roleGrantsChanged: false;
    };
    execute?: boolean | undefined;
    observedFederationSha256?: string | undefined;
}>;
export interface ApprovalFederationPort {
    list(): Promise<unknown>;
    create(): Promise<unknown>;
}
export declare function federationSnapshotHash(records: FederationRecord[]): string;
export declare function createApprovalFederationPort(correlationId: string): ApprovalFederationPort;
export declare function dispatchApprovalGraphFederationRunbook(correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>, port?: ApprovalFederationPort): Promise<{
    status: string;
    exitCode: number;
    stdoutTail: string;
    stderrTail: string;
}>;
export {};
//# sourceMappingURL=approvalGraphFederationRunbook.d.ts.map