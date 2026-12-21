import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js';
import { createSign, createHash, randomBytes } from 'node:crypto';
import { constants } from 'node:crypto';
import fs from 'node:fs';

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

const RUNBOOK_ID = 'RB-GLOBALPI-JPM-BBVA-MX-SWIFT-USD688000-001';
const CORRELATION_ID = crypto.randomUUID();

const params = {
  execute: true,
  instructionId: 'GLOBALPI-OUT-20261201-001',
  uetr: '4e0f5407-52d3-5f28-9901-19257bc862f2',
  senderTreasuryId: 'TREASURY-AMERICAS-USD-001',
  senderBic: 'CHASUS33XXX',
  beneficiaryId: 'BEN-BCMR-012180001914237546',
  beneficiaryName: 'AGRONEGOCIOS LAAD SA DE CV SOFOM ENR',
  beneficiaryBic: 'BCMRMXMMXXX',
  amount: '688000.00',
  currency: 'USD',
  rail: 'SWIFT_GPI',
  corridor: 'JPM-BBVA-MX',
  purpose: 'OWNER_DIRECTED_TRANSFER',
  beneficiaryScreeningStatus: 'UNSCREENED',
  senderAccountSecretRef: 'koreconfigsa/JPM-ACCOUNT-NUMBER',
  beneficiaryAccountNumber: '012180001914237546',
  riskAttestations: ['BBVA-MX-01', 'BBVA-MX-02', 'BBVA-MX-03', 'BBVA-MX-04', 'BBVA-MX-05'],
  executionIntentObject: {
    runbookId: RUNBOOK_ID,
    requestedAction: 'SUBMIT_GLOBALPI_OUTBOUND_PAYMENT',
    instructionId: 'GLOBALPI-OUT-20261201-001',
    verificationOnly: false,
  },
  clearedFundsAttested: true,
  complianceCleared: true,
  sourceVaultId: 'CHASUS33_CORRIDOR',
};

const parametersSha256 = createHash('sha256').update(canonicalize(params), 'utf8').digest('hex');
const now = Date.now();
const envelope: Record<string, unknown> = {
  version: 1,
  algorithm: 'RS256',
  authorityId: 'devin-omega777-authority',
  authorityRole: 'sovereign-signer',
  sourceChannel: 'sovereign-quorum-approvals',
  runbookId: RUNBOOK_ID,
  correlationId: CORRELATION_ID,
  parametersSha256,
  nonce: randomBytes(24).toString('base64url'),
  issuedAt: new Date(now).toISOString(),
  expiresAt: new Date(now + 4 * 60 * 1000).toISOString(),
};
const payload = Buffer.from(canonicalize(envelope), 'utf8');
const privateKey = fs.readFileSync('C:/Users/BryanMaiden/certs/devin-omega777-authority/authority-rs256-private.pem', 'utf8');
const signer = createSign('RSA-SHA256');
signer.update(payload);
envelope['signature'] = signer.sign({ key: privateKey, padding: constants.RSA_PKCS1_PADDING }, 'base64');

console.log('correlationId:', CORRELATION_ID);
console.log('parametersSha256:', parametersSha256);

async function main() {
  const client = new Client({ name: 'devin-cli', version: '0.1.0' });
  const transport = new StreamableHTTPClientTransport(new URL('http://localhost:9094/mcp'));
  await client.connect(transport);
  const res = await client.callTool({ name: 'runbooks_execute', arguments: {
    runbookId: RUNBOOK_ID,
    parameters: params,
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-GLOBALPI-JPM-BBVA-MX-SWIFT-USD688000-001',
    approvalEnvelope: envelope,
  }}, undefined, { timeout: 600000, maxTotalTimeout: 600000 });
  console.log(JSON.stringify(res.content, null, 1).slice(0, 8000));
  await transport.close();
}
main().catch((e) => { console.error('ERR', e?.message ?? e); process.exit(1); });
