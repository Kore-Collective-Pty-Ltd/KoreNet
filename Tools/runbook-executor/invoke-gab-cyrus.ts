import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js';
import fs from 'node:fs';

const ENDPOINT = process.env['INVOKE_ENDPOINT'] ?? 'http://localhost:18080/mcp';
const payload = JSON.parse(fs.readFileSync(process.env['PAYLOAD_FILE'] ?? '/tmp/env_payload.json', 'utf8'));

async function main() {
  const client = new Client({ name: 'gab-cyrus-invoker', version: '1.0.0' });
  const transport = new StreamableHTTPClientTransport(new URL(ENDPOINT));
  await client.connect(transport);
  try {
    const result = await client.callTool({ name: 'runbooks_execute', arguments: payload });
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
