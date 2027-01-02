import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js';
async function main() {
  const client = new Client({ name: 'probe', version: '1.0.0' });
  const transport = new StreamableHTTPClientTransport(new URL('http://localhost:9094/mcp'));
  await client.connect(transport);
  const r = await client.callTool({ name: 'runbooks.listRunbooks', arguments: {} });
  for (const c of (r.content as any[])) if (c.type === 'text') {
    try { console.log(JSON.stringify(JSON.parse(c.text), null, 1)); } catch { console.log(c.text); }
  }
  await transport.close();
}
main().catch((e) => { console.error('ERR', e?.message ?? e); process.exit(1); });
