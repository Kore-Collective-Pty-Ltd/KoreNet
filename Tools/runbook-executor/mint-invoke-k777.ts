import { CryptographyClient, KnownSignatureAlgorithms } from '@azure/keyvault-keys';
import { DefaultAzureCredential } from '@azure/identity';
import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js';
import { createSign, createHash, randomBytes, constants } from 'node:crypto';
import fs from 'node:fs';

const RUNBOOK_ID = 'RB-K777-TREASURY-RESERVE';
const ENDPOINT = process.env['INVOKE_ENDPOINT'] ?? 'http://localhost:9094/mcp';
const PARAMS_FILE = process.env['PARAMS_FILE'] ?? '';
const CORRELATION_ID = process.env['CORRELATION_ID'] ?? '';
const DEVIN_KEY = 'C:\\Users\\BryanMaiden\\certs\\devin-omega777-authority\\authority-rs256-private.pem';
const BRYAN_KEYID = 'https://koreconfigsa.vault.azure.net/keys/rb-approval-bryan-maiden/8acb7ff3657f4f9b801b7c58111e6cf6';

function canonicalize(value: unknown): string {
  if (value === null || value === undefined) return 'null';
  if (typeof value === 'boolean') return value ? 'true' : 'false';
  if (typeof value === 'number') {
    if (!Number.isFinite(value)) throw new Error('non-finite');
    return JSON.stringify(value);
  }
  if (typeof value === 'string') return JSON.stringify(value);
  if (Array.isArray(value)) return `[${value.map(canonicalize).join(',')}]`;
  if (typeof value === 'object') {
    const record = value as Record<string, unknown>;
    return `{${Object.keys(record).sort()
      .map((k) => `${JSON.stringify(k)}:${canonicalize(record[k])}`).join(',')}}`;
  }
  throw new Error('unsupported');
}

function unsignedEnvelope(authorityId: string, parametersSha256: string) {
  const now = Date.now();
  return {
    version: 1,
    algorithm: 'RS256',
    authorityId,
    authorityRole: 'sovereign-signer',
    sourceChannel: 'sovereign-quorum-approvals',
    runbookId: RUNBOOK_ID,
    correlationId: CORRELATION_ID,
    parametersSha256,
    nonce: randomBytes(24).toString('base64url'),
    issuedAt: new Date(now).toISOString(),
    expiresAt: new Date(now + 4 * 60 * 1000).toISOString(),
  };
}

function signLocal(unsigned: Record<string, unknown>): string {
  const payload = Buffer.from(canonicalize(unsigned), 'utf8');
  const signer = createSign('RSA-SHA256');
  signer.update(payload);
  return signer.sign({ key: fs.readFileSync(DEVIN_KEY, 'utf8'), padding: constants.RSA_PKCS1_PADDING }, 'base64');
}

async function signKv(unsigned: Record<string, unknown>): Promise<string> {
  const digest = createHash('sha256').update(Buffer.from(canonicalize(unsigned), 'utf8')).digest();
  const client = new CryptographyClient(BRYAN_KEYID, new DefaultAzureCredential());
  const signed = await client.sign(KnownSignatureAlgorithms.RS256, digest);
  return Buffer.from(signed.result).toString('base64');
}

async function main() {
  const parameters = JSON.parse(fs.readFileSync(PARAMS_FILE, 'utf8'));
  const parametersSha256 = createHash('sha256').update(canonicalize(parameters), 'utf8').digest('hex');
  const makerU = unsignedEnvelope('devin-omega777-authority', parametersSha256);
  const maker = { ...makerU, signature: signLocal(makerU) };
  const checkerU = unsignedEnvelope('bryan-maiden', parametersSha256);
  const checker = { ...checkerU, signature: await signKv(checkerU) };
  console.log(`envelopes minted maker=devin-omega777-authority checker=bryan-maiden sha=${parametersSha256} expires=${maker.expiresAt}`);

  const client = new Client({ name: 'k777-invoker', version: '1.0.0' });
  const transport = new StreamableHTTPClientTransport(new URL(ENDPOINT));
  await client.connect(transport);
  try {
    const result = await client.callTool({
      name: 'runbooks.execute',
      arguments: {
        runbookId: RUNBOOK_ID,
        parameters,
        confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${RUNBOOK_ID}`,
        correlationId: CORRELATION_ID,
        severity: 'CRITICAL',
        approvalEnvelope: maker,
        checkerApprovalEnvelope: checker,
      },
    });
    for (const c of (result.content as any[])) {
      if (c.type === 'text') {
        try { console.log(JSON.stringify(JSON.parse(c.text), null, 2)); }
        catch { console.log(c.text); }
      }
    }
    if (result.isError) process.exit(1);
  } finally {
    await transport.close();
  }
}
main().catch((e) => { console.error('ERR', e?.message ?? e); process.exit(1); });
