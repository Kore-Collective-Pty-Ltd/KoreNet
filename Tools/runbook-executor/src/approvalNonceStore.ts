import { DefaultAzureCredential } from '@azure/identity';
import { TableClient, odata } from '@azure/data-tables';
import type { ApprovalNonceStore } from './approvalEnvelope';
import {
  type ApprovalProvenanceClaim,
  type ApprovalProvenanceQuery,
  type ApprovalProvenanceQueryResult,
  type ApprovalProvenanceRecord,
  type VerifiedApprovalProvenanceRecord,
  matchesApprovalProvenanceQuery,
  sealApprovalProvenanceClaim,
  validateApprovalProvenanceQuery,
  verifyApprovalProvenanceRecord,
} from './approvalProvenance';

const APPROVAL_NONCE_PARTITION = 'approval-envelope-v1';
const MAX_QUERY_SCAN = 1000;

export class AzureTableApprovalNonceStore implements ApprovalNonceStore {
  constructor(private readonly tableClient: TableClient) {}

  async consume(claim: ApprovalProvenanceClaim): Promise<boolean> {
    const record = sealApprovalProvenanceClaim(claim);
    try {
      await this.tableClient.createEntity({
        partitionKey: APPROVAL_NONCE_PARTITION,
        rowKey: record.nonceSha256,
        ...record,
      });
      return true;
    } catch (error: unknown) {
      if (isConflict(error)) return false;
      throw error;
    }
  }

  async query(query: ApprovalProvenanceQuery): Promise<ApprovalProvenanceQueryResult> {
    validateApprovalProvenanceQuery(query);
    const matches: VerifiedApprovalProvenanceRecord[] = [];
    let scanned = 0;
    let scanComplete = true;
    const filters = [odata`PartitionKey eq ${APPROVAL_NONCE_PARTITION}`];
    if (query.correlationId) filters.push(odata`correlationId eq ${query.correlationId}`);
    if (query.runbookId) filters.push(odata`runbookId eq ${query.runbookId}`);
    if (query.authorityId) filters.push(odata`authorityId eq ${query.authorityId}`);
    for await (const entity of this.tableClient.listEntities({
      queryOptions: { filter: filters.join(' and ') },
    })) {
      if (scanned >= MAX_QUERY_SCAN) {
        scanComplete = false;
        break;
      }
      scanned++;
      const record = mapApprovalProvenanceRecord(entity as Record<string, unknown>);
      if (!matchesApprovalProvenanceQuery(record, query)) continue;
      matches.push({ ...record, integrityValid: verifyApprovalProvenanceRecord(record) });
    }
    matches.sort((left, right) => right.recordedAt.localeCompare(left.recordedAt));
    return { records: matches.slice(0, query.limit), scanned, scanComplete };
  }

  async assertReady(): Promise<void> {
    const iterator = this.tableClient.listEntities({
      queryOptions: { filter: `PartitionKey eq '${APPROVAL_NONCE_PARTITION}'` },
    }).byPage({ maxPageSize: 1 });
    await iterator.next();
  }
}

export function loadApprovalNonceStoreFromEnv(
  endpoint = process.env['KORENET_APPROVAL_NONCE_TABLE_ENDPOINT'],
  tableName = process.env['KORENET_APPROVAL_NONCE_TABLE_NAME'],
): ApprovalNonceStore {
  if (!endpoint || !tableName) {
    throw new Error('KORENET_APPROVAL_NONCE_TABLE_ENDPOINT and KORENET_APPROVAL_NONCE_TABLE_NAME are required');
  }
  if (!/^https:\/\/[a-z0-9-]+\.table\.core\.windows\.net$/i.test(endpoint)) {
    throw new Error('KORENET_APPROVAL_NONCE_TABLE_ENDPOINT must be an Azure Table HTTPS endpoint');
  }
  if (!/^[A-Za-z][A-Za-z0-9]{2,62}$/.test(tableName)) {
    throw new Error('KORENET_APPROVAL_NONCE_TABLE_NAME is invalid');
  }
  return new AzureTableApprovalNonceStore(
    new TableClient(endpoint, tableName, new DefaultAzureCredential()),
  );
}

function isConflict(error: unknown): boolean {
  if (typeof error !== 'object' || error === null) return false;
  const candidate = error as { statusCode?: unknown; code?: unknown };
  return candidate.statusCode === 409 || candidate.code === 'EntityAlreadyExists';
}

function mapApprovalProvenanceRecord(entity: Record<string, unknown>): ApprovalProvenanceRecord {
  const stringField = (name: string): string => {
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
  if (algorithm !== 'RS256') throw new Error('Approval provenance algorithm is invalid');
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