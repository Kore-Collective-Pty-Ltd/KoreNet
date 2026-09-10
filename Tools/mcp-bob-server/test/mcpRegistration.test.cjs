const {test}=require('node:test');
const assert=require('node:assert/strict');
const path=require('node:path');
const {readFileSync}=require('node:fs');
const {Client}=require('@modelcontextprotocol/sdk/client/index.js');
const {StdioClientTransport}=require('@modelcontextprotocol/sdk/client/stdio.js');

test('Linux runtime packages the case-sensitive suite path and Git dependency',()=>{
  const dockerfile=readFileSync(path.resolve(__dirname,'../Dockerfile'),'utf8');
  const source=readFileSync(path.resolve(__dirname,'../src/index.ts'),'utf8');
  assert.ok(source.includes("path.join(REPO_ROOT, 'Scripts', 'Invoke-KoreNetVerificationSuite.ps1')"));
  assert.ok(dockerfile.includes('RUN mkdir -p /repo/Scripts /repo/receipts'));
  assert.ok(dockerfile.includes('COPY Invoke-KoreNetVerificationSuite.ps1 /repo/Scripts/Invoke-KoreNetVerificationSuite.ps1'));
  assert.match(dockerfile,/apt-get install[^\n]*\bgit\b/);
  assert.ok(dockerfile.includes('RUN npm ci --ignore-scripts'));
  assert.ok(dockerfile.includes('RUN npm ci --omit=dev --ignore-scripts'));
  assert.doesNotMatch(dockerfile,/\bnpm install\b/);
});

test('image workflow stages the canonical suite and runs the regression gate',()=>{
  const workflow=readFileSync(path.resolve(__dirname,'../../../.github/workflows/mcp-bob-build.yml'),'utf8');
  assert.ok(workflow.includes('cp Scripts/Invoke-KoreNetVerificationSuite.ps1 "$context/"'));
  assert.doesNotMatch(workflow,/scripts\/Invoke-KoreNetVerificationSuite\.ps1/);
  assert.ok(workflow.includes('- run: npm test'));
  assert.ok(workflow.includes('REQUESTED_IMAGE_TAG: ${{ github.event.inputs.image_tag }}'));
  assert.ok(workflow.includes('set -euo pipefail\n          context='));
});

test('actual MCP server exposes all operations and enforces tenant schema',async()=>{
  const tenantId='c44685be-fd01-4433-a3b6-c46d3e11b82c';
  const correlationId='23841fca-d342-43d6-ad64-efbc0816bfce';
  const client=new Client({name:'bob-registration-test',version:'1.0.0'});
  const transport=new StdioClientTransport({command:process.execPath,args:[path.resolve(__dirname,'../dist/index.js')],
    env:{...process.env,MCP_HTTP_ENABLED:'false',HEALTH_PORT:'0',KORENET_TENANT_ID:tenantId,BOB_REPO_ROOT:path.resolve(__dirname,'../../..'),BOB_EXECUTOR_CLIENT_CERT_FILE:'',BOB_EXECUTOR_CLIENT_KEY_FILE:'',BOB_EXECUTOR_CA_FILE:'',BOB_EXECUTOR_TOKEN_FILE:''},stderr:'pipe'});
  await client.connect(transport);
  try {
    const tools=await client.listTools();
    for(const name of ['bob_getArgoStatus','bob_prepareArgoChange','bob_prepareFleetPromotion','bob_getOperationsReadiness','bob_executeOperations','bob_auditRepository','bob_auditIngress']){
      assert.ok(tools.tools.some(tool=>tool.name===name),name);
    }
    const args={tenantId,correlationId,change:{action:'SUSPEND',expectedSnapshotSha256:'a'.repeat(64)}};
    const result=await client.callTool({name:'bob_prepareArgoChange',arguments:args});
    assert.notEqual(result.isError,true);
    const payload=JSON.parse(result.content[0].text);
    assert.equal(payload.executed,false);
    assert.equal(payload.parameters.action,'SUSPEND');
    const readiness=await client.callTool({name:'bob_getOperationsReadiness',arguments:{tenantId,correlationId}});
    const readinessPayload=JSON.parse(readiness.content[0].text);
    assert.equal(readinessPayload.ready,false);
    assert.equal(readinessPayload.executionAttempted,false);
    assert.equal(readinessPayload.missingCredentialFileSettings.length,4);
    const rejected=await client.callTool({name:'bob_prepareArgoChange',arguments:{...args,tenantId:'wrong-tenant'}});
    assert.equal(rejected.isError,true);
  }finally{await client.close();}
});