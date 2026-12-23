import { KeyClient, type KeyProperties } from '@azure/keyvault-keys';
import { TableClient } from '@azure/data-tables';
import { z } from 'zod';
export declare const LEDGER_FREEZE_ISSUER_KEY_ID = "RB-LEDGER-FREEZE-ISSUER-KEY-PROVISION-001";
export declare const ISSUER_KEY_NAME = "lf-evidence-sacbliquidityops";
export declare const ISSUER_KEY_RESERVATION_PARTITION = "ledger-freeze-issuer-key-v1";
export declare const ledgerFreezeIssuerKeySchema: z.ZodObject<{
    tenantId: z.ZodLiteral<"c44685be-fd01-4433-a3b6-c46d3e11b82c">;
    issuer: z.ZodLiteral<"sacbliquidityops@korenet.cloud">;
    provisioningId: z.ZodString;
    execute: z.ZodDefault<z.ZodBoolean>;
    executionIntentObject: z.ZodObject<{
        runbookId: z.ZodLiteral<"RB-LEDGER-FREEZE-ISSUER-KEY-PROVISION-001">;
        requestedAction: z.ZodLiteral<"PROVISION_DISABLED_EVIDENCE_KEY">;
        registryMutation: z.ZodLiteral<false>;
        roleGrants: z.ZodLiteral<false>;
    }, "strict", z.ZodTypeAny, {
        runbookId: "RB-LEDGER-FREEZE-ISSUER-KEY-PROVISION-001";
        requestedAction: "PROVISION_DISABLED_EVIDENCE_KEY";
        registryMutation: false;
        roleGrants: false;
    }, {
        runbookId: "RB-LEDGER-FREEZE-ISSUER-KEY-PROVISION-001";
        requestedAction: "PROVISION_DISABLED_EVIDENCE_KEY";
        registryMutation: false;
        roleGrants: false;
    }>;
}, "strict", z.ZodTypeAny, {
    executionIntentObject: {
        runbookId: "RB-LEDGER-FREEZE-ISSUER-KEY-PROVISION-001";
        requestedAction: "PROVISION_DISABLED_EVIDENCE_KEY";
        registryMutation: false;
        roleGrants: false;
    };
    tenantId: "c44685be-fd01-4433-a3b6-c46d3e11b82c";
    execute: boolean;
    issuer: "sacbliquidityops@korenet.cloud";
    provisioningId: string;
}, {
    executionIntentObject: {
        runbookId: "RB-LEDGER-FREEZE-ISSUER-KEY-PROVISION-001";
        requestedAction: "PROVISION_DISABLED_EVIDENCE_KEY";
        registryMutation: false;
        roleGrants: false;
    };
    tenantId: "c44685be-fd01-4433-a3b6-c46d3e11b82c";
    issuer: "sacbliquidityops@korenet.cloud";
    provisioningId: string;
    execute?: boolean | undefined;
}>;
type KeyService = Pick<KeyClient, 'getKey' | 'getDeletedKey' | 'createRsaKey'> & {
    listPropertiesOfKeyVersions(name: string): AsyncIterable<KeyProperties>;
};
type FailureEvent = {
    correlationId: string;
    causationId: string;
    tenantId: string;
    timestampUtc: string;
    source: string;
    severity: 'HIGH';
    eventType: string;
    outcome: string;
};
type Dependencies = {
    env: NodeJS.ProcessEnv;
    keys?: KeyService;
    reservations?: Pick<TableClient, 'createEntity'>;
    reportFailure(event: FailureEvent): Promise<void>;
};
export declare function dispatchLedgerFreezeIssuerKeyRunbook(input: unknown, correlationId: string, dependencies: Dependencies): Promise<{
    status: string;
    exitCode: number;
    stderrTail: string;
    stdoutTail: string;
}>;
export {};
//# sourceMappingURL=ledgerFreezeIssuerKeyRunbook.d.ts.map