# Native routing control plane

Edit `config/native-settlement/native-routing.json` through Git review. Each installed system has an ID, kind, aliases, adapter binding, scope and enabled flag. Names are case insensitive and spaces, underscores and hyphens are equivalent. A definition by itself permits no combination. A request needs all three enabled components and an exact network, pipeline, engine and mode row in `allowedCombinations`. Empty lists deny all. Wildcards, extra keys, arbitrary adapters and bank aliases are invalid. To add another supported mode, review a separate full row for that mode. Additional systems require a tested adapter in both consumers.

## Agent contract

1. Read `nodedesk.status.nativeRouting` and `GET /api/unified-settlement/native-route?rail=USETTL&settlementMode=unified` in the authorised environment. Compare the revision, definitions and combination. Stop on missing tools, missing required arguments, invalid policy or mismatched revisions.
2. For a native request, `POST /api/unified-settlement/{payment_id}/select-route` accepts a query or JSON selector such as `{"rail":"Unified Settlement","mode":"unified"}`. A handoff is configuration discovery only. It does not verify a payment ID, persist a selected bank route, check funds or authorise submission. Do not continue into bank submit. Use the separately governed Node Desk workflow, retaining the original reference. Explicit selectors on automatic orchestration, ingest and submit are rejected.
3. Supply the returned combination fields and `policyRevision` with the existing amount-bearing crossing fields, after membership, authority and confirmation checks. Use one of `mode` or `settlementMode`. A metadata-only connector cannot initiate a financial crossing. Do not put the policy in the purpose string. The gateway checks the policy at creation and again before match, settlement and registration. A pinned old revision blocks further transitions pending review. Never replay existing crossings.
4. Local registration and ledger settlement do not establish bank submission, credit or availability. No external rail, signing authority, member admission, release switch or passport permission is configured here. The list constrains native Node Desk combinations only. It does not control independent bank APIs, manual ledger operations or wallets.

## Ecosystem ownership

The three shared responsibilities can be applied across ecosystems. The table describes the intended division of responsibility. This change connects only the native Node Desk gateway and Unified Settlement HTTP boundary.

| Ecosystem | KoreID identifies | KoreRouter selects | KoreOrchestrator coordinates |
| --- | --- | --- | --- |
| USETTL | Agent, tenant and paired members | Approved network, pipeline, engine and mode | Reservation, crossing, match, local settlement and reconciliation |
| Bank integration | Mandated institution and authorised operator | Explicit eligible channel and destination | Submission, acknowledgement, posting evidence and exception handling |
| KoreChain | Wallet owner, custodian and signing service | Network, asset and permitted bridge | Signing, broadcast and network finality |
| Treasury and payroll | Treasury owner, delegated maker and checker | Eligible account, currency and payout method | Approval, release, exception handling and reconciliation |

KorePassport supplies verified authority for an operation. A ConfigMap supplies permitted combinations. Each service must check both before any future cross-ecosystem execution. Never infer a new permission from a shared component ID or a route label. Each ecosystem needs a separate scope, its own reviewed combinations and independent evidence requirements. No bank, chain or payroll adapter is enabled by this member-only policy.

Before expanding to Common.Fabric, verify the router accepts and reports the expected revision. The current KoreOrchestrator.UpdateKoreRoutingTablesAsync sends a timestamp and does not inspect HTTP status or read the applied revision. A successful method return alone cannot verify convergence.

## Authority boundary

Use the intersection of a verified principal's mandate and this allowlist. A future KorePassport integration should verify issuer, audience, tenant, subject, expiry, revocation and the operation-specific combination grant against trusted server-side identity. The gateway connector identity alone cannot delegate a user's payment authority. No credentials or identity grants belong in this ConfigMap. The current change preserves existing authentication and confirmation requirements and does not implement a new passport verifier.

## Validation and rollout

Run from repository root with the existing FastAPI dependencies, PyYAML and Node 24.

```sh
python config/native-settlement/render_native_routing.py
python config/native-settlement/render_native_routing.py --check
python -m unittest discover -s tests -p test_native_settlement_policy.py
TEST_NATIVE_TYPESCRIPT=1 node --test Tools/mcp-sovereign-gateway-server/tests/nativePolicy.test.cjs
```

Each bundle contains an immutable, content-addressed ConfigMap in the workload namespace. Review and commit all three projections together. The required environment reference changes the pod template. Use GitOps with compatible images, server dry-run and a canary. Verify the gateway and both FastAPI deployments return the projected revision and reject disallowed modes. Confirm the installed connector actually advertises the amount-bearing fields. Keep native writes paused during version skew. A missing required ConfigMap prevents new pods from starting. Roll back images and bundles together to the previous reviewed revision and retain its ConfigMaps until rollout verification. Do not replay payments during rollback.
