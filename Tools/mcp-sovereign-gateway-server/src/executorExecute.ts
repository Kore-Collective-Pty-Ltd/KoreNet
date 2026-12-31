import { request } from 'node:https';
import { readFile, stat } from 'node:fs/promises';
import { constants, createHash, createPrivateKey, createPublicKey, verify, X509Certificate, randomUUID } from 'node:crypto';
import { WorkloadIdentityCredential } from '@azure/identity';
import { z } from 'zod';
import { callerContext, type CallerIdentity } from './nodeDeskPassport.js';
import { gatewayAccessModes } from './executorRead.js';

const TENANT = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const ENDPOINT = new URL('https://mcp-bob.korenet.cloud/mcp');
const CONTROL = 'RB-ARGO-RECONCILIATION-CONTROL-001';
const RELEASE = 'RB-ARGO-APPSET-MULTICLUSTER-RELEASE-001';
const MAX_BYTES = 512 * 1024;
const sha = z.string().regex(/^[a-f0-9]{64}$/);
const id = z.string().uuid();
const name = z.string().min(1).max(128);
const runbook = z.enum([CONTROL, RELEASE]);
const envelope = z.object({
  version: z.literal(1), algorithm: z.literal('RS256'), authorityId: name, authorityRole: name,
  sourceChannel: name, runbookId: runbook, correlationId: id, parametersSha256: sha,
  nonce: z.string().regex(/^[A-Za-z0-9_-]{16,128}$/), issuedAt: z.string().datetime(),
  expiresAt: z.string().datetime(), signature: z.string().min(1).max(4096),
}).strict();
export const executionRequestSchema = z.object({
  runbookId: runbook, correlationId: id, confirmationPhrase: z.string().max(160),
  parameters: z.record(z.unknown()), approvalEnvelope: envelope,
}).strict();
type ExecutionRequest = z.infer<typeof executionRequestSchema>;
const intent = (runbookId: typeof CONTROL | typeof RELEASE, requestedAction: string) => z.object({
  runbookId: z.literal(runbookId), requestedAction: z.literal(requestedAction),
  movesMoney: z.literal(false), financialExecution: z.literal(false), verificationOnly: z.literal(false),
}).strict();
const suspend = z.object({action:z.literal('SUSPEND'),expectedSnapshotSha256:sha,execute:z.literal(true),
  executionIntentObject:intent(CONTROL,'SUSPEND_ARGO_RECONCILIATION')}).strict();
const restore = z.object({action:z.literal('RESTORE'),suspensionId:id,expectedSnapshotSha256:sha,execute:z.literal(true),
  executionIntentObject:intent(CONTROL,'RESTORE_ARGO_RECONCILIATION')}).strict();
const release = z.object({execute:z.literal(true),targetRevision:z.string().regex(/^[a-f0-9]{40}$/),
  rollbackRevision:z.string().regex(/^[a-f0-9]{40}$/),
  preExistingUnavailableDeployments:z.array(z.string().regex(/^[a-z0-9][a-z0-9.-]*$/)).max(5000),
  timeoutSeconds:z.number().int().min(300).max(1800),
  executionIntentObject:intent(RELEASE,'RELEASE_KORENET_UMBRELLA_IMMUTABLE_SHA')}).strict();

// Server-owned entitlement document: one exact operator/client/runbook/correlation/digest
// per grant. Never accept policy, public keys, or identity claims as tool arguments.
const policySchema = z.object({version:z.literal(1), grants:z.array(z.object({
  tenantId:z.literal(TENANT),operatorOid:id,clientId:id,runbookId:runbook,correlationId:id,
  parametersSha256:sha,authorityId:name,authorityRole:name,sourceChannel:name,
  publicKeyPem:z.string().min(1).max(8192), expiresAt:z.string().datetime(),
}).strict()).min(1).max(500)}).strict();

function canonical(value: unknown): string {
  if (value === null || typeof value === 'string' || typeof value === 'boolean' ||
      (typeof value === 'number' && Number.isFinite(value))) return JSON.stringify(value);
  if (Array.isArray(value)) return '[' + value.map(canonical).join(',') + ']';
  if (value && typeof value === 'object') {
    const obj = value as Record<string, unknown>;
    return '{' + Object.keys(obj).sort().filter(k=>obj[k]!==undefined).map(k=>JSON.stringify(k)+':'+canonical(obj[k])).join(',') + '}';
  }
  throw new Error('Invalid canonical execution input');
}
function hash(value: unknown) { return createHash('sha256').update(canonical(value)).digest('hex'); }

export function validateExecutionRequest(input:unknown, caller:CallerIdentity|undefined, policy:unknown, now=Date.now()):ExecutionRequest {
  if (!gatewayAccessModes(caller, Math.floor(now/1000)).execute.scopePresent) throw new Error('Delegated execution scope required');
  const req=executionRequestSchema.parse(input);
  if (req.runbookId===CONTROL) z.union([suspend,restore]).parse(req.parameters);
  else {
    const p=release.parse(req.parameters);
    if (p.targetRevision===p.rollbackRevision) throw new Error('Distinct target and rollback revisions required');
  }
  const approval=req.approvalEnvelope;
  const digest=hash(req.parameters);
  if (req.confirmationPhrase!=='CONFIRM RUNBOOK EXECUTION: '+req.runbookId ||
      approval.runbookId!==req.runbookId || approval.correlationId!==req.correlationId ||
      approval.parametersSha256!==digest) throw new Error('Execution approval context mismatch');
  const issued=Date.parse(approval.issuedAt), expires=Date.parse(approval.expiresAt);
  if (issued>now+30000 || expires<=now || expires<=issued || expires-issued>300000 ||
      approval.sourceChannel.toLowerCase()==='pandora') throw new Error('Execution approval time or channel rejected');
  const claims=caller!.verifiedClaims!;
  const matches=policySchema.parse(policy).grants.filter(g=>g.operatorOid===claims.oid &&
    g.clientId===(claims.azp??claims.appid) && g.runbookId===req.runbookId &&
    g.correlationId===req.correlationId && g.parametersSha256===digest &&
    g.authorityId===approval.authorityId && g.authorityRole===approval.authorityRole &&
    g.sourceChannel===approval.sourceChannel && Date.parse(g.expiresAt)>=expires);
  if(matches.length!==1) throw new Error('Exact execution entitlement not verified');
  const {signature,...unsigned}=approval;
  try {
    const key=createPublicKey(matches[0].publicKeyPem);
    if(key.asymmetricKeyType!=='rsa' ||
        !verify('sha256',Buffer.from(canonical(unsigned)),{key,padding:constants.RSA_PKCS1_PADDING},Buffer.from(signature,'base64')))
      throw new Error('Rejected');
  } catch { throw new Error('Execution approval signature invalid'); }
  return req;
}

async function file(setting:string) {
  const path=process.env[setting];
  if(!path) throw new Error('Dedicated execution credential or policy unavailable');
  const info=await stat(path);
  if(!info.isFile()||info.size<1||info.size>MAX_BYTES) throw new Error('Dedicated execution binding invalid');
  return readFile(path);
}
type Obj=Record<string,unknown>;
function object(x:unknown):Obj {
  if(!x||typeof x!=='object'||Array.isArray(x)) throw new Error('Invalid Bob response');
  return x as Obj;
}
async function sendToBob(execution:ExecutionRequest) {
  const clientId=id.parse(process.env.KORENET_BOB_EXECUTE_CLIENT_ID);
  const audience=z.string().regex(/^(?:api:\/\/)?[0-9a-f-]{36}$/i).parse(process.env.KORENET_BOB_EXECUTE_ENTRA_AUDIENCE);
  const tokenFilePath=process.env.KORENET_BOB_EXECUTE_FEDERATED_TOKEN_FILE;
  if(!process.env.AZURE_CLIENT_ID || clientId.toLowerCase()===process.env.AZURE_CLIENT_ID.toLowerCase() ||
     !tokenFilePath || !process.env.AZURE_FEDERATED_TOKEN_FILE || tokenFilePath===process.env.AZURE_FEDERATED_TOKEN_FILE)
    throw new Error('Separate execution workload identity required');
  const [cert,key,ca,readCert]=await Promise.all([
    file('KORENET_BOB_EXECUTE_CERT_FILE'),file('KORENET_BOB_EXECUTE_KEY_FILE'),file('KORENET_BOB_EXECUTE_CA_FILE'),file('KORENET_BOB_READ_CERT_FILE')
  ]);
  const leaf=new X509Certificate(cert),readLeaf=new X509Certificate(readCert);
  if(leaf.fingerprint256===readLeaf.fingerprint256 ||
     leaf.publicKey.export({type:'spki',format:'der'}).equals(readLeaf.publicKey.export({type:'spki',format:'der'})) ||
     !leaf.checkPrivateKey(createPrivateKey(key)) || Date.parse(leaf.validFrom)>Date.now() || Date.parse(leaf.validTo)<=Date.now())
    throw new Error('Separate valid execution certificate required');
  const credential=new WorkloadIdentityCredential({tenantId:TENANT,clientId,tokenFilePath});
  const token=await credential.getToken(audience+'/.default',{abortSignal:AbortSignal.timeout(15000)});
  if(!token?.token || token.expiresOnTimestamp<=Date.now()) throw new Error('Execution identity token unavailable');
  let session:string|undefined,affinity:string|undefined,protocol='2024-11-05';
  let submitted=false;
  const auth='Bearer '+token.token;
  async function rpc(method:string,params:Obj,timeout:number,notification=false) {
    const rpcId=randomUUID(),body=JSON.stringify({jsonrpc:'2.0',...(notification?{}:{id:rpcId}),method,params});
    const response=await new Promise<{status:number;headers:Record<string,unknown>;body:string}>((resolve,reject)=>{
      const req=request(ENDPOINT,{method:'POST',cert,key,ca,minVersion:'TLSv1.3',rejectUnauthorized:true,
        headers:{'Content-Type':'application/json',Accept:'application/json, text/event-stream','Content-Length':Buffer.byteLength(body),
          Authorization:auth,'MCP-Protocol-Version':protocol,...(session?{'Mcp-Session-Id':session}:{}),...(affinity?{Cookie:affinity}:{})}},res=>{
        let size=0;const parts:Buffer[]=[];
        res.on('data',(chunk:Buffer)=>{size+=chunk.length;if(size>MAX_BYTES){req.destroy(new Error('Bob response too large'));return;}parts.push(chunk);});
        res.on('error',reject);res.on('end',()=>resolve({status:res.statusCode??0,headers:res.headers,body:Buffer.concat(parts).toString('utf8')}));
      });
      const timer=setTimeout(()=>req.destroy(new Error('Bob request timeout')),timeout);
      req.once('close',()=>clearTimeout(timer));req.on('error',reject);req.end(body);
    });
    if(response.status<200||response.status>=300)throw new Error('Bob refused request');
    const sid=response.headers['mcp-session-id'];if(typeof sid==='string'&&/^[A-Za-z0-9_.-]{1,128}$/.test(sid))session=sid;
    const cookies=response.headers['set-cookie'];
    if(Array.isArray(cookies))for(const cookie of cookies){const m=String(cookie).match(/^KORENET_BOB_AFFINITY=[A-Za-z0-9_.%~-]{1,512}(?=;|$)/);if(m)affinity=m[0];}
    if(notification)return {};
    const frames=response.body.includes('data:')?response.body.split('\n').filter(l=>l.startsWith('data:')).map(l=>l.slice(5).trim()):[response.body];
    for(const frame of frames){let x:Obj;try{x=object(JSON.parse(frame));}catch{continue;}
      if(x.jsonrpc==='2.0'&&x.id===rpcId){if(x.error)throw new Error('Bob RPC refused');return object(x.result);}}
    throw new Error('Bob response correlation missing');
  }
  try {
    const init=await rpc('initialize',{protocolVersion:protocol,capabilities:{},clientInfo:{name:'korenet-governed-executor',version:'1.0.0'}},30000);
    if(typeof init.protocolVersion!=='string'||!['2024-11-05','2025-03-26','2025-06-18','2025-11-25'].includes(init.protocolVersion))throw new Error('Unsupported Bob protocol');
    protocol=init.protocolVersion;
    await rpc('notifications/initialized',{},30000,true);
    // Recheck expiry after initialization. Downstream consumes the nonce durably;
    // never retry or classify a transport failure after submission as rejection.
    if(Date.parse(execution.approvalEnvelope.expiresAt)<=Date.now() || !gatewayAccessModes().execute.scopePresent)throw new Error('Approval or delegated identity expired before submission');
    submitted=true;
    const outcome=await rpc('tools/call',{name:'bob_executeGatewayOperations',arguments:{tenantId:TENANT,request:execution}},3750000);
    if(outcome.isError===true||!Array.isArray(outcome.content)||outcome.content.length!==1)throw new Error('Bob outcome unavailable');
    const item=object(outcome.content[0]);
    if(item.type!=='text'||typeof item.text!=='string')throw new Error('Invalid Bob content');
    const payload=object(JSON.parse(item.text));
    if(payload.tenantId!==TENANT||payload.correlationId!==execution.correlationId||!Object.hasOwn(payload,'executorResult'))
      throw new Error('Bob outcome correlation mismatch');
    // Do not promote a generic upstream object to a completed rollout. Preserve
    // the exact digest and correlation for independent executor/audit readback.
    return {status:'RESPONSE_RECEIVED',correlationId:execution.correlationId,runbookId:execution.runbookId,
      outcomeDigest:hash(payload.executorResult),executionAttempted:true,automaticRetry:false,completionVerified:false};
  } catch {
    return {status:submitted?'UNKNOWN':'BLOCKED',correlationId:execution.correlationId,runbookId:execution.runbookId,
      executionAttempted:submitted,automaticRetry:false,completionVerified:false};
  } finally {
    if(session)await new Promise<void>(resolve=>{
      const req=request(ENDPOINT,{method:'DELETE',cert,key,ca,minVersion:'TLSv1.3',rejectUnauthorized:true,
        headers:{'Mcp-Session-Id':session!,'MCP-Protocol-Version':protocol,Authorization:auth,...(affinity?{Cookie:affinity}:{})}},res=>{res.resume();res.on('end',resolve);res.on('error',resolve);});
      const timer=setTimeout(()=>req.destroy(),3000);req.once('close',()=>{clearTimeout(timer);resolve();});req.on('error',()=>resolve());req.end();
    });
  }
}
export async function executeGovernedOperation(input:unknown) {
  if(process.env.KORENET_BOB_EXECUTE_ENABLED!=='true'||process.env.KORENET_EXECUTE_SCOPE_REGISTERED!=='true')throw new Error('Dedicated execution binding not enabled');
  if(!gatewayAccessModes().execute.scopePresent)throw new Error('Delegated execution scope required');
  const policy=JSON.parse((await file('KORENET_BOB_EXECUTE_POLICY_FILE')).toString('utf8'));
  const execution=validateExecutionRequest(input,callerContext.getStore(),policy);
  // No other Bob tool or URL, no forwarded caller bearer, no direct executor.
  return sendToBob(execution);
}
