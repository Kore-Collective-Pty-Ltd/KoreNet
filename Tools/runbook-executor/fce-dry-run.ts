import { execRunbook } from './exec-common';
const envelope = {
  version: 1, algorithm: 'RS256', authorityId: 'bryan-maiden', authorityRole: 'sovereign-signer',
  sourceChannel: 'sovereign-quorum-approvals', runbookId: 'RB-FLEET-IMAGE-CONVERGENCE-ENABLE-001',
  correlationId: 'ab8469ec-a4dd-412a-aa7f-525423776d14',
  parametersSha256: '8814bddb96dbd0e6e34ab78bd33f3ffdfebe9de5078b42093d76c144443bbfc9',
  nonce: 'Fs2A9G-SQQarhMaFo6dWWszeGqlbpFcG',
  issuedAt: '2026-09-24T14:30:46.116Z', expiresAt: '2026-09-24T14:35:46.116Z',
  signature: 'qqq0YVJk20cEh3pEdimz5kMHv/ua5Qnh9Gk8VE+M3GS0AelqtsMGiwztjYf/qtOLV4HTUMhODzdVbu5WZzakNF99wpMHJkMFxbWgtISGvDWYNLZFVjXIzFoitnIj1qB29xntmHCT+hWjSBhWoN2pAiv4zjOuOuSGwy3iPl4KYsSEP7L5jOmz5Vkr/Fqm+iNS6z5lHK64zTca34XkD+CVkB09JTpsCG6qWMQ8F2w4s1f2bUylTpLb/LELRf8FWXl0IbgpnFJO461hbo09v+HAM9oadi7r4W4qrD6ltPiyMmWER7QT9VJhN5xN+8ngnZ9ojOivf/fqYQ+4CKlPiL2FoamG+52dah8s1BORmwnmXvGRTnTJLtaAiB5+tzocecQVYuKh7/iFURbqwRaJ4yisobgXM9NAV8CqHiUuiszhjEaXAr5wT2TDIFUMVZlIkIzPfkl8i+f1hTknkl6D8aVcVJWnrUtRVsOPdJ0218gs1+nAE8AJTlJhPJEJ6jui3BpB'
};
execRunbook('RB-FLEET-IMAGE-CONVERGENCE-ENABLE-001',
  { image: 'korenetsacr.azurecr.io/mcp/runbook-executor@sha256:c3f88fedce4741b8ff29f0bd48eca020e79ccc8abbbe8340bf0e6f02aa6ac81e',
    expectedDeploymentUid: 'c2705960-18cc-400a-bf96-2c920b5c08dc', expectedResourceVersion: '1270562950',
    execute: false,
    executionIntentObject: { runbookId: 'RB-FLEET-IMAGE-CONVERGENCE-ENABLE-001', requestedAction: 'ENABLE_FLEET_IMAGE_CONVERGENCE_RUNBOOK', movesMoney: false } },
  envelope, 'CONFIRM RUNBOOK EXECUTION: RB-FLEET-IMAGE-CONVERGENCE-ENABLE-001')
  .catch(e => { console.error('ERR', e?.message ?? e); process.exit(1); });
