import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js';
const envelope = {
  "version": 1, "algorithm": "RS256", "authorityId": "bryan-maiden", "authorityRole": "sovereign-signer",
  "sourceChannel": "sovereign-quorum-approvals", "runbookId": "RB-GLOBALPIPELINES-ROLLOUT-001",
  "correlationId": "1d67c7ce-b3ff-4b89-a269-44fe5163d356",
  "parametersSha256": "3d7c482bb06c031f7d36bd41eb45b1e9f1eabd91dbe6126f41c473890ec4e76a",
  "nonce": "PQXqgWNZka-_bdpRSMDSNWgHvQ85ujq9",
  "issuedAt": "2026-11-28T19:13:51.252Z", "expiresAt": "2026-11-28T19:18:51.252Z",
  "signature": "iDHIz4T3x6SFnxFBZ4Mk1AmD0+hW12ESufIxreu7NXBOLwX5yxkMlbpK2jNQ62DbgUh3HdmcrIk0O7MzQmujMp639/VCnPqv2fLIKcqdZ+wTUKiu+VEL4gkOtdBX+CkA6O3oweo1QJU+s8tp62IeumiLD29pKBhWHa2JxdfF6BtfHG8qCO7/xQ+qbzZKjMwukOk1pmeQLWsN64LS993AswGMSGMQ7IXNOGU8FX0Qr785cqSVb2oSyzln2HZ1h10bRnfRSz3d+LrByJwQiDpSaXu6GhzSmIxQLhGdK01Uf+RxcI0iLFUV9qPSgpuMnWzO9QRcNLIZdwv1Se/zq8a10KUQvH1ag0mMXHALV88txPT1MQpU2J97JwujK/ub8VFYJWYOpX+d0/A7tUjGVx8SslJhTX5wAdrhDz3204uggcCCqHoku+883rg3lEY2tBaTOkiteorHzy8dblFKqtxvbsm6PKy9VyGIjW4WT89C5hORq938oHPT7BLCGbMp8VtS"
};
const params = {
  "image": "korenetsacr.azurecr.io/korenet/globalpipelines@sha256:de701a5f5d98dd86744985d83dd1b4eddd1b359add769d51b329526e099a8001",
  "manifestSha256": "36876c6c8e53f979062a49da298d99d2d4b774452da72bb8e98566ece16147f8",
  "execute": true,
  "executionIntentObject": {
    "intent": "deploy-globalpipelines-armed-money-domain",
    "reason": "ship ARMED_GATED treasury_vault_payroll dispatch intents (wave-26 + PR 8675)",
    "authorizedBy": "bryan-maiden",
    "imageBuildRun": 46124236305
  }
};
async function main() {
  const client = new Client({ name: 'devin-cli', version: '0.1.0' });
  const transport = new StreamableHTTPClientTransport(new URL('http://localhost:8080/mcp'));
  await client.connect(transport);
  const res = await client.callTool({ name: 'runbooks_execute', arguments: {
    runbookId: 'RB-GLOBALPIPELINES-ROLLOUT-001',
    parameters: params,
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-GLOBALPIPELINES-ROLLOUT-001',
    approvalEnvelope: envelope
  }}, undefined, { timeout: 600000, maxTotalTimeout: 600000 });
  console.log(JSON.stringify(res.content, null, 1).slice(0, 10000));
  await transport.close();
}
main().catch((e) => { console.error('ERR', e?.message ?? e); process.exit(1); });
