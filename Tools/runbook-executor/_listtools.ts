import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js';
const port = process.env['P'] ?? '9094';
async function main() {
  const client = new Client({ name: 'probe', version: '1.0.0' });
  const transport = new StreamableHTTPClientTransport(new URL(`http://localhost:${port}/mcp`));
  await client.connect(transport);
  const tools = await client.listTools();
  console.log(port, JSON.stringify(tools.tools.map((t: any) => t.name)));
  await transport.close();
}
main().catch((e) => { console.error(port, 'ERR', e?.message ?? e); process.exit(1); });
