import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js';
async function main() {
  const client = new Client({ name: 'probe', version: '0.1.0' });
  const transport = new StreamableHTTPClientTransport(new URL('https://mcp-runbook-executor.korenet.cloud/mcp'));
  await client.connect(transport);
  const res = await client.callTool({ name: 'runbooks_listRegistered', arguments: {} });
  const text = (res.content as any[]).map((c) => c.text ?? '').join('\n');
  const hit = text.includes('RB-FLEET-IMAGE-CONVERGENCE-777-001');
  console.log('fleet convergence runbook registered:', hit);
  const m = text.match(/RB-FLEET-IMAGE-CONVERGENCE-777-001.{0,400}/);
  if (m) console.log(m[0].slice(0,400));
  await transport.close();
}
main().catch((e) => { console.error('ERR', e?.message ?? e); process.exit(1); });
