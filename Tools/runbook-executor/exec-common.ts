import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js';
export async function execRunbook(runbookId: string, parameters: any, envelope: any, phrase: string) {
  const client = new Client({ name: 'devin-cli', version: '0.1.0' });
  const transport = new StreamableHTTPClientTransport(new URL('https://mcp-runbook-executor.korenet.cloud/mcp'));
  await client.connect(transport);
  const res = await client.callTool({ name: 'runbooks_execute', arguments: {
    runbookId, parameters, confirmationPhrase: phrase, approvalEnvelope: envelope }});
  console.log(JSON.stringify(res.content, null, 1).slice(0, 5000));
  await transport.close();
}
