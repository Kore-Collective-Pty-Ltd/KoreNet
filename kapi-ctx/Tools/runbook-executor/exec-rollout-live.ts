import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js';
const envelope = {
  version: 1, algorithm: 'RS256', authorityId: 'bryan-maiden', authorityRole: 'sovereign-signer',
  sourceChannel: 'sovereign-quorum-approvals', runbookId: 'RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03',
  correlationId: '97b04418-2ace-44bc-af2a-bcda7fef6bbe',
  parametersSha256: '123f817d093c461ff2c8a6a25cb6d4b84ce720da5fa635c578c512fdde16e12b',
  nonce: 'wS-9FbMqk8YYhfMEC5Ts5ML5iixN26Ka',
  issuedAt: '2026-09-24T13:58:52.497Z', expiresAt: '2026-09-24T14:03:52.497Z',
  signature: 'lwcIZwXH5ikbZoPUlDPU5NG2CjybfI+HXRLbm1YDga4xqomUWef1HzKPyOukz89i0RCNYqfDsvHGKuqpt9t55587RxyqVqlHhXINOanmEyBpzzvFUO7CxvQZwPE6KH7kAsegi+zUhN7KnTGW0+ioiAblyNt2/SSoO9jz2tOUxh0N2zq9rTqELP4bMzjgcxwKaCPJ8g7Fes2A1CtmOrZdfitbD5jNe1dCgbCUifqj4GCDUWA+/NC6p74+NYCtb3ovFJGN6lj/WEZivEFRGVQtn4IcimAC4YsTQOn+lAjEh+8RqUSizDC3yCFopjwYabnVRp6N873dEbvtmfPjsBo90gM4cW/qkYRrkY98RVJ/8WIGv3yJSJuK14+tnb/I+vc0JwH4aVZpv7rVwSpDKTi2JCWKeAjnQeGc6pLWlR5Gb0ujrhiNwh5hYrTfhyf4yV6sL8J2ejDWtY5gjT+7vuhXzOVZp4hvQkEl3nNjWF25hMP7Bg8pr+q/gpQnNlCUjw6Z'
};
const params = { container: 'mcp-runbook-executor', deployment: 'mcp-runbook-executor', namespace: 'korenet-copilot', image: 'korenetsacr.azurecr.io/mcp/runbook-executor@sha256:383b0b125c772304c74c61341fa7268ad6bd2ea1a1b4b63adf3aa547b73dd654', dryRun: false };
async function main() {
  const client = new Client({ name: 'devin-cli', version: '0.1.0' });
  const transport = new StreamableHTTPClientTransport(new URL('https://mcp-runbook-executor.korenet.cloud/mcp'));
  await client.connect(transport);
  const res = await client.callTool({ name: 'runbooks_execute', arguments: {
    runbookId: 'RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03',
    parameters: params,
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03',
    approvalEnvelope: envelope
  }});
  console.log(JSON.stringify(res.content, null, 1).slice(0, 6000));
  await transport.close();
}
main().catch((e) => { console.error('ERR', e?.message ?? e); process.exit(1); });
