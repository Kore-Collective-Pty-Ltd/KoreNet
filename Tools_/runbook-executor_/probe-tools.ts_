import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js';
async function main() {
  const client = new Client({ name: 'probe-tools', version: '0.1.0' });
  const transport = new StreamableHTTPClientTransport(new URL('http://localhost:9094/mcp'));
  await client.connect(transport);
  const tools = await client.listTools();
  for (const t of tools.tools) console.log(t.name, '::', (t.description ?? '').slice(0, 140));
  await transport.close();
}
main().catch((e) => { console.error('ERR', e?.message ?? e); process.exit(1); });
