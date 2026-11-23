import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js';
import fs from 'node:fs';

const ENDPOINT = process.env['INVOKE_ENDPOINT'] ?? 'http://localhost:9094/mcp';
const RUNBOOK_ID = 'RB-INVESTEC-FNB-KORE-CHAIN-ZAR5000-001';
const CORRELATION_ID = 'f466d88b-b8c6-4228-b253-ca96bb51d76b';

const maker = JSON.parse(fs.readFileSync('envelope-maker-bryan.json', 'utf8'));
const checker = JSON.parse(fs.readFileSync('envelope-checker-devin.json', 'utf8'));
const parameters = JSON.parse(fs.readFileSync('params-zar5000.json', 'utf8'));

async function main() {
  const client = new Client({ name: 'dual-invoker', version: '1.0.0' });
  const transport = new StreamableHTTPClientTransport(new URL(ENDPOINT));
  await client.connect(transport);
  try {
    const result = await client.callTool({
      name: 'runbooks_execute',
      arguments: {
        runbookId: RUNBOOK_ID,
        parameters,
        confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${RUNBOOK_ID}`,
        correlationId: CORRELATION_ID,
        severity: 'CRITICAL',
        approvalEnvelope: maker,
        checkerApprovalEnvelope: checker,
      },
    });
    for (const c of (result.content as any[])) {
      if (c.type === 'text') {
        try { console.log(JSON.stringify(JSON.parse(c.text), null, 2)); }
        catch { console.log(c.text); }
      }
    }
    if (result.isError) process.exit(1);
  } finally {
    await transport.close();
  }
}
main().catch((e) => { console.error('ERR', e?.message ?? e); process.exit(1); });



