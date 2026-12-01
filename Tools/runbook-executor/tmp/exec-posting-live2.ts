import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js';
import fs from 'node:fs';
const params = JSON.parse(fs.readFileSync('tmp/rb-posting-rollout-live2-params.json','utf8'));
const envelope = JSON.parse(fs.readFileSync('tmp/rb-posting-rollout-live2-envelope.json','utf8'));
async function main() {
  const client = new Client({ name: 'devin-cli', version: '0.1.0' });
  const transport = new StreamableHTTPClientTransport(new URL('https://mcp-runbook-executor.korenet.cloud/mcp'));
  await client.connect(transport);
  const res = await client.callTool({ name: 'runbooks_execute', arguments: {
    runbookId: 'RB-POSTING-ROLLOUT-001',
    parameters: params,
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-POSTING-ROLLOUT-001',
    approvalEnvelope: envelope,
    correlationId: '4e8b228f-70fa-43cb-b1e7-af5c0674b323',
    severity: 'HIGH'
  }});
  console.log(JSON.stringify(res.content, null, 1).slice(0, 8000));
  await transport.close();
}
main().catch((e) => { console.error('ERR', e?.message ?? e); process.exit(1); });
