# KoreOne Multi-Application Chip

A single KoreOne smart card carries **one secure element (chip)** running six
isolated ISO/IEC 7816 applets under GlobalPlatform Security Domains:

| Applet | AID (example) | Holds (tokens / hashes only) |
|---|---|---|
| `payment` | `A0000000031010` | KoreOne Black card — network **token**, BIN, last-4, HSM key refs. Never the PAN. |
| `medical_aid` | `A0000006271001` | Scheme, plan, **tokenized** membership, hashed dependents, break-glass emergency fields |
| `kore_id` | `A0000005271001` | KoreID reference, assurance level, identity **hash** |
| `passport` | `A0000002471001` | ICAO 9303 LDS — data-group **hashes**, SOD hash, tokenized document number |
| `biometric` | `A0000007271001` | CBEFF / ISO 19794 **templates + hashes** (match-on-card). No raw images |
| `esim` | `A0000008271001` | GSMA eUICC — EID, **tokenized** ICCID profiles, optional biometric gating |

## Privacy & security invariants (non-negotiable)

- **No clear PAN.** The payment applet stores the network token / BIN / last-4,
  aligned with `services/korecard-issuing` (`CRD-*` card ids; legacy `KORE-CRD-*` accepted).
- **No raw PII.** Names / DOB / national-id / passport-number / membership-number /
  ICCID are converted at the API boundary into SHA-256 **hashes** or HMAC **tokens**
  (`/api/v1/util/hash`, `/api/v1/util/tokenize`). The raw values never reach the chip.
- **No raw biometrics.** Only ISO/IEC 19794 templates + SHA-256 hashes; match-on-card
  keeps templates inside the secure element.
- **HSM-first.** Chip attestation is signed with an HSM-resident key (digest-in /
  sig-out, key never leaves the HSM); the payment applet's EMV / card keys are
  HSM-resident and addressed only by **Key Check Value** in personalization.
- **Fail-closed.** Invalid values/transitions raise; `KORECHIP_REQUIRE_HSM=true` and
  `KORECHIP_REQUIRE_TOKENIZATION_KEY=true` forbid software/dev fallbacks in production.
- **Gated destruction.** Chip termination is irreversible and therefore propose-only
  (`RB-CHIP-TERMINATE-001` + `CONFIRM RUNBOOK EXECUTION` phrase).

## Data model

### SQL Server Persistence

Configure `KORENET_SQL_CONNECTION_STRING` (preferred) or `SQL_CONNECTION_STRING`
with a SQL Server ODBC string containing an explicit server and database. ODBC
Driver 18, encryption and certificate validation are enforced. Legacy PostgreSQL
configuration cannot activate persistence or silently switch a configured store
to memory. With no database configured, local development uses volatile memory;
set `KORECHIP_REQUIRE_PERSISTENCE=true` (as the production manifest does) to
refuse startup instead.

Apply [`schema/V001__chip_events.sql`](schema/V001__chip_events.sql) through the
existing authorized migration process before starting a SQL-backed instance.
Also apply [`schema/V002__chip_event_deliveries.sql`](schema/V002__chip_event_deliveries.sql)
before running this version. Grant SELECT/INSERT on both tables to the existing
tenant-scoped service principal through the authorized provisioning process.
The static migration is rerunnable and does not copy or transform existing data.
PostgreSQL `chip_events` maps to `dbo.chip_events`: identity/version/event IDs
remain unchanged; `TIMESTAMPTZ` maps to `datetimeoffset(7)` and the original JSON
envelope to `nvarchar(max)` with JSON validation. Binary identity collation and
unique event IDs prevent case-folded identities and duplicate event insertion.
Writes check the expected stream version under range locks and commit atomically;
loads read persisted envelopes and preserve original identity and timestamps.
The runtime performs no DDL and does not swallow configured persistence failures.

Deployment gates (not executed by this lane): provision the SQL secret referenced
by the manifest, migrate original envelopes without alteration, verify tenant-
scoped database/principal access, grant only SELECT/INSERT on `dbo.chip_events`,
and run an isolated SQL concurrency/migration rehearsal. This service has no
tenant column; deploying one shared database across tenants requires a separately
reviewed isolation contract. A local candidate container has now been built and
smoke-tested without network or production credentials: its non-root Python
runtime imports the service and exposes ODBC Driver 18. This is not a live
deployment, SQL concurrency rehearsal or production HSM verification.
The immutable event stream now serves as the delivery
outbox: a committed event remains pending until each target has a delivery receipt.

Offline lane validation: all 35 chip tests passed (store, domain, API, APDU and
HSM), with external SQL/event/HSM settings removed and the development signer
enabled. Manifest YAML parsed successfully. SQL Server migration execution,
multi-process locking and tenant grants remain unverified. The local candidate
build and isolated driver/import smoke checks are described above.

- Authoritative, language-neutral contract: [`schema/koreone-chip.schema.json`](schema/koreone-chip.schema.json)
  (JSON Schema 2020-12).
- Reference implementation (event-sourced): [`chip_domain.py`](chip_domain.py).

Chip lifecycle: `PROVISIONING → ACTIVE ⇄ SUSPENDED → REVOKED | TERMINATED`.
Applet state: `INSTALLED → SELECTABLE → PERSONALIZED`, plus `BLOCKED` / `LOCKED`.

## HTTP API

Provision & lifecycle:
- `POST /api/v1/chips` — provision (`eid`, `kore_id`, manufacturer, hardware profile)
- `GET /api/v1/chips/{chipId}` · `GET /api/v1/chips/{chipId}/audit` · `GET /api/v1/chips`
- `GET /api/v1/chips/{chipId}/sync` — per-topic delivery backlog and transport state
- `POST /api/v1/chips/{chipId}/security-domains`
- `POST /api/v1/chips/{chipId}/applets` — install (any of the six types)
- `POST /api/v1/chips/{chipId}/applets/{aid}/personalize` · `/block` · `/unblock`
- `POST /api/v1/chips/{chipId}/access-control`
- `POST /api/v1/chips/{chipId}/activate` · `/suspend` · `/resume` · `/revoke`
- `POST /api/v1/chips/{chipId}/terminate` — **gated** (propose → confirm)

Payment HSM keys:
- `POST /api/v1/util/payment-key-references` — derive HSM key **references** (no material)
- `POST /api/v1/chips/{chipId}/applets/{aid}/payment/hsm-keys` — bind/rotate them

eSIM (BIO-gated):
- `POST /api/v1/chips/{chipId}/applets/{aid}/esim/enable` · `/disable`

Attestation & bureau:
- `POST /api/v1/chips/{chipId}/attest` — HSM-sign the canonical container
- `POST /api/v1/chips/{chipId}/verify` — verify the detached signature
- `GET  /api/v1/chips/{chipId}/personalization-script` — GlobalPlatform APDU script

Boundary utilities:
- `POST /api/v1/util/tokenize` · `POST /api/v1/util/hash`

## Ecosystem integration / fan-out

- **Events** — every mutation is an immutable event (`korenet.chip.*.v1`) written to
  the `chip_events` stream, logged as a canonical envelope, and published to Service
  Bus. Default topic `korenet-card-events` so chip events fan into the existing card
  event stream consumed by the fleet.
- **Ledger / mesh delivery** — all lifecycle, applet, HSM-reference and attestation
  events also fan out to `ledger-events` and `agent-sync`. Override with
  `KORECHIP_LEDGER_TOPIC` / `KORECHIP_MESH_TOPIC`; empty topics are rejected.
  Event IDs remain stable as Service Bus message IDs on retry. A lifespan worker
  replays committed events lacking receipts every five seconds, including existing
  chip history after upgrade. Failed delivery blocks later pending events on that
  topic in the current batch; other topics continue independently. SQL receipts
  survive restarts; memory receipts are development-only. Delivery is at-least-once
  across replicas, so consumers must deduplicate by `(topic, eventId)`, validate the
  chip event schema, and use their existing retry/dead-letter handling.
  `BROKER_ACCEPTED` proves transport acceptance only; consumer application, Genesis
  anchoring and ledger reconciliation remain `UNKNOWN` without downstream receipts.
  These events describe chip metadata, never financial postings or bank ACKs.
  `KORECHIP_REQUIRE_SYNC=true` requires SQL and Service Bus configuration and makes
  readiness return 503 while delivery backlog exists. Provision the target topics
  and approved consumer subscriptions before rollout; this service does not create
  broker resources or widen identities. Errors route to the mapped error topic and
  `teams-notifications`; routing outages are explicitly logged.
- **korecard-issuing** — the payment applet references the issued `CRD-*` card (legacy `KORE-CRD-*` ids remain valid);
  the token / BIN / last-4 shape matches the card aggregate exactly.
- **KoreID** — `cardholderRef.koreId` and the `kore_id` applet bind the chip to the
  sovereign identity; only the reference + identity hash are held.
- **HSM / sovereign-crypto-core** — attestation uses the same digest-in/sig-out
  contract as `korenet_infrastructure/sovereign_crypto_core/hsm_backend.py`, backed by
  the Premium (FIPS) vault key `kv-korenet-cjyr25pvnbxgm/keys/korenet-lick-sign-rsa`.
- **Errors** — routed to `korenet-*-errors` topics (vault errors for signing,
  infrastructure otherwise) with `correlationId` + severity.

---

## SQL-only fixed-target deployment

The current deployment path is
[`RB-KOREONE-CHIP-ROLLOUT-001`](../../config/runbooks/RB-KOREONE-CHIP-ROLLOUT-001.yaml),
implemented by [`rb_koreone_chip_rollout_001.py`](../../Scripts/rb_koreone_chip_rollout_001.py)
and [`koreone_chip_sql_server.py`](../../Scripts/koreone_chip_sql_server.py).
It targets only `default/koreone-chip` and the canonical SQL Server `KoreNetProd`
database. It never imports retired migration code, installs a legacy database
reader, reads a legacy database, changes KoreNow, or alters identities/secrets.

The executor registration and go-live target mapping use the same fixed runbook ID.
Both controller images must contain these changes before live proposals can use
the new path. Repository registration is not proof of live availability.
The scoped executor candidate adds only the SQL Server helper/handler and their
artifacts; it no longer installs the added `psycopg` dependency. Its inherited
shared runtime can contain pre-existing components for unrelated runbooks; this
change does not claim to migrate the entire shared executor.

The default operation is a read-only preflight. Execution validates exact schema
artifact hashes and a rollback digest attested by a Ready chip pod. `schemaOnly`
prepares the additive SQL schema without changing the application image.
No existing event rows are transformed, deleted or copied. Existing source-history
migration is a separate prerequisite: an empty SQL store blocks cutover unless
the operator explicitly includes `allowEmptyStore` in both signed parameters and
execution intent. It is never enabled implicitly.

Image rollout changes only the container image using compare-and-set, preserves
the existing identity/environment/replica settings, verifies all rollout replicas,
and reconciles observed state before rollback. Additive SQL objects are retained
after application rollback. Deployment health does not prove ledger/mesh consumer
application or a bank acknowledgement.

Rollback attestation follows Pod -> ReplicaSet -> Deployment controller UIDs;
unrelated label-matching or terminating pods cannot establish the rollback image.
Completion requires both converged deployment counters and the desired count of
owned, non-terminating Ready pods at the exact target digest. A historical
`NewReplicaSetAvailable` condition alone is not readiness evidence.
Existing SQL schema is also checked for the unfiltered unique event-ID key;
primary-key and column presence alone cannot prove event-identity integrity.

If the live executor's source revision cannot be established, an older compiled
controller must not be substituted. Obtain its source/build provenance and
reconcile live-only functionality before preparing another approval packet.
Secret-reference metadata does not establish the actual runtime database target;
that target and its execution identity's permissions require authorized runtime
diagnostic evidence without disclosing the connection string.

Offline validation:

```powershell
python -m pytest tests\test_koreone_chip_rollout_runbook.py
npm --prefix Tools\runbook-executor run typecheck
npm --prefix Tools\mcp-golive-server test
```

## OmegaFinal / OmegaPrime evidence assessment

[`koreone_release_assurance.py`](../../Scripts/koreone_release_assurance.py)
evaluates source-linked release evidence for the fixed namespace/service/image
scope. OmegaFinal requires artifact, SQL schema, rollback, source history, rollout,
ledger/mesh application and independent-verification receipts. OmegaPrime also
requires real MSSQL-backed mission and checkpoint receipts.

Missing/unknown evidence never becomes PASS. A PASS claim without receipt/source
references, an unrelated image, a future/naive timestamp, or volatile continuity
does not pass. Assessment IDs bind the profile and evidence content. Results are
explicitly evidence-completeness assessments, not self-issued certificates;
independent authority verification is still required.

The optional Prime handoff is a read-only engineering work definition, with a
stable idempotency key and reconcile-before-retry policy. It is explicitly
`NOT_DISPATCHED`, requires handler registration and does not authorize deployment.
Generating it is not evidence that a mission or checkpoint exists in the live
OmegaPrime kernel.

Use `--input` with a real evidence bundle and `--profile OMEGAFINAL` or
`--profile OMEGAPRIME`. `--prime-handoff` produces the non-executing handoff.
No live worker policy, authority, payment or settlement control is changed.

## Historical combined prototype (not the deployment path)

[`RB-KOREONE-CHIP-SQL-SYNC-001`](../../config/runbooks/RB-KOREONE-CHIP-SQL-SYNC-001.yaml)
packages the two exact-hash SQL migrations, optional PostgreSQL chip-event import,
configuration and immutable-image rollout. Its executor registration is disabled
by default pending reviewed deployment. It uses the existing exact confirmation,
RS256 approval, PNR and kill-switch checks; this repository implementation is not
evidence of live registration, migration or deployment.

The scoped executor candidate build at
[`Dockerfile.chip-sql-sync`](../../Tools/runbook-executor/Dockerfile.chip-sql-sync)
inherits the pinned existing runtime, rebuilds the controller from current source
and lockfile, and adds the two chip SQL artifacts and their handler/specification.
Its dedicated build context does not copy the entire repository or repack unrelated
runtime data. The candidate explicitly enables this handler when deployed; that
activation must be disclosed in, and performed through, the separately approved
executor rollout. It does not disable confirmation, signed approval, PNR,
kill-switch or tenant checks. Building it does not change the live executor.

- `execute=false` is a static `PLAN_ONLY` result, never live readiness.
- `stage=migration` applies only the scoped SQL artifacts and optional source port;
  deployments and downstream application remain `NOT_EVALUATED`.
- `stage=full` additionally requires explicit chip/KoreNow candidate and rollback
  digests, a uniquely owned KoreNow namespace/ingress, a ready authorized HTTPS
  confirmation-fabric URL, and independent ledger/mesh receipt endpoints and
  approved consumer identities.
- The full stage provisions `korenet-eventbus.namespaceFqdn` from the canonical
  bus registry value and `korenet-evidence.confirmationFabricUrl` from the signed
  endpoint selection. It does not create an evidence ingress, TLS bypass, Service
  Bus resource, RBAC grant or secret.
- The optional PostgreSQL source binding is `KORECHIP_MIGRATION_SOURCE_PG_DSN`,
  projected through existing secret provisioning. `portPostgres=true` requires
  source host/database, exact snapshot SHA-256, event limit and reviewed source
  write-freeze evidence. Only `public.chip_events` is read, in a certificate-
  validated repeatable-read read-only transaction. The SQL Server target is explicit
  and independently checked using the executor's Entra identity.
- Event IDs, versions, correlation IDs, timestamps and original envelope text
  are preserved. Import is insert-only and verifies the source rows before commit.
  A conflicting existing event aborts; an unknown commit outcome is reported
  explicitly and must be reconciled before retry. The source snapshot is checked
  again after import; drift fails completion rather than claiming a full port.
  PostgreSQL infrastructure,
  other domains and the owner's overall migration are untouched.
- Deployment/ConfigMap failure restores the recorded exact baselines, refusing
  to overwrite independent changes. Additive SQL objects and imported original
  records are retained; no destructive schema or data rollback is attempted.

Downstream verification requires a consumer response with `chipId`, `target`
(`ledger` or `mesh`), `status=APPLIED`, the approved `consumerId`, a nonempty
`receiptId`, and an exact `events` list. Each item must supply `eventId`,
`eventSha256`, original `correlationId`, committed `projectionRef` and aware
`appliedAtUtc`. The hash is SHA-256 over the original audit event encoded as UTF-8
canonical JSON (sorted keys, compact separators, Unicode unescaped), not over
the transport-added fields. Missing, duplicate, unrelated, mismatched or
broker-only receipts fail verification. These are consumer-adapter requirements;
the runbook does not fabricate receipts or claim that existing consumers expose
this contract. Verification is explicitly scoped to the approved existing chip,
not evidence that all payment or fleet records have converged.

Offline checks:

```powershell
python -m pytest tests\test_chip_sql_sync_runbook.py
```

# Instructions to the chip programmer / card bureau

The chip is personalized with a **GlobalPlatform 2.3** flow over an **SCP03** secure
channel. `GET /api/v1/chips/{chipId}/personalization-script` returns the exact ordered
APDU script for a given chip. Executing it is a physical bureau operation and changes
no KoreNet state.

### 1. Prerequisites (bureau side)

- A GlobalPlatform-compliant Java Card (target `JAVACARD_3_1`, GP 2.3) with the KoreOne
  applet packages loaded (payment / medical / identity / passport / biometric / eUICC).
- A bureau **HSM** holding: the ISD static keys (SCP03), the per-Security-Domain keys,
  and the EMV / card keys referenced by the payment applet. **Key material is never in
  the script** — it is injected by the HSM under the SCP03 session; the script only
  names each key and carries its **KCV** so you can confirm the correct key was loaded.

### 2. Flow (as emitted in `steps[]`)

1. **`SELECT` ISD** (`A000000151000000`).
2. **`INITIALIZE UPDATE`** → **`EXTERNAL AUTHENTICATE`** — open SCP03 at security level
   C-DECRYPTION + C-MAC. Fill `<host-challenge:8>`, `<host-cryptogram:8>`, `<C-MAC:8>`
   from your terminal/HSM.
3. **`INSTALL [for install]`** each Security Domain (payment / gov / mno / medical /
   biometric); HSM injects its keys.
4. For each applet, in AID order:
   - **`INSTALL [for install and make selectable]`** the applet.
   - **`SELECT`** the applet.
   - Payment only: **`PUT KEY`** for each EMV/card key — reference by KCV
     (`emv-issuer-master`, `card-authentication`, `secure-messaging-enc/-mac`,
     `pin-encryption`). Verify the returned KCV matches the script's.
   - **`STORE DATA`** — BER-TLV payload of the applet's tokens/hashes. Proprietary tags
     `DF01…DF62` (see `apdu.py` `_TAG`). Confirm no clear PAN / raw PII / raw biometric
     is present (by construction there is none).
5. **`SET STATUS`** — move the card life-cycle to **SECURED**. Post-issuance changes
   then require a fresh authenticated SCP03 session.

### 3. BER-TLV encoding

- Tag (2 bytes, `DFxx`), length (short form `<0x80`, or `81 LL` / `82 LLLL`), value.
- Values are ASCII-hex of the token/hash string. Data-group hashes are `DG-tag ‖ hash`.
- Reference encoder: `ber_tlv(tag, value_hex)` in [`apdu.py`](apdu.py).

### 4. Attestation

After personalization, call `POST /api/v1/chips/{chipId}/attest`. KoreNet signs the
canonical container with the HSM key and records a LICK-anchored attestation. Relying
parties verify with `POST /api/v1/chips/{chipId}/verify` (or independently over the
canonical payload). The chip's on-card SOD / passive-authentication data must match the
attested `payloadHash`.

### 5. Placeholders

Angle-bracket tokens in the script (`<host-challenge:8>`, `<install-for-install…>`,
`<isd-aid>`) are filled by the bureau terminal / HSM at execution time. Everything else
is literal APDU bytes.
