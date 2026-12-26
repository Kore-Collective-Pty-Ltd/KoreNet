import { z } from 'zod';
import { ApprovalNonceStore, TrustedAuthority } from './approvalEnvelope';
import { ApprovalReceiptSigner } from './approvalAcceptanceReceipt';
import { FX3_HOST, FX3_UNIT } from './fx3RunnerMaintenance';
declare const stateSchema: z.ZodObject<{
    hostResourceId: z.ZodLiteral<"/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/CorneVM_group/providers/Microsoft.Compute/virtualMachines/RunnersGithub">;
    unit: z.ZodLiteral<"actions.runner.Kore-Collective-Pty-Ltd.FX-3.service">;
    serviceUser: z.ZodEnum<["root", "korenet-ci-fx3"]>;
    serviceGroup: z.ZodString;
    active: z.ZodBoolean;
    effectiveUnitSha256: z.ZodString;
    accountSha256: z.ZodString;
    labelsSha256: z.ZodString;
    drained: z.ZodLiteral<true>;
    assignmentsPrevented: z.ZodLiteral<true>;
    busy: z.ZodLiteral<false>;
    directories: z.ZodArray<z.ZodObject<{
        path: z.ZodString;
        realPath: z.ZodString;
        uid: z.ZodNumber;
        gid: z.ZodNumber;
        mode: z.ZodNumber;
        aclSha256: z.ZodString;
        exclusiveToRunner: z.ZodLiteral<true>;
        symlink: z.ZodLiteral<false>;
    }, "strict", z.ZodTypeAny, {
        path: string;
        uid: number;
        mode: number;
        realPath: string;
        gid: number;
        aclSha256: string;
        exclusiveToRunner: true;
        symlink: false;
    }, {
        path: string;
        uid: number;
        mode: number;
        realPath: string;
        gid: number;
        aclSha256: string;
        exclusiveToRunner: true;
        symlink: false;
    }>, "many">;
}, "strict", z.ZodTypeAny, {
    hostResourceId: "/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/CorneVM_group/providers/Microsoft.Compute/virtualMachines/RunnersGithub";
    drained: true;
    busy: false;
    assignmentsPrevented: true;
    unit: "actions.runner.Kore-Collective-Pty-Ltd.FX-3.service";
    effectiveUnitSha256: string;
    active: boolean;
    directories: {
        path: string;
        uid: number;
        mode: number;
        realPath: string;
        gid: number;
        aclSha256: string;
        exclusiveToRunner: true;
        symlink: false;
    }[];
    serviceUser: "root" | "korenet-ci-fx3";
    serviceGroup: string;
    accountSha256: string;
    labelsSha256: string;
}, {
    hostResourceId: "/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/CorneVM_group/providers/Microsoft.Compute/virtualMachines/RunnersGithub";
    drained: true;
    busy: false;
    assignmentsPrevented: true;
    unit: "actions.runner.Kore-Collective-Pty-Ltd.FX-3.service";
    effectiveUnitSha256: string;
    active: boolean;
    directories: {
        path: string;
        uid: number;
        mode: number;
        realPath: string;
        gid: number;
        aclSha256: string;
        exclusiveToRunner: true;
        symlink: false;
    }[];
    serviceUser: "root" | "korenet-ci-fx3";
    serviceGroup: string;
    accountSha256: string;
    labelsSha256: string;
}>;
export type Fx3ExecutionState = z.infer<typeof stateSchema>;
export type Fx3HostAction = {
    kind: 'STOP_SERVICE';
} | {
    kind: 'SET_DIRECTORY_OWNER';
    path: string;
    uid: number;
    gid: number;
    recursive: false;
} | {
    kind: 'SET_SERVICE_IDENTITY';
    user: 'korenet-ci-fx3';
    group: string;
    candidateUnitSha256: string;
} | {
    kind: 'START_SERVICE';
};
export type Fx3ExecutionEvent = {
    correlationId: string;
    causationId: string;
    timestampUtc: string;
    source: 'fx3-runner-execution-adapter';
    topic: 'korenet-infrastructure-errors' | 'operations-events';
    severity: 'LOW' | 'HIGH';
    eventType: string;
    runbookId: string;
    stage: string;
    mutationAttempted: boolean;
    parametersSha256?: string;
    stateSha256?: string;
};
export type Fx3ExecutionPorts = {
    now: () => Date;
    authorities: readonly TrustedAuthority[];
    nonceStore: ApprovalNonceStore;
    receiptSigner: ApprovalReceiptSigner;
    readPnr: () => Promise<unknown>;
    readSnapshot: () => Promise<unknown>;
    readState: () => Promise<unknown>;
    acquireLease: (host: string, unit: string, correlationId: string) => Promise<string>;
    assertLease: (lease: string) => Promise<void>;
    releaseLease: (lease: string) => Promise<void>;
    audit: (event: Fx3ExecutionEvent) => Promise<void>;
    alert: (event: Fx3ExecutionEvent) => Promise<void>;
    protectRollback: (input: {
        lease: string;
        state: Fx3ExecutionState;
        parametersSha256: string;
    }) => Promise<{
        baselineStateSha256: string;
        durable: true;
    }>;
    compareAndApply: (input: {
        host: typeof FX3_HOST;
        unit: typeof FX3_UNIT;
        lease: string;
        expectedStateSha256: string;
        action: Fx3HostAction;
    }) => Promise<void>;
    verifyAcceptance: (state: Fx3ExecutionState) => Promise<unknown>;
};
export declare function executeFx3RunnerMaintenance(parameters: unknown, confirmationPhrase: string, approval: unknown, ports: Fx3ExecutionPorts): Promise<{
    status: "COMPLETED_DRAINED";
    correlationId: string;
    stateSha256: string;
    schedulingResumed: boolean;
    securityPass: boolean;
    stage?: undefined;
} | {
    status: "BLOCKED" | "RECONCILIATION_REQUIRED";
    correlationId: string;
    stage: string;
    schedulingResumed: boolean;
    securityPass: boolean;
    stateSha256?: undefined;
}>;
export {};
//# sourceMappingURL=fx3RunnerExecutionAdapter.d.ts.map