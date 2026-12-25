import { createHash } from 'node:crypto';
import { CryptographyClient, KnownSignatureAlgorithms } from '@azure/keyvault-keys';
import { DefaultAzureCredential } from '@azure/identity';
import type { ApprovalReceiptSigner } from './approvalAcceptanceReceipt';

const VERSIONED_KEY_ID =
  /^https:\/\/[a-z0-9-]+\.vault\.azure\.net\/keys\/[A-Za-z0-9-]+\/[A-Za-z0-9]+$/i;

export type CascadeCompletionReceipt = {
  version: 1;
  eventType: 'RUNBOOK_COMPLETION_RECEIPT';
  algorithm: 'RS256';
  signerKeyId: string;
  runbookId: string;
  correlationId: string;
  status: 'COMPLETED';
  receiptSha256: string;
  completedAt: string;
  signature: string;
};

export interface CascadeReceiptVerifier {
  readonly keyId: string;
  verifyPayload(payload: Buffer, signature: Buffer): Promise<boolean>;
}

export class KeyVaultCascadeReceiptVerifier implements CascadeReceiptVerifier {
  private readonly client: CryptographyClient;

  constructor(readonly keyId: string) {
    if (!VERSIONED_KEY_ID.test(keyId)) {
      throw new Error('KORENET_APPROVAL_RECEIPT_KEY_ID must be a versioned Azure Key Vault key URL');
    }
    this.client = new CryptographyClient(keyId, new DefaultAzureCredential());
  }

  async verifyPayload(payload: Buffer, signature: Buffer): Promise<boolean> {
    const digest = createHash('sha256').update(payload).digest();
    const result = await this.client.verify(KnownSignatureAlgorithms.RS256, digest, signature);
    return result.result;
  }
}

function canonicalize(value: unknown): string {
  if (value === null || typeof value === 'string' || typeof value === 'boolean') {
    return JSON.stringify(value);
  }
  if (typeof value === 'number') {
    if (!Number.isFinite(value)) throw new Error('Non-finite numbers are not valid canonical JSON');
    return JSON.stringify(value);
  }
  if (Array.isArray(value)) return `[${value.map(canonicalize).join(',')}]`;
  if (typeof value === 'object') {
    const record = value as Record<string, unknown>;
    return `{${Object.keys(record)
      .sort()
      .filter((key) => record[key] !== undefined)
      .map((key) => `${JSON.stringify(key)}:${canonicalize(record[key])}`)
      .join(',')}}`;
  }
  throw new Error(`Unsupported canonical JSON value: ${typeof value}`);
}

export function hashRunbookExecutionResult(result: Record<string, unknown>): string {
  return createHash('sha256').update(canonicalize(result), 'utf8').digest('hex');
}

export function cascadeCompletionReceiptSigningPayload(
  receipt: Omit<CascadeCompletionReceipt, 'signature'>
): Buffer {
  return Buffer.from(canonicalize(receipt), 'utf8');
}

export async function createCascadeCompletionReceipt(
  input: Pick<
    CascadeCompletionReceipt,
    'runbookId' | 'correlationId' | 'receiptSha256' | 'completedAt'
  >,
  signer: ApprovalReceiptSigner
): Promise<CascadeCompletionReceipt> {
  if (!/^[a-f0-9]{64}$/.test(input.receiptSha256)) {
    throw new Error('Cascade completion receipt digest must be lowercase SHA-256');
  }
  const unsigned = {
    version: 1 as const,
    eventType: 'RUNBOOK_COMPLETION_RECEIPT' as const,
    algorithm: 'RS256' as const,
    signerKeyId: signer.keyId,
    runbookId: input.runbookId,
    correlationId: input.correlationId,
    status: 'COMPLETED' as const,
    receiptSha256: input.receiptSha256,
    completedAt: input.completedAt,
  };
  const signature = await signer.signPayload(cascadeCompletionReceiptSigningPayload(unsigned));
  return { ...unsigned, signature: signature.toString('base64') };
}

export function parseCascadeCompletionReceipt(value: unknown): CascadeCompletionReceipt {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) {
    throw new Error('Cascade completion receipt must be an object');
  }
  const receipt = value as Record<string, unknown>;
  const requiredStrings = [
    'signerKeyId',
    'runbookId',
    'correlationId',
    'receiptSha256',
    'completedAt',
    'signature',
  ];
  if (
    receipt['version'] !== 1 ||
    receipt['eventType'] !== 'RUNBOOK_COMPLETION_RECEIPT' ||
    receipt['algorithm'] !== 'RS256' ||
    receipt['status'] !== 'COMPLETED' ||
    requiredStrings.some(
      (field) => typeof receipt[field] !== 'string' || (receipt[field] as string).trim() === ''
    ) ||
    !VERSIONED_KEY_ID.test(String(receipt['signerKeyId'])) ||
    !/^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(
      String(receipt['correlationId'])
    ) ||
    !/^[a-f0-9]{64}$/.test(String(receipt['receiptSha256'])) ||
    Number.isNaN(Date.parse(String(receipt['completedAt'])))
  ) {
    throw new Error('Cascade completion receipt is invalid');
  }
  return value as CascadeCompletionReceipt;
}

export async function verifyCascadeCompletionReceipt(
  receipt: CascadeCompletionReceipt,
  verifier: CascadeReceiptVerifier
): Promise<boolean> {
  if (receipt.signerKeyId !== verifier.keyId) return false;
  const { signature, ...unsigned } = receipt;
  try {
    return await verifier.verifyPayload(
      cascadeCompletionReceiptSigningPayload(unsigned),
      Buffer.from(signature, 'base64')
    );
  } catch {
    return false;
  }
}

export function loadCascadeReceiptVerifierFromEnv(
  keyId = process.env['KORENET_APPROVAL_RECEIPT_KEY_ID']
): CascadeReceiptVerifier {
  if (!keyId) throw new Error('KORENET_APPROVAL_RECEIPT_KEY_ID is required');
  return new KeyVaultCascadeReceiptVerifier(keyId);
}
