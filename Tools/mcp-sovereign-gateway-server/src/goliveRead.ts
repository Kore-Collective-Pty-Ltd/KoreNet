import { createHash } from 'node:crypto';
import { extractMcpRead } from './managementRead.js';
import { z } from 'zod';

const serviceName=z.string().regex(/^[a-z0-9][a-z0-9.-]{0,127}$/);
const names={
  'golive.readiness':'golive.getGoLiveReadiness',
  'golive.deployment_status':'golive.getDeploymentStatus',
  'golive.rollout_health':'golive.getRolloutHealth',
} as const;
type ReadName=keyof typeof names;
const object=z.record(z.unknown());
const count=z.number().int().min(0);
const image=z.string().min(1).max(512).regex(/^[A-Za-z0-9][A-Za-z0-9./:@_-]*$/);
const corr=z.string().uuid();
const source=z.string().regex(/^[A-Za-z0-9._/-]{1,80}$/).optional();
export async function goLiveRead(name:ReadName,args:unknown,correlationId:string,
  call:(tool:string,params:Record<string,unknown>,correlationId:string)=>Promise<unknown>) {
  if(!Object.hasOwn(names,name))throw new Error('Unknown GO LIVE read');
  const parsed=name==='golive.readiness'?z.object({}).strict().parse(args):
    name==='golive.rollout_health'?z.object({service:serviceName}).strict().parse(args):
    z.object({service:serviceName.optional()}).strict().parse(args);
  const raw=object.parse(extractMcpRead(await call(names[name],parsed,correlationId)));
  if(raw.isError===true||raw.error||raw.success===false)throw new Error('GO LIVE read failed');
  const upstreamCorrelation=corr.parse(raw.correlationId);
  const evidence={source:'mcp-golive/'+names[name],upstreamCorrelation,observedAt:new Date().toISOString(),
    digest:createHash('sha256').update(JSON.stringify(raw)).digest('hex'),releaseDecision:'NOT_ASSESSED'};
  if(name==='golive.readiness'){
    const verdict=z.enum(['READY','NOT-READY','UNKNOWN']).parse(raw.verdict);
    const ready=z.boolean().parse(raw.ready);
    if(ready!==(verdict==='READY')||(ready&&(raw.armed!==true||raw.killSwitchArmed!==false)))throw new Error('Inconsistent GO LIVE readiness');
    return {...evidence,ready,verdict,armed:typeof raw.armed==='boolean'?raw.armed:null,killSwitchArmed:typeof raw.killSwitchArmed==='boolean'?raw.killSwitchArmed:null,
      pnrState:typeof raw.pnrState==='string'&&/^[A-Za-z_-]{1,32}$/.test(raw.pnrState)?raw.pnrState:null};
  }
  if(name==='golive.rollout_health'){
    const service=serviceName.parse(raw.service);
    if(service!==(parsed as {service:string}).service)throw new Error('GO LIVE service mismatch');
    const desiredReplicas=count.parse(raw.desiredReplicas),readyReplicas=count.parse(raw.readyReplicas),
      updatedReplicas=count.parse(raw.updatedReplicas),availableReplicas=count.parse(raw.availableReplicas),reported=z.boolean().parse(raw.healthy);
    return {...evidence,service,image:image.parse(raw.image),desiredReplicas,readyReplicas,updatedReplicas,availableReplicas,
      healthy:reported&&desiredReplicas>0&&[readyReplicas,updatedReplicas,availableReplicas].every(n=>n===desiredReplicas),statusSource:source.parse(raw.statusSource)};
  }
  const deployments=z.array(object).max(2000).parse(raw.deployments).map(row=>{
    const service=serviceName.parse(row.service??row.name);
    const healthGate=object.safeParse(row.healthGate);
    return {service,image:image.parse(row.image),desiredReplicas:count.parse(row.desiredReplicas),readyReplicas:count.parse(row.readyReplicas),
      updatedReplicas:count.parse(row.updatedReplicas),availableReplicas:count.parse(row.availableReplicas),
      reportedHealthy:healthGate.success&&healthGate.data.healthy===true};
  });
  const requested=(parsed as {service?:string}).service;
  if(requested&&deployments.some(d=>d.service!==requested))throw new Error('GO LIVE deployment filter mismatch');
  return {...evidence,deployments,statusSource:source.parse(raw.statusSource)};
}

export function goLiveExecutionRequirements() {
  return {classification:'GOVERNED_GO_LIVE_EXECUTION_CONTRACT',readTools:Object.keys(names),
    executionTool:'executor.execute',operationalRunbook:'RB-ARGO-APPSET-MULTICLUSTER-RELEASE-001',
    exactSignedApprovalRequired:true,immutableTargetAndRollbackRequired:true,pnrRequired:true,mqsgaRequired:true,
    fullKorsRunbook:'RB-KORENET-GO-LIVE-PROD-001',fullKorsViaChatGPT:'NOT_PERMITTED_FINANCIAL_AND_LEDGER_PHASES',
    rolloutProposal:'golive.proposeRolloutRunbook',proposalExecutionAuthorization:'SEPARATE_AUTHORIZED_OPERATOR_REQUIRED',
    releaseDecision:'NOT_ASSESSED',executionAttempted:false};
}
export function entraProvisioningRequirements() {
  return {classification:'ADMINISTRATION_HANDOFF_ONLY',tenantId:'c44685be-fd01-4433-a3b6-c46d3e11b82c',
    resourceAppId:'b145aae8-d696-45db-b2f3-edb06cf75c32',delegatedScope:'KoreNet.Execute',
    appRole:'KoreNet.Bob.Execute',definitionTool:'Scripts/provision_gateway_execution_definitions.py',
    required:['independent delegated Entra administrator','verified resource app object ID','reviewed scope and role definitions',
      'specific edge OBO consent','dedicated workload app-role assignment','exact operator grant','separate workload federation and mTLS'],
    currentGrant:'NOT_VERIFIED',selfProvisioning:'PROHIBITED',mutationAttempted:false};
}

// The API catalogue controls generic invocation. A direct tools/list observation
// can advertise the fixed gateway reads without granting a new API invocation route.
export async function withGoLiveDiscovery(catalogue: unknown, correlationId: string,
  list: (signal: AbortSignal) => Promise<unknown>) {
  const data = z.object({ mcpServers: z.array(z.object({ server: z.string() }).passthrough()) })
    .passthrough().parse(catalogue);
  if (data.error || data.success === false || data.isError === true) throw new Error('Gateway catalogue unavailable');
  const apiListed = data.mcpServers.some(entry => entry.server.toLowerCase() === 'golive');
  const info = { apiListed, source: 'golive/tools/list', executionVerified: false,
    localRequirements: 'golive.execution_requirements' };
  try {
    const raw = await list(AbortSignal.timeout(2500));
    const response = z.object({
      jsonrpc: z.literal('2.0'), id: z.literal(correlationId), error: z.never().optional(),
      result: z.object({ tools: z.array(z.object({ name: z.string().min(1) })).max(256),
        isError: z.literal(false).optional(), nextCursor: z.string().optional() }),
    }).parse(raw);
    const listed = response.result.tools.map(t => t.name);
    const reads = Object.entries(names).filter(([, remote]) =>
      listed.filter(name => name === remote).length === 1).map(([local]) => local);
    const complete = reads.length === Object.keys(names).length;
    const mcpServers = apiListed || !complete ? data.mcpServers : [...data.mcpServers, {
      server: 'golive', description: 'GO LIVE via direct gateway reads. API invocation is unregistered.',
      source: 'direct-tools-list', gatewayReads: reads,
    }];
    return { ...data, mcpServers, goLiveDiscovery: { ...info, reads,
      status: complete ? 'READ_TOOLS_LISTED' : 'INCOMPLETE' } };
  } catch {
    // Keep the independently sourced catalogue usable. Never return upstream errors or tool input data.
    return { ...data, goLiveDiscovery: { ...info, reads: [], status: 'UNVERIFIED' } };
  }
}
