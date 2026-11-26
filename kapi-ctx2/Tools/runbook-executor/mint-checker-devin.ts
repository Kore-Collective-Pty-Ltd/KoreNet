import { createSign, createHash, generateKeyPairSync, randomBytes } from 'node:crypto';
import { constants } from 'node:crypto';
import fs from 'node:fs';

const PRIVATE_KEY_PATH = 'C:\\Users\\BryanMaiden\\certs\\devin-omega777-authority\\authority-rs256-private.pem';
const RUNBOOK_ID = process.env['MINT_RUNBOOK_ID'] ?? 'RB-INVESTEC-FNB-KORE-CHAIN-ZAR5000-001';
const CORRELATION_ID = process.env['MINT_CORRELATION_ID'] ?? '2d46faac-33fc-40b8-a854-8f293b8f65e3';
const PARAMETERS = JSON.parse(process.env['MINT_PARAMETERS_JSON'] ?? '{}');
const OUT_FILE = process.env['MINT_OUT'] ?? 'envelope-checker-devin.json';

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

const parametersSha256 = createHash('sha256').update(canonicalize(PARAMETERS), 'utf8').digest('hex');
const now = Date.now();
const envelope = {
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
const privateKey = fs.readFileSync(PRIVATE_KEY_PATH, 'utf8');
const signer = createSign('RSA-SHA256');
signer.update(payload);
const signature = signer.sign({ key: privateKey, padding: constants.RSA_PKCS1_PADDING }, 'base64');
const signed = { ...envelope, signature };
fs.writeFileSync(OUT_FILE, JSON.stringify(signed, null, 2));
console.log(`checker envelope minted: authorityId=${envelope.authorityId} correlationId=${CORRELATION_ID} parametersSha256=${parametersSha256} expiresAt=${envelope.expiresAt}`);
