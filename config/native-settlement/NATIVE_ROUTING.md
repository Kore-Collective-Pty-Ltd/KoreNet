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

Use the intersection of a verified principal's mandate and this allowlist. The gateway checks the issuer, audience, tenant, subject, expiry, revocation snapshot and operation-specific combination grant against the verified caller. The gateway connector identity alone cannot delegate a user's payment authority. No credentials or identity grants belong in this ConfigMap. The Node Desk verifier below supplements existing authentication and confirmation requirements.

## Node Desk mandate contract

The gateway is a relying party. It does not issue or self-grant passports. Its shared installation bearer and the fleet connector passport alone cannot authorise a desk write. The Entra principal must have delegated KoreNet.Write, a tenant matching ENTRA_TENANT_ID, object ID, client application ID and current token. No identity, mandate or public key is accepted through a tool argument. Existing confirmation phrases, exposure tiers, reservation requirements and approval controls remain in effect.

Mount the following two independently controlled Secrets in korenet-copilot through approved provisioning. The application must have read-only access. Do not put a private signing key or bearer token into a routing ConfigMap.

| Secret | Key | Meaning |
| --- | --- | --- |
| korenet-nodedesk-passport-trust | issuer.pem | Pinned RSA public key from the approved KorePassport mandate issuer |
| korenet-nodedesk-passport-state | state.json | Trusted synchroniser snapshot containing integer Unix seconds asOf, an array passports of signed compact JWTs and an array revoked of withdrawn passport and mandate IDs |

Refresh the snapshot well before 120 seconds. Missing, stale or future snapshots deny writes. Revocation becomes effective on each replica when it sees the updated snapshot, with a 120-second freshness cutoff. The synchroniser and issuer are external dependencies. Verify both in the target environment before activation. A source status of PRESENT confirms readable inputs only.

The new relying-party profile requires RS256, typ korepassport-nodedesk+jwt, iss korenet/korepassport and aud korenet/node-desk. The approved issuer must bind sub (KoreID), tid, oid and azp (calling client), passportId, jti, ACTIVE status, integer iat/nbf/exp with at most 300 seconds lifetime, allowedRails containing USETTL, MEMBER_LEDGER_ONLY scope and the exact deployed policyRevision. For each requested action, exactly one active mandate must contain a matching grant. Each grant contains:

- operation (full nodedesk tool name), network, pipeline, engine and mode from the allowlist.
- Exact fromBank, toBank and reference. Crossing operations use the original crossing reference. Admission uses the target member ID for both ends and reference. Standalone manual postings use the deterministic posting ID, the same bank at both ends and a separate ledger_post grant.
- Currency in the currency field, a positive decimal integer string maxMinorUnits and legAccounts in ledger-leg order. Nonfinancial grants use null currency, a zero string and an empty account array. Amount limits apply to one instruction. Debit and credit legs are restricted to the source and destination members respectively.

The gate covers usettl_admit, crossing_create, reservation_create, crossing_match, settlement_register, crossing_settle and ledger_post. Reservations require a referenced crossing and exact matching debit account and amount. The single-reservation workflow rejects split debit funding and ambiguous reservations. Manual postings cannot be linked to a crossing to imitate settlement. Legacy unpinned crossings remain available for read-only review. No automatic migration or replay occurs.

## Validation and rollout

Run from repository root with the existing FastAPI dependencies, PyYAML and Node 24.

```sh
python config/native-settlement/render_native_routing.py
python config/native-settlement/render_native_routing.py --check
python -m unittest discover -s tests -p test_native_settlement_policy.py
TEST_NATIVE_TYPESCRIPT=1 node --test Tools/mcp-sovereign-gateway-server/tests/nativePolicy.test.cjs Tools/mcp-sovereign-gateway-server/tests/nodeDeskPassport.test.cjs
```

Each bundle contains an immutable, content-addressed ConfigMap in the workload namespace. Review and commit all three projections together. The required environment reference changes the pod template. Use GitOps with compatible images, server dry-run and a canary. Verify the gateway and both FastAPI deployments return the projected revision and reject disallowed modes. Confirm the installed connector actually advertises the amount-bearing fields. Keep native writes paused during version skew. A missing required ConfigMap prevents new pods from starting. Roll back images and bundles together to the previous reviewed revision and retain its ConfigMaps until rollout verification. Do not replay payments during rollback.

## Registry packaging

From Tools/mcp-sovereign-gateway-server run `npm run build` in a clean repository checkout (or `node scripts/stageUsettl.cjs` before a container-only build). Build the container with that directory as its context. The image requires the staged registry under dist/usettl. CI compares the staged files byte-for-byte with config/usettl and checks the member sets against the envelopes. A missing stage must fail the build. Local registry presence is separate from bank connectivity, production admission and entitlement evidence. Review any membership differences with the live estate before rollout.
