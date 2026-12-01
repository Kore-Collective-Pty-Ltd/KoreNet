import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js';
async function main() {
  const client = new Client({ name: 'probe-zar5000', version: '0.1.0' });
  const transport = new StreamableHTTPClientTransport(new URL('http://localhost:9094/mcp'));
  await client.connect(transport);
  const res = await client.callTool({ name: 'runbooks_listRegistered', arguments: {} });
  const text = (res.content as any[]).map((c) => c.text ?? '').join('\n');
  const idx = text.indexOf('RB-INVESTEC-FNB-KORE-CHAIN-ZAR5000-001');
  console.log('ZAR5000 live:', idx >= 0);
  if (idx >= 0) console.log(text.slice(Math.max(0, idx - 100), idx + 2000));
  await transport.close();
}
main().catch((e) => { console.error('ERR', e?.message ?? e); process.exit(1); });
