import { execRunbook } from './exec-common';
const envelope = {
  version: 1, algorithm: 'RS256', authorityId: 'bryan-maiden', authorityRole: 'sovereign-signer',
  sourceChannel: 'sovereign-quorum-approvals', runbookId: 'RB-FLEET-IMAGE-CONVERGENCE-ENABLE-001',
  correlationId: '11051a6c-67f3-449c-add3-7f8c7632168c',
  parametersSha256: 'ded91b61b2fe98ee48ca86219c24f0f9aae34c41152f531e277180879626d407',
  nonce: 'Rs1ZPLB-4n21TZ2fUfV0yeyK22jrayDV',
  issuedAt: '2026-09-24T14:33:42.159Z', expiresAt: '2026-09-24T14:38:42.159Z',
  signature: 'AuWULCoUNRt+BTd/q4kyAsmqEljudMiSG4VROaFMkLkJoQ+T91tP/ogU71eyRe5ngmM2utmCZLdyJYzNHwkJ8ZxYP0eFI5qmbvAAgMwq1wLSSuHJrclNStfS9XcQoupZNbtAP4mSR8Gf6HAJKcMxSioW+Ja1TpSw4hIi44/PzOfFRCJiMuF9r1YNyBNutdpPrAJjeWJh2zC+ypDSqO9Pa1EdddqQyZPdHhO4UFzVsVkfNFxWvcUJF3WkC1hGy9N61shO6aeD1DIUKTcb2be4S0M8JE6yOwYGvGjjrk7UBEBklrH/mmrtgberWMcLZnwl8+uSncek6vaUzdof3XXT3O+RKFr+7Q6CLQuSLxlmGTKG0bG4SXnqi/W5fKK7zJ/R4ADU4xMr9kbY6VkUfmfv2VbuQRJOPlNyUhvB9jUXGZJ8mKIo7ouSfeWBbiyDtHaZM4FIHo5UF68OWAJswdtPzd1Jz2GWCp9hCjbqqrJSVsVWPWVavNNE99OlRWQawNOu'
};
execRunbook('RB-FLEET-IMAGE-CONVERGENCE-ENABLE-001',
  { image: 'korenetsacr.azurecr.io/mcp/runbook-executor@sha256:c3f88fedce4741b8ff29f0bd48eca020e79ccc8abbbe8340bf0e6f02aa6ac81e',
    expectedDeploymentUid: 'c2705960-18cc-400a-bf96-2c920b5c08dc', expectedResourceVersion: '1270568106',
    execute: true,
    executionIntentObject: { runbookId: 'RB-FLEET-IMAGE-CONVERGENCE-ENABLE-001', requestedAction: 'ENABLE_FLEET_IMAGE_CONVERGENCE_RUNBOOK', movesMoney: false } },
  envelope, 'CONFIRM RUNBOOK EXECUTION: RB-FLEET-IMAGE-CONVERGENCE-ENABLE-001')
  .catch(e => { console.error('ERR', e?.message ?? e); process.exit(1); });
