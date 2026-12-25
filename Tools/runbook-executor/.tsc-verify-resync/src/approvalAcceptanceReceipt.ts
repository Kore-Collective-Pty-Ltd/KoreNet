import {
  constants,
  createHash,
  createPublicKey,
  verify as verifySignature,
} from 'node:crypto';
import { CryptographyClient, KnownSignatureAlgorithms } from '@azure/keyvault-keys';
import { DefaultAzureCredential } from '@azure/identity';

export type ApprovalAcceptanceReceipt = {
  schemaVersion: 1;
  eventType: 'APPROVAL_ACCEPTANCE_RECEIPT';
  acceptedAt: string;
  correlationId: string;
  runbookId: string;
  authorityId: string;
  nonceSha256: string;
  envelopeSha256: string;
  signerKeyId: string;
  algorithm: 'RS256';
  signature: string;
};

export interface ApprovalReceiptSigner {
  readonly keyId: string;
  signPayload(payload: Buffer): Promise<Buffer>;
}

export class KeyVaultApprovalReceiptSigner implements ApprovalReceiptSigner {
  private readonly client: CryptographyClient;

  constructor(readonly keyId: string) {
    if (!/^https:\/\/[a-z0-9-]+\.vault\.azure\.net\/keys\/[A-Za-z0-9-]+\/[A-Za-z0-9]+$/i.test(keyId)) {
      throw new Error('KORENET_APPROVAL_RECEIPT_KEY_ID must be a versioned Azure Key Vault key URL');
    }
    this.client = new CryptographyClient(keyId, new DefaultAzureCredential());
  }

  async signPayload(payload: Buffer): Promise<Buffer> {
    const digest = createHash('sha256').update(payload).digest();
    const result = await this.client.sign(KnownSignatureAlgorithms.RS256, digest);
    return Buffer.from(result.result);
  }
}

function canonicalize(value: Record<string, unknown>): Buffer {
  const sorted = Object.fromEntries(Object.entries(value).sort(([left], [right]) => left.localeCompare(right)));
  return Buffer.from(JSON.stringify(sorted), 'utf8');
}

export async function createApprovalAcceptanceReceipt(
  input: Omit<ApprovalAcceptanceReceipt, 'schemaVersion' | 'eventType' | 'signerKeyId' | 'algorithm' | 'signature'>,
  signer: ApprovalReceiptSigner,
): Promise<ApprovalAcceptanceReceipt> {
  const unsigned = {
    schemaVersion: 1 as const,
    eventType: 'APPROVAL_ACCEPTANCE_RECEIPT' as const,
    ...input,
    signerKeyId: signer.keyId,
    algorithm: 'RS256' as const,
  };
  const signature = await signer.signPayload(canonicalize(unsigned));
  return { ...unsigned, signature: signature.toString('base64') };
}

export function verifyApprovalAcceptanceReceipt(
  receipt: ApprovalAcceptanceReceipt,
  publicKeyPem: string,
): boolean {
  try {
    const { signature, ...unsigned } = receipt;
    const key = createPublicKey(publicKeyPem);
    return key.asymmetricKeyType === 'rsa' && verifySignature(
      'sha256',
      canonicalize(unsigned),
      { key, padding: constants.RSA_PKCS1_PADDING },
      Buffer.from(signature, 'base64'),
    );
  } catch {
    return false;
  }
}

export function parseApprovalAcceptanceReceipt(value: string): ApprovalAcceptanceReceipt {
  const parsed: unknown = JSON.parse(value);
  if (!parsed || typeof parsed !== 'object') throw new Error('Approval acceptance receipt must be an object');
  const receipt = parsed as Record<string, unknown>;
  const requiredStrings = [
    'acceptedAt', 'correlationId', 'runbookId', 'authorityId', 'nonceSha256',
    'envelopeSha256', 'signerKeyId', 'algorithm', 'signature',
  ];
  if (
    receipt['schemaVersion'] !== 1 ||
    receipt['eventType'] !== 'APPROVAL_ACCEPTANCE_RECEIPT' ||
    requiredStrings.some((field) => typeof receipt[field] !== 'string' || receipt[field] === '') ||
    receipt['algorithm'] !== 'RS256' ||
    !/^[a-f0-9]{64}$/.test(String(receipt['nonceSha256'])) ||
    !/^[a-f0-9]{64}$/.test(String(receipt['envelopeSha256'])) ||
    !/^https:\/\/[a-z0-9-]+\.vault\.azure\.net\/keys\/[A-Za-z0-9-]+\/[A-Za-z0-9]+$/i.test(String(receipt['signerKeyId']))
  ) {
    throw new Error('Approval acceptance receipt is invalid');
  }
  return parsed as ApprovalAcceptanceReceipt;
}

export function loadApprovalReceiptSignerFromEnv(
  keyId = process.env['KORENET_APPROVAL_RECEIPT_KEY_ID'],
): ApprovalReceiptSigner {
  if (!keyId) throw new Error('KORENET_APPROVAL_RECEIPT_KEY_ID is required');
  return new KeyVaultApprovalReceiptSigner(keyId);
}
