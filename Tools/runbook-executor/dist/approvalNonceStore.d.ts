import { TableClient } from '@azure/data-tables';
import type { ApprovalNonceStore } from './approvalEnvelope';
import { type ApprovalProvenanceClaim, type ApprovalProvenanceQuery, type ApprovalProvenanceQueryResult } from './approvalProvenance';
export declare class AzureTableApprovalNonceStore implements ApprovalNonceStore {
    private readonly tableClient;
    constructor(tableClient: TableClient);
    consume(claim: ApprovalProvenanceClaim): Promise<boolean>;
    query(query: ApprovalProvenanceQuery): Promise<ApprovalProvenanceQueryResult>;
    assertReady(): Promise<void>;
}
export declare function loadApprovalNonceStoreFromEnv(endpoint?: string | undefined, tableName?: string | undefined): ApprovalNonceStore;
//# sourceMappingURL=approvalNonceStore.d.ts.map