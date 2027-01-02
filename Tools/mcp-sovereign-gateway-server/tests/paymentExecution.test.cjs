const { test } = require('node:test');
const assert = require('node:assert/strict');
const { randomUUID, createHash } = require('node:crypto');
const { readFileSync } = require('node:fs');
const { resolve } = require('node:path');
const { operatorPayment, paymentRunbook } = require('../dist/paymentExecution.js');
const { nativeCrossingArgs } = require('../dist/nativePolicy.js');

process.env.KORENET_NATIVE_POLICY = readFileSync(resolve(__dirname, '../../../config/native-settlement/native-routing.json'), 'utf8');
const hash = data => createHash('sha256').update(JSON.stringify(data)).digest('hex');
function fixture() {
  process.env.PAYMENT_OPERATOR_ENABLED = 'true';
  const tid = process.env.ENTRA_TENANT_ID = randomUUID();
  const azp = process.env.PAYMENT_OPERATOR_CLIENT_ID = randomUUID();
  const caller = { authenticationMethod: 'entra-oauth', verifiedClaims: {
    tid, azp, oid: randomUUID(), exp: Date.now()/1000+100, scp: 'KoreNet.Write', roles: ['Payments.Execute'],
  }};
  const c = { ...nativeCrossingArgs({}), financial: true, fromBank: 'one', toBank: 'one',
    amount: '1.01', minorUnits: '101', currency: 'EUR', status: 'SETTLED_LOCAL', bankPostingStatus: 'NOT_SUBMITTED',
    ledgerPostingIds: ['p1','p2'], reservationReferences: ['r1'], parties: ['pair1'], sourceAccount: 'source',
    beneficiaryName: 'Synthetic Recipient', beneficiaryAccount: 'synthetic-destination', beneficiaryBic: 'FAKENL2A',
    legs: [{ type:'DEBIT', bankNodeId:'one', accountId:'source', minorUnits:'101', currency:'EUR' }] };
  delete c.mode; // persisted crossings carry settlementMode only
  const r = { crossingReference:'x', status:'REGISTERED_LOCAL_ONLY', deliveryStatus:'NOT_DELIVERED',
    bankPostingStatus:'NOT_SUBMITTED', settlementMode:'unified', pipeline:'universal-settlement', minorUnits:'101', currency:'EUR' };
  const hold = { crossingReference:'x', status:'RESERVED_LOCAL_ONLY', bankNodeId:'one', accountId:'source',
    minorUnits:'101', currency:'EUR' };
  const m = { live:true, runtimeConnectivityVerified:true, memberNodeState:'LIVE', blockedReasons:[],
    ksscpMemberRegistry:true, ksscpStatus:'ACTIVE', pairingManifestConflict:false, manifestDeclaredBankNodeId:'one',
    pairingId:'pair1', pairingManifestPairingId:'pair1', ksscpPairingId:'pair1', bic:'FAKENL2A' };
  const calls = [];
  const desk = { crossings:{get:()=>c}, registrations:{get:()=>r}, reservations:{get:()=>hold},
    members:()=>new Map([['one',m]]), invokeOnce:async (args, id) => {
      calls.push(args);
      return { jsonrpc:'2.0', id, result:{content:[{type:'text',text:JSON.stringify({
        mode:'PRODUCTION', runbookId:paymentRunbook, status:'ACCEPTED', correlationId:id, receiptSha256:hash('receipt'), uetr:randomUUID(),
        instructionSha256:args.parameters.instructionSha256, releaseSha256:args.parameters.releaseSha256,
      })}]}};
    } };
  const body = { crossingReference:'x', registrationReference:'reg', releaseSha256:hash('release') };
  const prepare = () => operatorPayment('prepare',body,caller,desk);
  const submit = command => operatorPayment('execute',command,caller,desk);
  return {caller,c,r,hold,m,calls,desk,body,prepare,submit};
}
async function command(f) {
  const { correlationId } = await f.prepare();
  const envelope = {version:1,algorithm:'RS256',authorityId:'maker',authorityRole:'officer',
    sourceChannel:'test',correlationId,runbookId:paymentRunbook,nonce:randomUUID(),parametersSha256:hash('mock'),
    issuedAt:new Date().toISOString(),expiresAt:new Date(Date.now()+60000).toISOString(),signature:'executor-test-double'};
  return {...f.body,confirmationPhrase:'CONFIRM RUNBOOK EXECUTION: '+paymentRunbook,
    approvalEnvelope:envelope,checkerApprovalEnvelope:{...envelope,authorityId:'checker',nonce:randomUUID()}};
}
test('prepare is stable, redacted and does not submit',async()=>{
  const f=fixture(), a=await f.prepare();
  assert.deepEqual(await f.prepare(),a);
  assert.equal(a.parameters.amount,'1.01');
  assert.doesNotMatch(JSON.stringify(a),/Synthetic Recipient|synthetic-destination/);
  assert.equal(f.calls.length,0);
});
test('reject plugin/shared identities, invalid operator, untrusted inputs and disabled service',async()=>{
  for (const change of [f=>f.caller.authenticationMethod='shared-bearer',f=>f.caller.verifiedClaims.roles=[],
    f=>f.caller.verifiedClaims.azp=randomUUID(), f=>f.caller.verifiedClaims.tid=randomUUID(),
    f=>f.caller.verifiedClaims.exp=1,f=>f.body.amount='9.99',f=>process.env.PAYMENT_OPERATOR_ENABLED='false']) {
    const f=fixture(); change(f); await assert.rejects(f.prepare()); assert.equal(f.calls.length,0);
  }
});
test('recheck pairing, reservation, route and stored crossing at execution',async()=>{
  for (const change of [f=>f.m.live=false,f=>f.m.ksscpPairingId='other',f=>f.m.blockedReasons=['BLOCKED'],
    f=>f.m.runtimeConnectivityVerified=false,f=>f.m.manifestDeclaredBankNodeId='alias', f=>f.c.settlementMode='slt',
    f=>f.c.status='MATCHED',f=>f.c.policyRevision='stale',f=>f.c.bankPostingStatus='POSTED',
    f=>f.hold.accountId='other', f=>f.r.minorUnits='1',f=>f.c.beneficiaryBic='OTHER']) {
    const f=fixture(), request=await command(f); change(f); await assert.rejects(f.submit(request)); assert.equal(f.calls.length,0);
  }
});
test('reject wrong confirmation, repeated maker, wrong correlation or injected RPC',async()=>{
  for (const change of [a=>a.confirmationPhrase+=' ',a=>a.checkerApprovalEnvelope.authorityId='maker',
    a=>a.approvalEnvelope.correlationId=randomUUID(),a=>a.runbookId='other']) {
    const f=fixture(), a=await command(f); change(a); await assert.rejects(f.submit(a)); assert.equal(f.calls.length,0);
  }
});
test('bounded acceptance is never bank finality',async()=>{
  const f=fixture(), result=await f.submit(await command(f));
  assert.equal(f.calls.length,1); assert.equal(result.status,'ACCEPTED');
  assert.equal(result.finalityVerified,false); assert.equal(result.bankPostingVerified,false);
});
test('timeout, rejected envelope or malformed response never triggers automatic retry',async()=>{
  for(const response of [null,{error:'denied'},{result:{success:true}}]) {
    const f=fixture(); let count=0;
    f.desk.invokeOnce=async()=>{ count++; if(!response) throw Error('timeout'); return response };
    const result=await f.submit(await command(f));
    assert.equal(count,1); assert.equal(result.status,'RECONCILE_REQUIRED'); assert.equal(result.retryAllowed,false);
  }
});

test('uncertain or shadow receipts require reconciliation with no replay', async () => {
  for (const patch of [{mode:undefined},{mode:'SHADOW'},{shadow:true},{dryRun:true},{simulated:true}]) {
    const f = fixture(), submit = f.desk.invokeOnce;
    f.desk.invokeOnce = async (...args) => {
      const rpc = await submit(...args);
      const item = rpc.result.content[0];
      item.text = JSON.stringify({...JSON.parse(item.text), ...patch});
      return rpc;
    };
    const result = await f.submit(await command(f));
    assert.equal(f.calls.length, 1);
    assert.equal(result.status, 'RECONCILE_REQUIRED');
    assert.equal(result.retryAllowed, false);
  }
});
