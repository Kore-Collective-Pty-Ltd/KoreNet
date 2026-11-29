import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js';
const envelope = {
  "version": 1, "algorithm": "RS256", "authorityId": "bryan-maiden", "authorityRole": "sovereign-signer",
  "sourceChannel": "sovereign-quorum-approvals", "runbookId": "RB-GLOBALPIPELINES-IMAGE-BUILD-001",
  "correlationId": "85438637-2a7f-4914-8d9b-3ce40e14f66e",
  "parametersSha256": "e70e63b74582226c6ab5aa1e6344a8281984bfd7db6e855c211c1a5740253a1c",
  "nonce": "bpp4-1YzLmnd73KiTtrOO1YNWU7-7t9C",
  "issuedAt": "2026-11-28T08:05:35.286Z", "expiresAt": "2026-11-28T08:10:35.286Z",
  "signature": "Rjo6LESPnhYntw44CB9hWvmrVAvMsvVT5p9kHLCmiQuAfnXxBG+XlDyqAw7WExPuDZBM+t8xeov6lWzIx5ND6P2Yb5pb7xmLh2GnMifaKmZguOc3mQitex/KU3vi82pb3quRHk4Idf2G9rVSDPeE5H0s7Vu9rp5Xj0GErX5mgbaTqxiVx/P6YVo2T2CID19KfZwsx1j8bcDMhnd3nsij3z8QyDJ4ccdlfohe5FghaotTnpHVHTv7HhqD0NhVUsvXl7YA5Ms6HATc1Gg9AqBzciO9dBDYLyJYwKV4Zux0Z+J+GseXUCLompGGzpYW36Bb+1xsQISwNN11cNJHkDKiHnMtRx/sz/KG5g1TWw2BH9x4Zs8pFqw6fs8/6LHlAqW5HrLCUZrOipQB4AxFAijEnME3LM4bN4sAaSNDDFbZB6ZSXDCxT64N6IHWlxqWiIJW/LGo6v5PnG2xhwKxH75bfGFkMwYZTT474+b/4w2De21qYYfVdacCHnsTqzU5k2G7"
};
const params = {
  "sourceSha": "39792cb7585dee8a9af19e18778a524062b34005",
  "execute": true,
  "timeoutSeconds": 3600,
  "executionIntentObject": {
    "intent": "build-globalpipelines-image",
    "reason": "ship ARMED_GATED money domain (treasury_vault_payroll dispatch intents) merged via wave-26 + PR 8675",
    "authorizedBy": "bryan-maiden",
    "channels": ["main"]
  }
};
async function main() {
  const client = new Client({ name: 'devin-cli', version: '0.1.0' });
  const transport = new StreamableHTTPClientTransport(new URL('http://localhost:8080/mcp'));
  await client.connect(transport);
  const res = await client.callTool({ name: 'runbooks_execute', arguments: {
    runbookId: 'RB-GLOBALPIPELINES-IMAGE-BUILD-001',
    parameters: params,
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-GLOBALPIPELINES-IMAGE-BUILD-001',
    approvalEnvelope: envelope
  }});
  console.log(JSON.stringify(res.content, null, 1).slice(0, 8000));
  await transport.close();
}
main().catch((e) => { console.error('ERR', e?.message ?? e); process.exit(1); });
