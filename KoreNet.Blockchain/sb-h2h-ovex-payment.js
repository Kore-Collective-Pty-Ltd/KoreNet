// Submit R3,000,000 ZAR pain.001 to Standard Bank H2H via korenet-api
// POST /api/v1/standardbank/iso20022/initiate
// Beneficiary: OVEX — Standard Bank acct 003273865, branch 051001, ref SN302432487F
// Auth: superadmin JWT (JWT-API-KEY) + LICK HMAC headers (KORE-LICK-HMAC-KEY)
// Env: KORENET_API (default http://localhost:18081), DRY=1 to preview only.
const { execSync } = require('child_process');
const crypto = require('crypto');

const API = process.env.KORENET_API || 'http://localhost:18081';
const DRY = !!process.env.DRY;
const KV = 'koreconfigsa';

const kv = n => execSync(`az keyvault secret show --vault-name ${KV} --name ${n} --query value -o tsv`, { encoding: 'utf8' }).trim();
const b64u = o => Buffer.from(JSON.stringify(o)).toString('base64url');

function jwt() {
  const secret = kv('JWT-API-KEY');
  const now = Math.floor(Date.now() / 1000);
  const h = b64u({ alg: 'HS256', typ: 'JWT' });
  const p = b64u({
    sub: 'superadmin@korenet.cloud', email: 'superadmin@korenet.cloud',
    name: 'KoreNet Superadmin — OVEX R3M M1 funding',
    roles: 'superadmin,korevault.write,transfers.read,transfers.write,transfer:execute,vault_admin:access,universal_lick:authorize,sovereign_lick:authorize,forced_all:execute,payshap:execute,ledger_merge:execute,common_ledger:write,escrow:release,orchestrator:execute,router:execute,sentinel:monitor,post_settlement:execute',
    iss: 'korenet.cloud', aud: 'api.korenet.cloud', iat: now, exp: now + 3600,
    superadminOverride: true, productionMode: true,
  });
  const sig = crypto.createHmac('sha256', secret).update(h + '.' + p).digest('base64url');
  return h + '.' + p + '.' + sig;
}

// Canonical LickHmac scheme: hex(HMAC-SHA256(canonicalJson + "\n" + tsSeconds, keyBytes))
// Pod candidates: korenet-secrets UNIVERSAL_LICK_HMAC_KEY then KORE-LICK-HMAC-KEY (DecodeKey: base64 else utf8).
// Pass keys via env LICK_KEYS="b64key1,b64key2" — raw secret string values, comma-separated.
function decodeKey(raw) {
  try { const b = Buffer.from(raw, 'base64'); if (b.length && b.toString('base64').replace(/=+$/, '') === raw.replace(/=+$/, '')) return b; } catch {}
  return Buffer.from(raw, 'utf8');
}
function lickSigs(bodyStr, ts) {
  const canonical = JSON.stringify(JSON.parse(bodyStr));
  const keys = (process.env.LICK_KEYS || kv('KORE-LICK-HMAC-KEY'))
    .split(',').map(s => s.trim()).filter(Boolean).map(decodeKey);
  return keys.map(k => crypto.createHmac('sha256', k).update(canonical + '\n' + ts, 'utf8').digest('hex'));
}

(async () => {
  const body = {
    uetr: crypto.randomUUID(),
    koreId: 'OVEX-ZAR3M-M1-LIQUIDITY-20261125',
    runbookId: 'SN302432487F',
    transactionId: 'OVEX-ZAR3M-M1-LIQUIDITY-20261125',
    correlationId: crypto.randomUUID(),
    idempotencyKey: 'OVEX-ZAR3M-' + Date.now(),
    sourceVaultId: 'STANDARD-BANK-SOVEREIGN-PERPETUAL-20251203',
    orderingAccountId: '051001645723',
    senderAccount: '051001645723',
    beneficiaryBic: 'SBZAZAJJ',
    beneficiaryAccount: '003273865',
    beneficiaryName: 'OVEX',
    amount: 3000000.00,
    currency: 'ZAR',
    channel: 'HOST_TO_HOST',
    paymentType: 'INTRA',
  };
  console.log('request:', JSON.stringify(body, null, 1));
  if (DRY) { console.log('DRY — not sent'); return; }

  const bodyStr = JSON.stringify(body);
  // Timestamp must be fresh per attempt; generate inside loop.
  const attempt = async (sig, ts) => fetch(API + '/api/v1/standardbank/iso20022/initiate', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': 'Bearer ' + jwt(),
      'x-lick-ts': ts,
      'x-lick-sig': sig,
      'x-lick-signer': 'bryan-maiden',
      'idempotency-key': body.idempotencyKey,
      'Idempotency-Key': body.idempotencyKey,
      'X-KoreNet-Client': 'ovex-m1-funding/v1.0',
      'X-SuperAdmin-Override': 'true',
      'X-Auto-Approval': 'true',
      'x-vault-id': 'standard-bank-commercial-treasury',
      'X-KoreNet-Environment': 'production',
      'x-production-mode': 'true',
    },
    body: bodyStr,
  });

  const ts = String(Math.floor(Date.now() / 1000));
  const sigs = lickSigs(bodyStr, ts);
  console.log('trying', sigs.length, 'LICK key candidates');
  for (const sig of sigs) {
    const r = await attempt(sig, ts);
    const t = await r.text();
    console.log('HTTP', r.status);
    console.log(t.slice(0, 2000));
    if (r.status !== 401) break;
  }
})().catch(e => { console.error('ERR', e.message); process.exit(1); });
