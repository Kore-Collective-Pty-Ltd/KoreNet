import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js';
const envelope = {
  "version": 1, "algorithm": "RS256", "authorityId": "bryan-maiden", "authorityRole": "sovereign-signer",
  "sourceChannel": "sovereign-quorum-approvals", "runbookId": "RB-GLOBALPIPELINES-ROLLOUT-001",
  "correlationId": "f4d97298-094c-41f3-a991-7e02beb93e49",
  "parametersSha256": "3d7c482bb06c031f7d36bd41eb45b1e9f1eabd91dbe6126f41c473890ec4e76a",
  "nonce": "_T0A8w-0tGRm2GgjpHbGOy6WUB0ovrbW",
  "issuedAt": "2026-11-28T19:18:16.909Z", "expiresAt": "2026-11-28T19:23:16.909Z",
  "signature": "TqqwDQ8XDsFEjwOvbdeT6HtcHKjdmPhARltwjukWtz7CEOl43wIvzayXqtU8GsuPByb6ko44YlL738rmIE0hUhNSCQB8b3fTmTReMz7Vdhv02C/RuaU9JKOXFbSzBw9aB8wyiud1vgrSplqbsLi/N/Qn9B1fxxxkpn9cVKr2W18qeCIYgrdzmTVDKkNB5hKQfgwC4CVJnPKGi6aAagN9Cq1+3u8AmMqNCA4y5JhTPZPb34xFCugngs2ytwSGG6YBsl7u49vcRBtZm2wrUpvWrly5ojUTMX28jk0OvA8Fy+g6tp+xPwsdtclpv4DrIVUkDCmNJs/DuA/cyOk1mXOv5A9KpzPDFi8+skwf5OJO+UGIYMhx+8M4xIs8LYkUwdYFbX17tmbRuhGhySPgdP8k5vULcJttOqCr7ato1ijoXRXZykOwmEQFYUUYH5u8HbW7pRDiA1Ejmz8gC9bQi46sCMAQJeCcjXaqkSioGp0AFVEKQF5Dqducx7rDp2f4tNMq"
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
