export declare const BRYAN_APPROVAL_TABLE_READER_RUNBOOK_ID = "RB-BRYAN-APPROVAL-TABLE-READER-001";
export declare const bryanTableReaderTarget: {
    readonly tenantId: "c44685be-fd01-4433-a3b6-c46d3e11b82c";
    readonly principalId: "b4847d85-c1dd-47b0-8dd3-926d0b1b2038";
    readonly principalType: "User";
    readonly roleDefinitionId: "/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/providers/Microsoft.Authorization/roleDefinitions/76199698-9eea-4c19-bc75-cec21354c6b6";
    readonly scope: "/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/korenetprod/providers/Microsoft.Storage/storageAccounts/koreconfigsa/tableServices/default/tables/RunbookApprovalNonces";
};
export declare const bryanTableReaderAssignmentId: string;
export declare function bryanApprovalTableReaderRegistration(env?: NodeJS.ProcessEnv): {
    runbookId: string;
    title: string;
    registered: true;
    executable: boolean;
    executionPath: string;
    disabledForExecution: boolean;
    eligibleOnlyAfterArming: boolean;
    executionIntentRequired: true;
    requiredParams: string[];
    optionalParams: string[];
    movesMoney: boolean;
    setsCustomerVisible: boolean;
    risk: "HIGH";
    registrationStatus: "ACTIVE";
    implementationStatus: "READY";
    specPath: string;
    approvalEnvelopeRequired: boolean;
    durableNonceRequired: boolean;
    pnrPreflightRequired: boolean;
    confirmationPhrase: string;
    note: string;
};
export interface BryanTableReaderPort {
    verifyTarget(): Promise<void>;
    list(): Promise<unknown>;
    create(): Promise<unknown>;
}
export declare function bryanTableReaderSnapshot(raw: unknown): string;
export declare function createBryanTableReaderPort(correlationId: string): BryanTableReaderPort;
export declare function dispatchBryanApprovalTableReaderRunbook(correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>, port?: BryanTableReaderPort): Promise<{
    status: string;
    exitCode: number;
    stdoutTail: string;
    stderrTail: string;
}>;
//# sourceMappingURL=bryanApprovalTableReaderRunbook.d.ts.map