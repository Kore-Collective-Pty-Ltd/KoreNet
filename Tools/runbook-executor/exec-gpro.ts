import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js';
const envelope = {
  "version": 1, "algorithm": "RS256", "authorityId": "bryan-maiden", "authorityRole": "sovereign-signer",
  "sourceChannel": "sovereign-quorum-approvals", "runbookId": "RB-GLOBALPIPELINES-ROLLOUT-001",
  "correlationId": "45d094af-bb4f-41c4-b88f-c2b62b8785e4",
  "parametersSha256": "3d7c482bb06c031f7d36bd41eb45b1e9f1eabd91dbe6126f41c473890ec4e76a",
  "nonce": "z-AFOU62OFH99PPTLQr-eAyZQOzPMpO2",
  "issuedAt": "2026-11-28T10:15:47.059Z", "expiresAt": "2026-11-28T10:20:47.059Z",
  "signature": "C/fbO8nAdFaOu7NYWvOmQpB+j9NiXgMyreBaSbWwrBhbR1RJCCAS53QxjNEiyjYu65zO0DbwvzswSI2auNyemoAntHU7ttFAS6sodELn+UlfiQBIkRDI55qD2Y7v23vBwFKVZG5cGVPPLhhAkJWXhTA7hTN9oUiSFxa69kaysZShG1L61gXTj9yU+eMiGi6q0ATDyXCECzMUAXwj01+eeoJkraBcdCEnjf2B+u5rkZhTKYRREtTN41Uf1vtQ+tPOBSEk1zySejuFzA+xfSXlZFk7zx4f2wrUoklQN7SuQzkhlq3QVLcRDXfI/1BikqRQ5TohNaRdjKzeXWAzghGUQ/HxvdNgHI5TgH3Q0VBc4iZtuRyhpc16LAVobCYQ+iwhBW2VGRrmyOW483yLdrqylZ0ltcdJZyaN9loJBYx9Wlxq5io85QhJxQQNfpRxUKjfCbWFHuTQ57hUmdC0fZW4NbCQAVF8WYuoVjXhydgTiIpP3aPaNWVuolzhgUQtkxmE"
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
  console.log(JSON.stringify(res.content, null, 1).slice(0, 8000));
  await transport.close();
}
main().catch((e) => { console.error('ERR', e?.message ?? e); process.exit(1); });
