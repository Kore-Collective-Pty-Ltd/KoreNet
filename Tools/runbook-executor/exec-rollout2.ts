import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js';
const envelope = {
  version: 1, algorithm: 'RS256', authorityId: 'bryan-maiden', authorityRole: 'sovereign-signer',
  sourceChannel: 'sovereign-quorum-approvals', runbookId: 'RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03',
  correlationId: 'ea0cbf49-4c30-4580-be9d-7e9bf41b8d4b',
  parametersSha256: '128a817abc36da3ce2d0481046ab97aaa1501ab1585f8ab25cff20e177e2f345',
  nonce: 'GsKNOLB1Wc1WSH_7--LsMm65MjqhYo3G',
  issuedAt: '2026-09-24T13:58:05.677Z', expiresAt: '2026-09-24T14:03:05.677Z',
  signature: 'MDpS3wOw6z00T9G056sLmV7k2GHlsum2Bn35ZR2GzCG0lhnFFYeZbDFB0sO/xKGU7J4E6u1rElH4KJ4eGodLAXh/jt4f2U0Vi2C/hKT/yAN4UlJ99EiCPQvIepxqUgslIokKN4J1TQrJzR03SNZV6lWN504tNrQTT9tP8z9ooEcBLyF/lHhOwhOJyfAU4JMApnF1ARW3toimfG8P8PTV06A3Pc/qtFL30TRRtLQGyFWP+afm0yodw4eNdzawPbfZmgVMhNa0jrbSJVU79RJo0aQk9u+Jq1UdgxuTuGFGIks1vArmaDqp8ctttb1/HTEf1xyG8Bj4+ENUFDR43c+HQPWSCmlRrRiH/m9rqsezbcuCU09qGqEsOTKWudW+xEB0G+V+H+0avGDxTGI0TDW5K6tY6SR7IcV0OctyepkID+hNOtKbXfWJtyWUbausnLpGuS+1GZOR3FCu7WxySiXsdlxlmX0OPW200tBdLnzSaAtRpz45rq2HTonBobrDbXCN'
};
const params = { container: 'mcp-runbook-executor', deployment: 'mcp-runbook-executor', namespace: 'korenet-copilot', image: 'korenetsacr.azurecr.io/mcp/runbook-executor@sha256:383b0b125c772304c74c61341fa7268ad6bd2ea1a1b4b63adf3aa547b73dd654', dryRun: true };
async function main() {
  const client = new Client({ name: 'devin-cli', version: '0.1.0' });
  const transport = new StreamableHTTPClientTransport(new URL('https://mcp-runbook-executor.korenet.cloud/mcp'));
  await client.connect(transport);
  const res = await client.callTool({ name: 'runbooks_execute', arguments: {
    runbookId: 'RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03',
    parameters: params,
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03',
    approvalEnvelope: envelope
  }});
  console.log(JSON.stringify(res.content, null, 1).slice(0, 6000));
  await transport.close();
}
main().catch((e) => { console.error('ERR', e?.message ?? e); process.exit(1); });
