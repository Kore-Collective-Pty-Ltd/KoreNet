import { execRunbook } from './exec-common';
const envelope = {
  version: 1, algorithm: 'RS256', authorityId: 'bryan-maiden', authorityRole: 'sovereign-signer',
  sourceChannel: 'sovereign-quorum-approvals', runbookId: 'RB-FLEET-IMAGE-CONVERGENCE-ENABLE-001',
  correlationId: '2ade3626-a196-4fc1-ba5a-9f2f3ed1d148',
  parametersSha256: '428d523cf027dae1ffd33071c370ecdda83bce129026d021e6c9b89223412b6d',
  nonce: 'JWjntTNfccxs4qT9Fu4SCYBr5pnRHPI-',
  issuedAt: '2026-09-24T14:32:55.456Z', expiresAt: '2026-09-24T14:37:55.456Z',
  signature: 'X+NNTqjBwg8dOxe7HNaD1h7tQWLiiRlOaDV/zr6AkGDDBkiCCWxxNAt1aKSVQVE+KUbbRywN7FGK0/kHHxDq6xcktYHgK5msCdG7mAZYPaYSChAa6T+3NbwIdvN546SmGXBtykKm3DIeADLRK7MVbUlz4Zgvo8F7CP729aYcE6LUDDkokH/Yv2+dzDwFNXt/5qxJwrgt9jZ2+b/zzUVa61s0ytkPQEejn2Kw8SP07LSZhcR6pgSm7F8qK2ISQh2vMcZLdRBJTjgKV05wSo2Jn2Z7K+fNzrTiqfUVBS5nzzgMDYAy4cmmX7tyUYU9I5nS4YvSshAV6lrXOo957bzJFmoGA5eWNyVIOkkFNLj3XPlfAkW7pUv9DRxh8c8VDsMhVRaDwxPOdFPdiBwjxsSgvR+Gwqe32HR69vY02WDzu7n5MiIWKalMh45P4XJGO6rj4mjCNLwwouPPVhDezsnQ6lBamTgtDUS2re6SFFSI7bGDDRTf83sCyTsqR2e/9ZhP'
};
execRunbook('RB-FLEET-IMAGE-CONVERGENCE-ENABLE-001',
  { image: 'korenetsacr.azurecr.io/mcp/runbook-executor@sha256:c3f88fedce4741b8ff29f0bd48eca020e79ccc8abbbe8340bf0e6f02aa6ac81e',
    expectedDeploymentUid: 'c2705960-18cc-400a-bf96-2c920b5c08dc', expectedResourceVersion: '1270568106',
    execute: false,
    executionIntentObject: { runbookId: 'RB-FLEET-IMAGE-CONVERGENCE-ENABLE-001', requestedAction: 'ENABLE_FLEET_IMAGE_CONVERGENCE_RUNBOOK', movesMoney: false } },
  envelope, 'CONFIRM RUNBOOK EXECUTION: RB-FLEET-IMAGE-CONVERGENCE-ENABLE-001')
  .catch(e => { console.error('ERR', e?.message ?? e); process.exit(1); });
