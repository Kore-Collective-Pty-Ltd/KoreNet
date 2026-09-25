import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js';
const envelope = {
  version: 1, algorithm: 'RS256', authorityId: 'bryan-maiden', authorityRole: 'owner',
  sourceChannel: 'cli', runbookId: 'RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03',
  correlationId: '5dad3df5-6f70-4608-9404-1eb5fa17cf67',
  parametersSha256: '128a817abc36da3ce2d0481046ab97aaa1501ab1585f8ab25cff20e177e2f345',
  nonce: 'uLGrIM_Jhl5rLqJbwoLJ-8ciVQZpFNYu',
  issuedAt: '2026-09-24T13:56:44.415Z', expiresAt: '2026-09-24T14:01:44.415Z',
  signature: 'HkWIuAqjG/XCKBdmhMF9MipFsaOav7lkXMuWH0YIidpU7RGOx0ARfYqG7I1ImUpfTxK2bInezaqfEcXVlRAjW6yXwVNyyJBnrlIE5XgO3+MxkiWylYCX+WyRxBTq7R/n3EWSC+skpotW4Nf2PXld01UIeQKyjCK1YTbljv0P5/EwAkvdFZfZNm+Nq2Z74MtiXuv5gv7XqXI/61mqdwyfykV1BUvkqS2FK65QfvxLeRAPyyJYuPYsHSLWcsvoosaH2gNrKIp4CUNLpxcOis3BZNBSPyEown+escBJNtVUlQwOlRWTN8ZKqLr7rmfQz6ceWKTIrCxhP2SI2M64/ox8pU3QEpPZYU4KY8d87R7DuPzeemxaHYZ1z5iPjazYNpXxxMMvg1fgrLm6Zr/XFXkDdHwtLVF2UuCEXNc5H52KsWpvqvwXYGuev0bntUAEC9+OvBOmJlSnkCAsZ5CafO3tEHIUjQkWoBX4UJ52Hyy1PyV9kYIg3ol26cUD9BYyn2vV'
};
const params = { container: 'mcp-runbook-executor', deployment: 'mcp-runbook-executor', namespace: 'korenet-copilot', image: 'korenetsacr.azurecr.io/mcp/runbook-executor@sha256:383b0b125c772304c74c61341fa7268ad6bd2ea1a1b4b63adf3aa547b73dd654', dryRun: true };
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
