import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js';
const envelope = {
  "version": 1, "algorithm": "RS256", "authorityId": "bryan-maiden", "authorityRole": "sovereign-signer",
  "sourceChannel": "sovereign-quorum-approvals", "runbookId": "RB-GLOBALPIPELINES-ROLLOUT-001",
  "correlationId": "ddcfd52a-5be8-4c2f-a0ea-b88265cef9bc",
  "parametersSha256": "029e4df6399f41503126756c8ad08ba664656b4fea9d103890a4c00aa4331b55",
  "nonce": "WD9Ukjwu5UESbB_FWrODk7wDwdKw8r4U",
  "issuedAt": "2026-11-28T19:09:47.474Z", "expiresAt": "2026-11-28T19:14:47.474Z",
  "signature": "CXpTHBi6et+SiLVGeXMdFqFKfa1LkKAncc8bh98EsAOfCOoCBP5zo1v5AABJFNuVv+v20qhtQJC+zvCWsuaZOPO+50Xax/yRKYDfKHDmK9QVdc2y66vKhD9adw9teieW4Vyti257+gyfl3OOxDbuBWsx8GUH8uoTNgX8yOweMZ3Q6r4Ld37/tKT6SNopibgkwV2PxmIkTEVgn1KUOKNf/hCNW8X0ciDfAzOfflAjxi7UW6pHetEBbc6mYqLuT+k5ROFox0anMk67Z05S44oRKCBrJNIsMEiztQ5bx40Q6lqY01BctVZNk93iR5rDT5ToKDoGPeg7qlmSbNODwy1bVJpss9fpeC4/nLAUUApHm+z6svhWUfA1t7QHiERuNbDXsdWSDlHB8RiNV+4cNnbtjAsI/6lPvSZKJ9FyntI9sHYe8I5u6eZSud1C04GTO/tytoDe6c2G28viZ2TfMyBZihNmhD0SW55hvI9ar0V8CHkhNUqHUgomQl5gtIyLFYql"
};
const params = {
  "image": "korenetsacr.azurecr.io/korenet/globalpipelines@sha256:de701a5f5d98dd86744985d83dd1b4eddd1b359add769d51b329526e099a8001",
  "manifestSha256": "0000000000000000000000000000000000000000000000000000000000000000",
  "execute": false,
  "executionIntentObject": {"intent": "probe-manifest-hash"}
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
  }}, undefined, { timeout: 300000, maxTotalTimeout: 300000 });
  console.log(JSON.stringify(res.content, null, 1).slice(0, 8000));
  await transport.close();
}
main().catch((e) => { console.error('ERR', e?.message ?? e); process.exit(1); });
