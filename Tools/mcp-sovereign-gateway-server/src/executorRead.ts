import { request } from 'node:https';
import { readFile, stat } from 'node:fs/promises';
import { createPrivateKey, X509Certificate, createHash } from 'node:crypto';
import { randomUUID } from 'node:crypto';
import { WorkloadIdentityCredential } from '@azure/identity';
import { callerContext, type CallerIdentity } from './nodeDeskPassport.js';

// Only the deployed Bob ingress, never direct cluster access or user URLs.
const ENDPOINT = new URL('https://mcp-bob.korenet.cloud/mcp');
const TENANT = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const RUNBOOKS = ['RB-ARGO-RECONCILIATION-CONTROL-001','RB-ARGO-APPSET-MULTICLUSTER-RELEASE-001'] as const;
const MAX_BYTES = 512 * 1024;
const ENTRA_AUDIENCE = (process.env.KORENET_BOB_READ_ENTRA_AUDIENCE ?? 'b145aae8-d696-45db-b2f3-edb06cf75c32').trim();

let tokenCredential: WorkloadIdentityCredential | undefined;
let cachedBearer: { token: string; expiresOnTimestamp: number } | undefined;
async function bearerToken() {
  if (!ENTRA_AUDIENCE) throw new Error('Bob readiness Entra audience binding unavailable');
  if (cachedBearer && cachedBearer.expiresOnTimestamp - Date.now() > 5 * 60 * 1000) return cachedBearer.token;
  const scope = `${ENTRA_AUDIENCE.replace(/\/$/, '')}/.default`;
  tokenCredential ??= new WorkloadIdentityCredential();
  const token = await tokenCredential.getToken(scope);
  if (!token?.token || !token.expiresOnTimestamp) throw new Error('Bob readiness Entra token acquisition failed');
  cachedBearer = { token: token.token, expiresOnTimestamp: token.expiresOnTimestamp };
  return token.token;
}
type Obj = Record<string, unknown>;
function object(value: unknown): Obj {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('Invalid executor response');
  return value as Obj;
}
export function summarizeExecutorReadiness(value: unknown, corrId: string) {
  const data = object(value);
  if (data.tenantId !== TENANT || data.correlationId !== corrId || data.executionAttempted !== false || typeof data.ready !== 'boolean') {
    throw new Error('Executor readiness provenance mismatch');
  }
  const rows = Array.isArray(data.runbooks) ? data.runbooks.map(object) : [];
  const runbooks = RUNBOOKS.map(runbookId => {
    const hits = rows.filter(x => x.runbookId === runbookId);
    return {runbookId, executable: hits.length === 1 && hits[0].executable === true};
  });
  return {classification:'BOB_MTLS_READINESS_RESPONSE', observedAt:new Date().toISOString(),
    correlationId:corrId, transportAndRegistryReady:data.ready === true && runbooks.every(x=>x.executable),
    runbooks, pnrPreflightVerified:false, signedApprovalStillRequired:true, userExecutionEntitlement:'NOT_VERIFIED',
    executionAttempted:false, responseDigest:createHash('sha256').update(JSON.stringify(value)).digest('hex')};
}
// Only a verified delegated request can report OAuth scope presence. Scope
// presence is not resource entitlement, an approval or an execution grant.
export function gatewayAccessModes(caller: CallerIdentity | undefined = callerContext.getStore(), now = Math.floor(Date.now()/1000)) {
  const claims = caller?.verifiedClaims;
  const uuid = (v: unknown) => typeof v === 'string' && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(v);
  const delegated = caller?.authenticationMethod === 'entra-oauth' && claims?.tid === TENANT &&
    uuid(claims.oid) && uuid(claims.azp ?? claims.appid) &&
    typeof claims.exp === 'number' && claims.exp > now &&
    (claims.nbf === undefined || (typeof claims.nbf === 'number' && claims.nbf <= now)) &&
    typeof claims.scp === 'string';
  const scopes = delegated ? (claims!.scp as string).split(/\s+/) : [];
  return {
    delegatedIdentityVerified: Boolean(delegated),
    read: { scope: 'KoreNet.Read', scopePresent: scopes.includes('KoreNet.Read'), resourceEntitlement: 'PER_OPERATION' },
    write: { scope: 'KoreNet.Write', scopePresent: scopes.includes('KoreNet.Write'), resourceEntitlement: 'PER_OPERATION' },
    execute: { proposedScope: 'KoreNet.Execute', scopePresent: scopes.includes('KoreNet.Execute'),
      state: process.env.KORENET_BOB_EXECUTE_ENABLED==='true' && process.env.KORENET_EXECUTE_SCOPE_REGISTERED==='true' ? 'CONFIGURED_NOT_VERIFIED' : 'NOT_ENABLED', resourceEntitlement: 'NOT_VERIFIED', signedApprovalRequired: true,
      dedicatedExecutionBindingRequired: true, pnrPreflightRequired: true,
      readinessCredentialMayExecute: false },
  };
}
export function executorRequirements() {
  return {classification:'PRODUCTION_EXECUTOR_CONTRACT', endpoint:ENDPOINT.origin+ENDPOINT.pathname,
    tenant:TENANT, approvedOperationalRunbooks:RUNBOOKS, accessModes:gatewayAccessModes(),
    required:['verified delegated operator entitlement','approved gateway-owned mTLS credential binding','Bob executable registry receipt','signed approval for exact parameters/correlation/nonce','PNR preflight and independent release gates','authenticated outcome and audit reconciliation'],
    financialExecution:'PROHIBITED_THROUGH_CHATGPT', directChatExecution:process.env.KORENET_BOB_EXECUTE_ENABLED==='true' && process.env.KORENET_EXECUTE_SCOPE_REGISTERED==='true' ? 'CONFIGURED_NOT_VERIFIED' : 'NOT_ENABLED', executionAttempted:false};
}
async function credential(name:string) {
  const file=process.env[name];
  if (!file) throw new Error('Executor readiness credential binding unavailable');
  const info=await stat(file);
  if (!info.isFile() || info.size<1 || info.size>MAX_BYTES) throw new Error('Executor readiness credential binding invalid');
  return readFile(file);
}
export async function liveExecutorReadiness(corrId:string) {
  // Distinct provisioning scope: no borrowing Bob's executor keys or using
  // browser OAuth tokens as client certificates. No fallback to HTTP.
  if (process.env.KORENET_BOB_READ_ENABLED !== 'true') throw new Error('Dedicated Bob readiness binding not enabled');
  const [cert,key,ca]=await Promise.all([
    credential('KORENET_BOB_READ_CERT_FILE'),credential('KORENET_BOB_READ_KEY_FILE'),credential('KORENET_BOB_READ_CA_FILE')
  ]);
  const authorization = `Bearer ${await bearerToken()}`;
  const leaf=new X509Certificate(cert);
  if (!leaf.checkPrivateKey(createPrivateKey(key)) || Date.parse(leaf.validFrom)>Date.now() || Date.parse(leaf.validTo)<=Date.now()) throw new Error('Invalid Bob client certificate');
  let session:string|undefined, affinity:string|undefined, protocolVersion='2024-11-05';
  const deadline=Date.now()+90000;
  async function rpc(method:string,params:Obj,notification=false) {
    const id=randomUUID();
    const body=JSON.stringify({jsonrpc:'2.0',...(notification?{}:{id}),method,params});
    const timeout=deadline-Date.now();
    if(timeout<=0)throw new Error('Bob readiness deadline exceeded');
    const result=await new Promise<{status:number;headers:Record<string,unknown>;body:string}>((resolve,reject)=>{
      const req=request(ENDPOINT,{method:'POST',cert,key,ca,minVersion:'TLSv1.3',rejectUnauthorized:true,
        headers:{'Content-Type':'application/json',Accept:'application/json, text/event-stream','Content-Length':Buffer.byteLength(body),authorization,
          'MCP-Protocol-Version':protocolVersion,...(session?{'Mcp-Session-Id':session}:{}),...(affinity?{Cookie:affinity}:{})}},res=>{
        let size=0;const chunks:Buffer[]=[];
        res.on('data',(chunk:Buffer)=>{size+=chunk.length;if(size>MAX_BYTES){req.destroy(new Error('Bob readiness response exceeds limit'));return;}chunks.push(chunk);});
        res.on('error',reject);
        res.on('end',()=>resolve({status:res.statusCode??0,headers:res.headers,body:Buffer.concat(chunks).toString('utf8')}));
      });
      const timer=setTimeout(()=>req.destroy(new Error('Bob readiness deadline exceeded')),timeout);
      req.once('close',()=>clearTimeout(timer));req.on('error',reject);req.end(body);
    });
    if(result.status<200||result.status>=300)throw new Error('Bob readiness transport refused');
    const sid=result.headers['mcp-session-id'];
    if(typeof sid==='string'&&/^[A-Za-z0-9_.-]{1,128}$/.test(sid))session=sid;
    const cookies=result.headers['set-cookie'];
    if(Array.isArray(cookies))for(const cookie of cookies){const m=String(cookie).match(/^KORENET_BOB_AFFINITY=[A-Za-z0-9_.%~-]{1,512}(?=;|$)/);if(m)affinity=m[0];}
    if(notification)return {};
    const candidates=result.body.includes('data:')?result.body.split('\n').filter(l=>l.startsWith('data:')).map(l=>l.slice(5).trim()):[result.body];
    for(const candidate of candidates){
      let frame:Obj;try{frame=object(JSON.parse(candidate));}catch{continue;}
      if(frame.jsonrpc==='2.0'&&frame.id===id){if(frame.error)throw new Error('Bob readiness RPC refused');return object(frame.result);}
    }
    throw new Error('Bob readiness response correlation missing');
  }
  try {
    const init=await rpc('initialize',{protocolVersion,capabilities:{},clientInfo:{name:'korenet-sovereign-readiness',version:'1.0.0'}});
    if(typeof init.protocolVersion!=='string'||!['2024-11-05','2025-03-26','2025-06-18','2025-11-25'].includes(init.protocolVersion))throw new Error('Unsupported MCP protocol');
    protocolVersion=init.protocolVersion;
    await rpc('notifications/initialized',{},true);
    const response=await rpc('tools/call',{name:'bob_getOperationsReadiness',arguments:{tenantId:TENANT,correlationId:corrId}});
    if(response.isError===true||!Array.isArray(response.content)||response.content.length!==1)throw new Error('Bob readiness tool failed');
    const item=object(response.content[0]);
    if(item.type!=='text'||typeof item.text!=='string')throw new Error('Invalid Bob tool content');
    return summarizeExecutorReadiness(JSON.parse(item.text),corrId);
  } finally {
    // Release only this MCP session. Never submit an execution call or retry.
    if(session)await new Promise<void>(resolve=>{
      const req=request(ENDPOINT,{method:'DELETE',cert,key,ca,minVersion:'TLSv1.3',rejectUnauthorized:true,
        headers:{'Mcp-Session-Id':session!,'MCP-Protocol-Version':protocolVersion,authorization,...(affinity?{Cookie:affinity}:{})}},res=>{res.resume();res.on('end',resolve);res.on('error',()=>resolve());});
      const timer=setTimeout(()=>req.destroy(),3000);req.once('close',()=>{clearTimeout(timer);resolve();});req.on('error',()=>resolve());req.end();
    });
  }
}
