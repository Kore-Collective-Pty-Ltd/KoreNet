"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.AzureTableApprovalNonceStore = void 0;
exports.loadApprovalNonceStoreFromEnv = loadApprovalNonceStoreFromEnv;
const identity_1 = require("@azure/identity");
const data_tables_1 = require("@azure/data-tables");
const approvalProvenance_1 = require("./approvalProvenance");
const APPROVAL_NONCE_PARTITION = 'approval-envelope-v1';
const MAX_QUERY_SCAN = 1000;
class AzureTableApprovalNonceStore {
    tableClient;
    constructor(tableClient) {
        this.tableClient = tableClient;
    }
    async consume(claim) {
        const record = (0, approvalProvenance_1.sealApprovalProvenanceClaim)(claim);
        try {
            await this.tableClient.createEntity({
                partitionKey: APPROVAL_NONCE_PARTITION,
                rowKey: record.nonceSha256,
                ...record,
            });
            return true;
        }
        catch (error) {
            if (isConflict(error))
                return false;
            throw error;
        }
    }
    async query(query) {
        (0, approvalProvenance_1.validateApprovalProvenanceQuery)(query);
        const matches = [];
        let scanned = 0;
        let scanComplete = true;
        for await (const entity of this.tableClient.listEntities({
            queryOptions: { filter: `PartitionKey eq '${APPROVAL_NONCE_PARTITION}'` },
        })) {
            if (scanned >= MAX_QUERY_SCAN) {
                scanComplete = false;
                break;
            }
            scanned++;
            const record = mapApprovalProvenanceRecord(entity);
            if (!(0, approvalProvenance_1.matchesApprovalProvenanceQuery)(record, query))
                continue;
            matches.push({ ...record, integrityValid: (0, approvalProvenance_1.verifyApprovalProvenanceRecord)(record) });
        }
        matches.sort((left, right) => right.recordedAt.localeCompare(left.recordedAt));
        return { records: matches.slice(0, query.limit), scanned, scanComplete };
    }
    async assertReady() {
        const iterator = this.tableClient.listEntities({
            queryOptions: { filter: `PartitionKey eq '${APPROVAL_NONCE_PARTITION}'` },
        }).byPage({ maxPageSize: 1 });
        await iterator.next();
    }
}
exports.AzureTableApprovalNonceStore = AzureTableApprovalNonceStore;
function loadApprovalNonceStoreFromEnv(endpoint = process.env['KORENET_APPROVAL_NONCE_TABLE_ENDPOINT'], tableName = process.env['KORENET_APPROVAL_NONCE_TABLE_NAME']) {
    if (!endpoint || !tableName) {
        throw new Error('KORENET_APPROVAL_NONCE_TABLE_ENDPOINT and KORENET_APPROVAL_NONCE_TABLE_NAME are required');
    }
    if (!/^https:\/\/[a-z0-9-]+\.table\.core\.windows\.net$/i.test(endpoint)) {
        throw new Error('KORENET_APPROVAL_NONCE_TABLE_ENDPOINT must be an Azure Table HTTPS endpoint');
    }
    if (!/^[A-Za-z][A-Za-z0-9]{2,62}$/.test(tableName)) {
        throw new Error('KORENET_APPROVAL_NONCE_TABLE_NAME is invalid');
    }
    return new AzureTableApprovalNonceStore(new data_tables_1.TableClient(endpoint, tableName, new identity_1.DefaultAzureCredential()));
}
function isConflict(error) {
    if (typeof error !== 'object' || error === null)
        return false;
    const candidate = error;
    return candidate.statusCode === 409 || candidate.code === 'EntityAlreadyExists';
}
function mapApprovalProvenanceRecord(entity) {
    const stringField = (name) => {
        const value = entity[name];
        if (typeof value !== 'string' || value.length === 0) {
            throw new Error(`Approval provenance field ${name} is invalid`);
        }
        return value;
    };
    if (entity['schemaVersion'] !== 1 || entity['eventType'] !== 'RUNBOOK_APPROVAL_ACCEPTED') {
        throw new Error('Approval provenance schema is invalid');
    }
    const algorithm = stringField('algorithm');
    if (algorithm !== 'RS256')
        throw new Error('Approval provenance algorithm is invalid');
    return {
        schemaVersion: 1,
        eventType: 'RUNBOOK_APPROVAL_ACCEPTED',
        recordedAt: stringField('recordedAt'),
        nonceSha256: stringField('nonceSha256'),
        authorityId: stringField('authorityId'),
        authorityRole: stringField('authorityRole'),
        sourceChannel: stringField('sourceChannel'),
        runbookId: stringField('runbookId'),
        correlationId: stringField('correlationId'),
        parametersSha256: stringField('parametersSha256'),
        algorithm,
        issuedAt: stringField('issuedAt'),
        expiresAt: stringField('expiresAt'),
        envelopeSha256: stringField('envelopeSha256'),
        signature: stringField('signature'),
        acceptanceReceiptJson: stringField('acceptanceReceiptJson'),
        recordSha256: stringField('recordSha256'),
    };
}
//# sourceMappingURL=approvalNonceStore.js.map