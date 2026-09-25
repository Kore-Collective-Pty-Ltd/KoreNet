import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js';
async function main() {
  const client = new Client({ name: 'probe', version: '0.1.0' });
  const transport = new StreamableHTTPClientTransport(new URL('https://mcp-runbook-executor.korenet.cloud/mcp'));
  await client.connect(transport);
  const res = await client.callTool({ name: 'runbooks_listRegistered', arguments: {} });
  const text = (res.content as any[]).map((c) => c.text ?? '').join('\n');
  const re = /runbookId.{0,40}(RB-[A-Z0-9-]+).{0,600}?(?:title|disabledForExecution)[^}]*/g;
  const ids = [...text.matchAll(/RB-[A-Z0-9][A-Z0-9-]+/g)].map(m => m[0]);
  const uniq = [...new Set(ids)];
  const interesting = uniq.filter(id => /EXECUTOR|RESTART|HEALTH|DEPLOY-EXEC|ROLLOUT|RELOAD|SELF/i.test(id));
  console.log('total RB ids:', uniq.length);
  console.log('executor/restart-ish:', interesting.join('\n'));
  await transport.close();
}
main().catch((e) => { console.error('ERR', e); process.exit(1); });
