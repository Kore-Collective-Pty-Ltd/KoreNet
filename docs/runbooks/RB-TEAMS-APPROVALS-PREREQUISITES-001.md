# RB-TEAMS-APPROVALS-PREREQUISITES-001

Status: GOVERNANCE REVIEW - INERT, UNREGISTERED, NON-EXECUTABLE

This specification defines the prerequisites for KoreNet Teams approvals,
three-of-seven board decisions, Bryan sovereign signatures, and governed writes
to `docs.korenet.cloud`. It binds no dispatcher and performs no tenant or cluster
mutation.

## Verified Scope

- Tenant: `c44685be-fd01-4433-a3b6-c46d3e11b82c`
- Power Automate environment: `KoreNet Docs`
  (`f16984d2-2c06-e037-a29f-c9e0189c314a`)
- Observed environment state: zero flows; Standard Approvals, Microsoft Teams,
  and SharePoint verified `Connected` on 2026-08-02
- SharePoint site: `https://4one7.sharepoint.com/sites/Docs`
  (`https://docs.korenet.cloud`)
- FastAPI identity client ID: `b167a4b0-268b-4c57-bdd2-12f626a16cb0`
- Required SharePoint posture: Microsoft Graph `Sites.Selected`, then `write`
  permission only on the verified Docs site
- Board threshold: three approvals from seven distinct verified Entra identities
- Sovereign signature recipient: Bryan Maiden only
- Signature types: `HMAC` for integrity/authentication and `ES` for the human
  electronic-signature path

## Human-Only Connection Setup

*(mandatory: OAuth/MFA credential custody — connection creation requires
interactive human authentication; tokens, passwords and MFA codes must never
enter chat or agent paths; role: authorized connection owner; resume
automation: none — interactive consent is the control.)*

An authorized human connection owner must create and authenticate these
connections directly in the `KoreNet Docs` Power Automate environment:

1. Microsoft Teams
2. Approvals
3. SharePoint

Credentials, tokens, passwords, and MFA codes must never be entered into chat,
runbook parameters, source files, logs, or generated evidence. Connection IDs
may be recorded only after Microsoft reports the connections as healthy.

## Board Roster

| Member | UPN | Entra object ID |
|---|---|---|
| Millicent Bozeman | `millicent@korenet.cloud` | `933009a9-bfb6-4fc2-9d99-dacb7e8d0128` |
| Brett Riley | `brett.riley@korenet.cloud` | `c4ad84b3-7524-413c-a0b6-feb814e3b40c` |
| Bryan Maiden | `bryan@korenet.cloud` | `b4847d85-c1dd-47b0-8dd3-926d0b1b2038` |
| Guy Vandal | `guy@korenet.cloud` | `69b0f065-3a97-4fe7-b644-bbfbe25d466e` |
| Zaheer Sheikh | `zaheer@korenet.cloud` | `b612bcc7-33af-45ed-b3c0-3a636d7ef2a6` |
| Buddy Ford | `buddyf@korenet.cloud` | `9ee1fc79-8493-4c43-b5f8-2098a8aa0014` |
| Francis Hendrika Van Heerden | `francis.hendrika.can.heerden@korenet.cloud` | `8c1855dd-f895-4431-8e71-b25db4873c26` |

All seven accounts were observed enabled on 2026-08-02. The quorum API must
independently count unique responses from these exact IDs. Display-name matches,
guests, aliases, duplicates, and caller-supplied substitutes do not count.

Brett and Francis are board/witness participants; they are not enrolled as
sovereign signers. The sovereign-signature tool routes only to Bryan's verified identity.

## Required Flows and Key Vault Objects

| Operation | Key Vault object |
|---|---|
| Single Teams approval | `KORENET-POWER-AUTOMATE-APPROVAL-FLOW-URL` |
| Three-of-seven board quorum | `KORENET-POWER-AUTOMATE-BOARD-QUORUM-FLOW-URL` |
| Bryan sovereign signature | `KORENET-POWER-AUTOMATE-SOVEREIGN-SIGNATURE-FLOW-URL` |
| Fixed board roster JSON | `KORENET-BOARD-APPROVERS-JSON` |
| Bryan signer object ID | `KORENET-SOVEREIGN-SIGNER-ID` |

Flow URLs are secrets because trigger URLs can carry authorization material.
They must be written directly to Key Vault and must never be printed. The board
roster and signer ID are configuration records but remain Key Vault-managed so
runtime callers cannot replace them.

## Required Flow Contracts

Every flow must:

- accept and return `correlationId`;
- reject malformed or missing identity data;
- use the server-provided fixed recipient/roster, never a caller-selected
  substitute;
- return an `approvalEnvelope` bound to the request correlation and evidence
  hash;
- preserve approver identity, outcome, comments, and timestamp;
- expose no secret, token, connection ID, or callback authorization material;
- perform no payment, settlement, bank instruction, ledger mutation, arming, or
  runbook execution;
- fail closed and route errors to `korenet-infrastructure-errors` with Teams
  notification.

## Blocking Async Contract

The current FastAPI implementation invokes the three HTTP-triggered flows
synchronously. Its request timeouts are 30 seconds for a single approval and
120 seconds for board/signature decisions. Those limits are incompatible with
human decision time and would misclassify normal pending approvals as
infrastructure failures.

No live flow may be created against that synchronous contract. A separately
reviewed implementation must persist a pending request, return an approval ID
immediately, accept a correlation-bound callback from Power Automate, and expose
a read-only status operation. Callback authentication, replay protection,
idempotency, expiry, and EventBus failure routing are mandatory.

## Deployment Order

*(Steps 1–4 are `mandatory:` human actions — 1: OAuth/MFA custody (connection
owner); 2: governance review of consent scope (governance reviewer); 3–4:
privileged directory/site grants by authorized administrators — these are
least-privilege consent decisions, not automatable without granting the agent
the very permissions being scoped. Resume automation: none.)*

1. Human creates the three OAuth connections.
2. Governance reviews exact connection ownership, DLP posture, and flow
   definitions.
3. An authorized identity administrator grants `Sites.Selected` to the FastAPI
   application identity.
4. An authorized SharePoint administrator grants that identity `write` only on
   the verified Docs site.
5. A registered dispatcher creates the three flows and writes callback URLs,
   roster JSON, and signer ID to Key Vault without outputting values.
6. Approved CSI or equivalent secret synchronization exposes the five runtime
   names to FastAPI in `default` and `korenet`.
7. Shadow canaries validate single approval, three-of-seven quorum, HMAC and ES
   signature envelopes, SharePoint create, and eTag conflict behavior.
8. Only after the prerequisite evidence passes may the FastAPI image and fleet
   packages be rolled out through their own registered runbooks.

## Rollback

Rollback order is deliberately dependency-aware:

1. Disable the three flows.
2. Remove runtime mappings.
3. Restore or remove the new Key Vault object versions.
4. Remove the Docs site grant.
5. Remove `Sites.Selected` only when no other approved site grant depends on it.
6. Preserve all audit evidence and failure receipts.

## Governance Boundary

The phrase
`CONFIRM RUNBOOK EXECUTION: RB-TEAMS-APPROVALS-PREREQUISITES-001` is not valid yet because this specification is unregistered and non-executable.

A separate implementation must provide complete dispatch code, tests, EventBus
and Teams error routing, rollback behavior, authority review, registration, and
runbook-executor rollout. Only then may an authorized human obtain a fresh RS256
approval envelope, pass PNR preflight, and type the exact confirmation phrase.

No agent may create OAuth connections, approve, sign, grant permissions, mint an
envelope, register this runbook, or execute it.
