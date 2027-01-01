import { createHash, generateKeyPairSync, randomUUID, sign } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { v5 } from 'uuid';
import { resolveDualApprovalRequirement } from './dualApprovalSpec';
import { acceptedPayment, executeUnifiedPayment, PAYMENT_ID, verifyPaymentRelease } from './unifiedPayment';

const keys = generateKeyPairSync('rsa', { modulusLength: 2048 });
const pem = keys.publicKey.export({ type: 'spki', format: 'pem' }) as Buffer;
const sha = (x: Buffer|string) => createHash('sha256').update(x).digest('hex');
const tenant = randomUUID(), operator = randomUUID(), now = Math.floor(Date.now()/1000);
const correlation = v5(PAYMENT_ID + '/test-order', tenant);
const pair = ['demo', 'pair', 'FAKENL2A'];
// Checksum-valid synthetic test data with a fictitious bank identifier.
const bban = 'FAKE0000000001';
const iban = 'NL' + String(98n - BigInt('15102014' + '0000000001' + '232100') % 97n).padStart(2,'0') + bban;
const release = {
  issuer:'korenet/treasury', audience:PAYMENT_ID, tenantId:tenant, operatorId:operator,
  crossingReference:'test-order', registrationReference:'reg', correlationId:correlation,
  issuedAt:now-5, expiresAt:now+55, route:'USETTL_UNIFIED', source:pair, destination:pair,
  sourceAccount:'source', sourceVaultId:'vault', sourceName:'Test', sourceBank:'Demo', sourceAddress:'Test',
  beneficiaryName:'Test Payee', beneficiaryAccount:iban, beneficiaryBank:'Demo',
  currency:'EUR', minorUnits:'101', reservationReference:'r1', accountStatus:'ACTIVE', accountReceipt:'a',
  pairingReceipt:'p', connectivityVerified:true, payeeMatch:true, complianceCleared:true, treasuryQuorumReceipt:'q',
  bankHoldReceipt:'hold', bankHoldMinorUnits:'101', bankHoldExpiresAt:now+60, fundsReserved:true,
};
const params = {
  tenantId:tenant, operatorId:operator, crossingReference:'test-order', registrationReference:'reg',
  amount:'1.01', currency:'EUR' as const, execute:true as const, executionFlag:true as const, dryRun:false as const,
  executionIntentObject:{action:'USETTL_UNIFIED' as const,correlationId:correlation},
  instructionSha256:sha(JSON.stringify([pair,pair,'source','Test Payee',iban,'101','EUR','r1'])),
  releaseSha256:sha(JSON.stringify(release)),
};
function verify(changes={}, overwrite={}, corr=correlation, invalid=false) {
  const raw = Buffer.from(JSON.stringify({...release,...changes}));
  const sig = sign('RSA-SHA256', raw, keys.privateKey);
  if (invalid) sig[0] ^= 1;
  return verifyPaymentRelease(raw,sig,pem,{...params,releaseSha256:sha(raw),...overwrite},corr,tenant,now);
}

test('shipped contract requires maker and checker', () => {
  expect(resolveDualApprovalRequirement(PAYMENT_ID,resolve(__dirname,'../../..')).status).toBe('REQUIRED');
  expect(readFileSync(resolve(__dirname,'../runtime-payload-manifest.txt'),'utf8')).toContain('config/runbooks/'+PAYMENT_ID+'.yaml|');
});
test('accept only the matching signed instruction', () => {
  expect(verify().p).toEqual(params);
  expect(()=>verify({}, {}, correlation, true)).toThrow();
  expect(()=>verify({}, {releaseSha256:'0'.repeat(64)})).toThrow();
  expect(()=>verify({}, {}, randomUUID())).toThrow();
  expect(()=>verify({}, {amount:'2.01'})).toThrow();
  expect(()=>verify({}, {operatorId:randomUUID()})).toThrow();
  expect(()=>verify({}, {execute:false})).toThrow();
});
test.each([{expiresAt:now},{issuedAt:now+1},{expiresAt:now+130},{bankHoldExpiresAt:now+1},
  {fundsReserved:false},{bankHoldMinorUnits:'100'},{accountStatus:'PENDING'},{payeeMatch:false},
  {connectivityVerified:false},{complianceCleared:false},{sourceAccount:'other'},{beneficiaryName:'other'},
  {pairingReceipt:''},{treasuryQuorumReceipt:''},{route:'SWIFT'},{currency:'USD'}])('reject mismatched release %j', changes=>{
  expect(()=>verify(changes)).toThrow();
});
test('positive response is acceptance only and must include matching identifiers',()=>{
  const ack = {mode:"PRODUCTION",success:true,koreId:correlation,escrow:{success:true,escrowId:'escrow',uetr:randomUUID()},settlement:{status:'SETTLED'}};
  const accepted = acceptedPayment(JSON.stringify(ack),correlation,params);
  expect(accepted).toMatchObject({status:'ACCEPTED',bankPostingVerified:false,finalityVerified:false});
  for(const bad of [{},{...ack,mode:undefined},{...ack,mode:"SHADOW"},{...ack,shadow:true},{...ack,escrow:{...ack.escrow,dryRun:true}},{...ack,settlement:{...ack.settlement,simulated:true}},{...ack,koreId:randomUUID()},{...ack,escrow:{}},{...ack,settlement:{status:'FAILED'}}])
    expect(()=>acceptedPayment(JSON.stringify(bad),correlation,params)).toThrow();
});
test('execution disabled by default',async()=>{
  const prior=process.env.UNIFIED_PAYMENT_ENABLED;
  delete process.env.UNIFIED_PAYMENT_ENABLED;
  try { await expect(executeUnifiedPayment(params,correlation,tenant)).rejects.toThrow('DISABLED'); }
  finally { if(prior!==undefined) process.env.UNIFIED_PAYMENT_ENABLED=prior; }
});
