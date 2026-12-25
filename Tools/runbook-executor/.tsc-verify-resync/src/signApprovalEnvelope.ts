import { CryptographyClient, KnownSignatureAlgorithms } from '@azure/keyvault-keys';
import { DefaultAzureCredential } from '@azure/identity';
import type { TokenCredential } from '@azure/core-auth';
import { createHash, randomBytes, randomUUID } from 'node:crypto';
import fs from 'node:fs';
import {
  APPROVAL_ENVELOPE_VERSION,
  MAX_APPROVAL_LIFETIME_MS,
  type ApprovalEnvelope,
  approvalSigningPayload,
  hashApprovalParameters,
} from './approvalEnvelope';

export type SignerInput = {
  keyId: string;
  authorityId: string;
  authorityRole: string;
  sourceChannel: string;
  runbookId: string;
  correlationId: string;
  parameters: Record<string, unknown>;
  issuedAt: Date;
  lifetimeSeconds: number;
  nonce: string;
};

export async function signApprovalEnvelope(
  input: SignerInput,
  credential: TokenCredential = new DefaultAzureCredential(),
): Promise<ApprovalEnvelope> {
  const unsigned = buildUnsignedApprovalEnvelope(input);
  const payloadDigest = createHash('sha256').update(approvalSigningPayload(unsigned)).digest();
  const cryptoClient = new CryptographyClient(input.keyId, credential);
  const signed = await cryptoClient.sign(KnownSignatureAlgorithms.RS256, payloadDigest);
  return { ...unsigned, signature: Buffer.from(signed.result).toString('base64') };
}

export function buildUnsignedApprovalEnvelope(input: SignerInput): Omit<ApprovalEnvelope, 'signature'> {
  if (!/^https:\/\/[a-z0-9-]+\.vault\.azure\.net\/keys\/[A-Za-z0-9-]+\/[A-Za-z0-9]+$/i.test(input.keyId)) {
    throw new Error('keyId must be a versioned Azure Key Vault key URL');
  }
  if (!Number.isInteger(input.lifetimeSeconds) || input.lifetimeSeconds < 1 || input.lifetimeSeconds * 1000 > MAX_APPROVAL_LIFETIME_MS) {
    throw new Error('lifetimeSeconds must be between 1 and 300');
  }
  const expiresAt = new Date(input.issuedAt.getTime() + input.lifetimeSeconds * 1000);
  return {
    version: APPROVAL_ENVELOPE_VERSION,
    algorithm: 'RS256',
    authorityId: input.authorityId,
    authorityRole: input.authorityRole,
    sourceChannel: input.sourceChannel,
    runbookId: input.runbookId,
    correlationId: input.correlationId,
    parametersSha256: hashApprovalParameters(input.parameters),
    nonce: input.nonce,
    issuedAt: input.issuedAt.toISOString(),
    expiresAt: expiresAt.toISOString(),
  };
}

async function main(): Promise<void> {
  const args = parseArgs(process.argv.slice(2));
  const parameters = readJsonObject(args.get('parameters-file'), 'parameters');
  const envelope = await signApprovalEnvelope({
    keyId: required(args, 'key-id'),
    authorityId: required(args, 'authority-id'),
    authorityRole: required(args, 'authority-role'),
    sourceChannel: required(args, 'source-channel'),
    runbookId: required(args, 'runbook-id'),
    correlationId: args.get('correlation-id') ?? randomUUID(),
    parameters,
    issuedAt: new Date(),
    lifetimeSeconds: Number.parseInt(args.get('lifetime-seconds') ?? '300', 10),
    nonce: randomBytes(24).toString('base64url'),
  });

  process.stdout.write(`${JSON.stringify(envelope, null, 2)}\n`);
}

function parseArgs(argv: string[]): Map<string, string> {
  const args = new Map<string, string>();
  for (let index = 0; index < argv.length; index += 2) {
    const key = argv[index];
    const value = argv[index + 1];
    if (!key?.startsWith('--') || !value || value.startsWith('--')) {
      throw new Error(`Invalid argument near ${key ?? '<end>'}; expected --name value`);
    }
    args.set(key.slice(2), value);
  }
  return args;
}

function required(args: ReadonlyMap<string, string>, name: string): string {
  const value = args.get(name);
  if (!value) throw new Error(`Missing required --${name}`);
  return value;
}

function readJsonObject(filePath: string | undefined, label: string): Record<string, unknown> {
  if (!filePath) throw new Error(`Missing required --${label}-file`);
  const parsed: unknown = JSON.parse(fs.readFileSync(filePath, 'utf8'));
  if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
    throw new Error(`${label} file must contain a JSON object`);
  }
  return parsed as Record<string, unknown>;
}

if (require.main === module) {
  main().catch((error: unknown) => {
    const message = error instanceof Error ? error.message : String(error);
    process.stderr.write(`[signApprovalEnvelope] failed: ${message}\n`);
    process.exit(1);
  });
}
