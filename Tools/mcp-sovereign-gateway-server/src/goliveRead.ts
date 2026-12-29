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
