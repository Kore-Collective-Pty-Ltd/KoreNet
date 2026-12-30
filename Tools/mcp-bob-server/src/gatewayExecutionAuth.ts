import { AsyncLocalStorage } from 'node:async_hooks';
export const gatewayExecutionContext = new AsyncLocalStorage<{allowed:boolean; gatewayPrincipal:boolean}>();

// Only the separately provisioned gateway workload service principal may call
// the new gateway-specific executor. The readiness identity cannot qualify.
// Existing non-gateway Bob operations retain their existing authorization.
const guid=(v:unknown)=>typeof v==='string'&&/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(v);
export function gatewayExecutionCaller(claims:unknown,env:NodeJS.ProcessEnv=process.env,now=Math.floor(Date.now()/1000)):boolean {
  if(env.ENTRA_TENANT_ID!=='c44685be-fd01-4433-a3b6-c46d3e11b82c'||env.BOB_GATEWAY_EXECUTION_ENABLED!=='true'||!guid(env.BOB_GATEWAY_EXECUTION_CLIENT_ID)||
     !guid(env.BOB_GATEWAY_EXECUTION_PRINCIPAL_OID) || !claims || typeof claims!=='object' || Array.isArray(claims))return false;
  const c=claims as Record<string,unknown>;
  return (c.azp??c.appid)===env.BOB_GATEWAY_EXECUTION_CLIENT_ID &&
    c.oid===env.BOB_GATEWAY_EXECUTION_PRINCIPAL_OID &&
    typeof c.exp==='number'&&c.exp>now &&
    (c.nbf===undefined||(typeof c.nbf==='number'&&c.nbf<=now)) &&
    c.scp===undefined && Array.isArray(c.roles)&&c.roles.includes('KoreNet.Bob.Execute');
}

export function isGatewayExecutionPrincipal(claims:unknown,env:NodeJS.ProcessEnv=process.env):boolean {
  if(!guid(env.BOB_GATEWAY_EXECUTION_CLIENT_ID)||!claims||typeof claims!=='object'||Array.isArray(claims))return false;
  const c=claims as Record<string,unknown>;
  return (c.azp??c.appid)===env.BOB_GATEWAY_EXECUTION_CLIENT_ID;
}

export function gatewayExecutionHttpAllowed(body:unknown,allowed:boolean,gatewayPrincipal:boolean):boolean {
  if(Array.isArray(body))return body.every(x=>gatewayExecutionHttpAllowed(x,allowed,gatewayPrincipal));
  if(!body||typeof body!=='object')return true;
  const frame=body as Record<string,unknown>;
  if(frame.method!=='tools/call'||!frame.params||typeof frame.params!=='object')return true;
  const name=(frame.params as Record<string,unknown>).name;
  if(name==='bob_executeGatewayOperations')return allowed;
  if(name==='bob_executeOperations'&&gatewayPrincipal)return false;
  return true;
}
