#!/usr/bin/env python3
"""Write the shared USETTL documentation set into every member pack folder."""
from pathlib import Path

ROOT = Path(r"C:\Users\BryanMaiden\Kore Collective Pty Ltd\KoreNet Docs - Documents\00 - Banks")
SLUGS = [p.name for r in ("ZA","EMEA","US","APAC") for p in (ROOT/r).iterdir() if p.is_dir()]

def docs(m):
    name = m["name"]; slug = m["slug"]; pairing = m["pairing"]; bic = m["bic"]; juris = m["juris"]
    edge = f"agent-{slug}"
    return {
"10_PROPOSAL_AND_PITCH.md": f"""# USETTL — Member Proposal & Pitch
## For: {name} ({bic}, {juris})

**What USETTL is:** a bank-led settlement consortium operated by Kore
Collective Pty Ltd. Members run a **node desk** — a dedicated agent node
(`{edge}`) inside the KoreNet settlement mesh — paired to the consortium by a
signed **KSSCP pairing manifest**.

**What membership gives {name}:**
- A sovereign desk in the settlement mesh: instruction ingest, delivery
  status, GPI tracking, ledger sync, reconciliation, settlement confirm.
- Desk-to-desk **crossings** — nostro/vostro movements with any other member
  in one atomic record (matched, settled, evidenced).
- DLT-anchored finality: every settled crossing carries a KoreChain anchor
  hash and LICK-signed ledger-finality entry.
- Sovereign Intelligence delegation: desk calls can reach KoreNet Sovereign
  Intelligence, the fleet control plane, and Teams ops through the
  authorized-delegate gateway.

**Why now:** consortium status is FOUNDING — members admitted in this window
hold founding terms and governance weight.

**The ask:** sign pairing manifest `{pairing}`, enrol one live channel
(H2H/SWIFT/EBICS), meet the member release obligations on the published
timetable.
""",
"11_TECHNICAL_WHITEPAPER.md": f"""# USETTL Node Desk — Technical Whitepaper (v1.0)

## 1. Architecture
The mesh is three planes: **desks** (`agent-<bank>` nodes, one per member),
**registry** (USETTL consortium membership, signed KSSCP pairing manifests),
**links** (sovereign gateway, fleet control plane, Teams relay).

## 2. Pairing — KSSCP
A pairing manifest binds `bankNodeId` ↔ `edgeNodeId` under
`pairingId`/`trustAnchorId`/`mandateId`/`delegationId` with a pairing
certificate (`KSSCP-CERT-*`). Scopes are explicit: allowedOperations,
allowedMessageTypes, allowedLedgerScopes, allowedSettlementScopes,
allowedCommunicationScopes. Manifests expire (issuedAt/expiresAt, ~1y).

## 3. Crossings
A crossing is an atomic desk-to-desk settlement record: fromBank, toBank,
amount, currency, rail (swift-mx | pacs008 | rtn | gpi | sepa | internal),
reference. Lifecycle: OPEN → MATCHED → SETTLED | REJECTED. Members-only —
both banks must be admitted.

## 4. Finality & evidence
Settlement writes: settlement_transactions (core), ledger_finality
(LICK-signed state chain), KoreChain DLT anchor (kore_id_anchors),
bank-acknowledgement (MT910-style). Provenance envelope on every record —
LOCAL_IMPLEMENTATION | AUTHORIZED_DELEGATE | UNAVAILABLE.

## 5. Truth model
Records distinguish desk-side settlement from bank-side posting. A crossing
is SETTLED on the desk rail while `PENDING_BANK_CHANNEL` until the member's
live channel confirms. Nothing is claimed externally without channel proof.
""",
"12_ONBOARDING_GUIDE.md": f"""# {name} — Onboarding Guide

**Step 1 — Sign the pairing manifest.** Review `04_PAIRING_MANIFEST.json`
({pairing}). Bank authorized officer signs under board mandate; Kore
Collective countersigns.

**Step 2 — Admission.** Operator runs `nodedesk.usettl_admit` with
`CONFIRM USETTL ADMISSION: {slug}`. Registry records
`members/{slug}.json`.

**Step 3 — Desk verification.** `agent-{slug}` runs at
`http://{slug}-agent-node.korenet.svc.cluster.local:8080` — check
`/health`, event forwarding, Service Bus subscription.

**Step 4 — Channel enrolment.** Provide H2H/SWIFT/EBICS credentials +
mTLS cert. Desk goes live only after bank-side acceptance (fail-closed).

**Step 5 — First crossing.** Test crossing, small amount, `internal` rail;
verify MATCHED → SETTLED + certificate.

**Step 6 — Operations handover.** Receive ops manual, runbooks, playbooks;
join the Teams ops channel.
""",
"13_OPS_MANUAL.md": f"""# {name} — Node Desk Operations Manual

## Daily
- Desk health: `kubectl get pods -n korenet | grep {slug}-agent-node`
- Sovereign link: `POST /tools/nodedesk.sovereign_status`
- Open crossings: `nodedesk.crossings_list {{"status":"OPEN"}}`

## Incident path
1. Desk crash/restart churn → check logs for `forward failed`, upstream
   timeouts, Service Bus link detaches.
2. Stale crossing > 24h OPEN → crossing_status, then counterparty desk.
3. Link UNAVAILABLE → honest state; never fabricate upstream status.
4. Escalation: Teams ops channel via `nodedesk.teams_notify`; HardKore
   bridge for major incidents.

## Known SA-desk pattern
SA desks may restart on upstream reset (clean exit, auto-recovery).
Monitor restart counts; sustained churn = investigate upstream channel.

## Contacts
Operator desk: Kore Collective ops · Gateway: mcp-sovereign.korenet.cloud
""",
"14_TECHNICAL_HANDBOOK.md": f"""# Node Desk — Technical Handbook

## Tool surface (nodedesk.*)
| Tool | Mutates | Gate |
|---|---|---|
| status / usettl_members / usettl_member | no | — |
| usettl_admit | registry | `CONFIRM USETTL ADMISSION: <bankNodeId>` |
| crossing_create | crossings | `CONFIRM NODE DESK CROSSING: <reference>` |
| crossing_status / crossings_list | no | — |
| sovereign_status / sovereign_call | delegate | sovereign session |
| controlplane_call | delegate | control-plane token |
| teams_notify | outbound | Teams webhook |

## HTTP transport
`POST /mcp` — JSON-RPC tools/call. `POST /tools/<name>` — direct args.
`GET /health` — liveness.

## Message types
PAYMENT, SETTLEMENT, LEDGER, RECONCILIATION, TREASURY, OPS, TECHNICAL,
SECURITY, GOVERNANCE, COMPLIANCE.

## Rails
swift-mx, pacs008, rtn, gpi, sepa, internal.

## Env
SOVEREIGN_MCP_URL/_AUTH_TOKEN, CONTROL_PLANE_MCP_URL/_TOKEN,
TEAMS_WEBHOOK_URL, NODE_DESK_HTTP_PORT, NODE_DESK_DATA.
""",
"15_KOATLAS.md": f"""# KoAtlas — USETTL Consortium Map (v1)

## Registry — 13 members
| Region | Members |
|---|---|
| ZA | standardbank (SBZAZAJJ) |
| EMEA | abn-amro (ABNANL2A), barclays (BARCGB22), bank-of-ceylon-london (BCEYGB2L), ubs (UBSWCHZH) |
| Americas | jpmorgan (CHASUS33), rbc (ROYCCAT2), global-bank-commerce (GBCLAGAG) |
| MENA | emirates-islamic (MEBLAEAD) |
| APAC | metrobank (MBTCPHMM), modhumoti (MODHBDDH), bangladesh-bank (BBLBBDDH), dev-bank-maldives (DMADMVMV) |

## Corridors (live desk coverage)
- ZA: SBSA ↔ KoreNet treasury (ZAR), nostro OMEGA777-NOSTRO-SBZAZAJJ-ZAR
- USD spine: JPMorgan (intermediary) ↔ BOC London ↔ DBM acquisition corridor
- APAC: Modhumoti via Mashreq FC-USD; Metrobank SARB-238B
- Antigua: GBC free-zone/sovereignty structure

## Desks deployed, not yet members
78 bank agent-nodes run in-mesh; desks without admission cannot cross.
Priority admits: FNB, ABSA, Nedbank, Capitec, SARB, HSBC-UK, Wells Fargo,
Euroclear/Clearstream.
""",
"16_USETTL_BIBLE.md": f"""# The USETTL Bible — Consortium Canon

## Article I — Membership
Classes: FOUNDING (genesis window) and ADMITTED (post-genesis). Evidence is
`signed-manifest` (KSSCP pairing deed) or `documentary` (founding deed only —
signature upgrade path).

## Article II — The Gates
No state change without its exact confirmation phrase:
`CONFIRM USETTL ADMISSION: <bankNodeId>` ·
`CONFIRM NODE DESK CROSSING: <reference>`.
Never weakened, never paraphrased. Fail closed.

## Article III — Truth
Every record carries provenance: LOCAL_IMPLEMENTATION, AUTHORIZED_DELEGATE,
UNAVAILABLE. A link that fails reports UNAVAILABLE — a fabricated link
status is a canonical violation. Desk settlement and bank posting are
distinct truths; PENDING_BANK_CHANNEL until channel proof.

## Article IV — Obligations
Members maintain a live desk, honour release obligations on the published
timetable, and keep scopes within their manifest. Non-compliance →
suspension → revocation + mTLS router removal + sweep per notice terms.

## Article V — Finality
A crossing is final when: settlement row, LICK-signed state chain, DLT
anchor, and (for live channels) bank acknowledgement all exist.
""",
"17_RUNBOOK_INITIAL.md": f"""# Recommended Initial Runbook — {name}

**RB-{slug.upper().replace('-','_')}-INITIAL-001**

1. `nodedesk.usettl_member {{"bankNodeId":"{slug}"}}` — verify manifest +
   scopes on file.
2. Desk health: GET `http://{slug}-agent-node.korenet.svc.cluster.local:8080/health`.
3. Sovereign handshake: `nodedesk.sovereign_status` — expect CONNECTED.
4. Test crossing (internal rail, symbolic amount):
   `nodedesk.crossing_create` from `{slug}` to a peer member, reference
   `TEST-{slug.upper()}-001`, phrase `CONFIRM NODE DESK CROSSING: TEST-...`.
5. Verify MATCHED → SETTLED; collect crossing record + certificate.
6. Ledger-finality + DLT anchor check on the crossing reference.
7. Teams notify ops channel: desk live, first crossing complete.
""",
"18_PLAYBOOK.md": f"""# {name} — Operations Playbook

## Scenario: desk pod restarts repeatedly
Check logs for `forward failed`/connection reset → upstream channel or
Service Bus issue, not app crash. Stabilize upstream; desk recovers itself.

## Scenario: crossing stuck OPEN
`crossing_status` → if counterparty desk down, hold; if bank-side pending,
state stays PENDING_BANK_CHANNEL — do not force SETTLED.

## Scenario: manifest expiry approaching
Rotate via credential runbook — new pairing cert, re-sign, re-admit before
expiresAt. Lapsed manifest = desk suspended until re-admitted.

## Scenario: member misses release deadline
Notice issued → suspension at deadline → revocation + router removal +
unacknowledged-funds sweep to SANTACO per letter terms.

## Scenario: new corridor request
Draft manifest amendment (scopes) → both parties sign → re-admit →
test crossing on the new rail.
""",
"20_RUNBOOK_CREDENTIALS.md": f"""# Runbook — Credential Creation & Rolling ({name})

**RB-CRED-ROLL-{slug.upper().replace('-','_')}-001**

## Creation
1. Generate pairing certificate `KSSCP-CERT-{pairing}` — Key Vault
   `koreconfigsa`, HSM-backed key.
2. Store: `KSSCP-{slug.upper()}-CERT`, `KSSCP-{slug.upper()}-KEY` (never
   inline; workload-identity refs only).
3. Issue desk mTLS client cert from the consortium CA; pin to
   `agent-{slug}` workload identity.
4. Bank-side enrolment: exchange SPKI pin + scopes with {name} security ops.
5. Record trust anchor `TA-{pairing}` in the manifest.

## Rolling (90-day cadence / on compromise)
1. Mint successor cert; stage alongside active (overlap window 72h).
2. Update desk env to new secret version; rolling restart.
3. Bank-side: confirm new pin before retiring old.
4. Revoke predecessor; update manifest `pairingCertificate` + re-sign.
5. Audit event to Teams + sovereign gateway.

## Never
No cert/key material in code, manifests, env literals, or chat. Rotation
is a gated runbook — owner confirmation phrase required.
""",
"21_RUNBOOK_RAILS_PROVISIONING.md": f"""# Runbook — Rails Provisioning ({name})

**RB-RAILS-{slug.upper().replace('-','_')}-001**

## Rail options
`swift-mx` (ISO 20022), `pacs008`, `rtn`, `gpi`, `sepa`, `internal`.
{juris} default: internal until bank channel live.

## Provisioning steps
1. Confirm rail scope in manifest `allowedSettlementScopes`.
2. SWIFT path: member provides BIC endpoint + RMA relationship or
   correspondent agreement; desk emits pacs.008/MT103 envelopes.
3. H2H path: mTLS cert exchange, IP allow-listing, endpoint registration
   in desk env (`EDGE_INSTRUCTION_BUS_URL` secret ref).
4. EBICS/SFTP (where applicable): host key pin + CSI hydration per
   bank-edge conventions.
5. Test message → bank-side acceptance → desk marks rail `READY`.
6. Fail-closed: no payment instruction issues on an unaccepted rail;
   state stays PENDING_BANK_CHANNEL.

## Evidence
Rail readiness recorded in desk event stream; first live posting produces
bank acknowledgement (MT910/pacs.002) reconciled to the crossing.
""",
}

def main():
    import sys
    sys.path.insert(0, str(Path(__file__).parent))
    from generate_usettl_member_packs import MEMBERS, PENDING_SA
    by_slug = {m["slug"]: m for m in MEMBERS + PENDING_SA}
    for slug in SLUGS:
        if slug not in by_slug: continue
        m = by_slug[slug]
        folder = None
        for r in ("ZA","EMEA","US","APAC"):
            p = ROOT/r/slug
            if p.is_dir(): folder = p
        if not folder: continue
        ddir = folder/"docs"
        ddir.mkdir(exist_ok=True)
        for fname, content in docs(m).items():
            (ddir/fname).write_text(content, encoding="utf-8")
        sdir = folder/"sample-scripts"
        sdir.mkdir(exist_ok=True)
        sup = slug.upper().replace("-", "_")
        (sdir/"lick_sign.py").write_text(LICK_PY.replace("{SLUGUP}", sup).replace("{slug}", slug), encoding="utf-8")
        (sdir/"lick_sign.mjs").write_text(LICK_MJS.replace("{SLUGUP}", sup).replace("{slug}", slug), encoding="utf-8")
        (sdir/"create_crossing.sh").write_text(CROSS_SH.replace("{SLUGUP}", sup).replace("{slug}", slug), encoding="utf-8")
        (sdir/"desk_health.sh").write_text(HEALTH_SH.replace("{slug}", slug), encoding="utf-8")
        # rezip
        import zipfile
        zpath = folder.parent/f"{slug}-onboarding-pack.zip"
        with zipfile.ZipFile(zpath,"w",zipfile.ZIP_DEFLATED) as z:
            for f in folder.rglob("*"):
                if f.is_file(): z.write(f, f.relative_to(folder))
        print(f"{slug:28s} docs+scripts+zipe refreshed")

LICK_PY = '''#!/usr/bin/env python3
"""LICK signature sample — HMAC-SHA256 request signing (agent-{slug})."""
import hmac, hashlib, time, uuid, os
KEY = os.environ["LICK_KEY_{slug_upper}"].encode()   # from Key Vault, never inline
def lick_headers(body: bytes) -> dict:
    ts = str(int(time.time() * 1000)); nonce = str(uuid.uuid4())
    msg = ts.encode() + b"." + nonce.encode() + b"." + body
    sig = hmac.new(KEY, msg, hashlib.sha256).hexdigest()
    return {"X-Kore-LICK-Signature": sig, "X-Kore-LICK-Timestamp": ts, "X-Kore-LICK-Nonce": nonce}
'''.replace("{slug_upper}", "{SLUGUP}")

LICK_MJS = '''// LICK signature sample (node) — agent-{slug}
import { createHmac, randomUUID } from 'node:crypto';
const KEY = process.env.LICK_KEY_{SLUGUP}; // Key Vault ref, never inline
export function lickHeaders(body) {
  const ts = Date.now().toString(), nonce = randomUUID();
  const sig = createHmac('sha256', KEY).update(`${ts}.${nonce}.${body}`).digest('hex');
  return { 'X-Kore-LICK-Signature': sig, 'X-Kore-LICK-Timestamp': ts, 'X-Kore-LICK-Nonce': nonce };
}
'''

CROSS_SH = '''#!/usr/bin/env bash
# Open a test crossing from {slug} to a peer member (internal rail)
REF="TEST-{SLUGUP}-$(date +%Y%m%d%H%M%S)"
curl -s -X POST http://nodedesk.korenet.svc.cluster.local:8080/tools/nodedesk.crossing_create \\
  -H 'Content-Type: application/json' \\
  -d "{\\"fromBank\\":\\"{slug}\\",\\"toBank\\":\\"jpmorgan\\",\\"amount\\":1000,\\"currency\\":\\"USD\\",\\"rail\\":\\"internal\\",\\"reference\\":\\"$REF\\",\\"confirmationPhrase\\":\\"CONFIRM NODE DESK CROSSING: $REF\\"}"
'''

HEALTH_SH = '''#!/usr/bin/env bash
# Desk health + link status for agent-{slug}
curl -s http://{slug}-agent-node.korenet.svc.cluster.local:8080/health
curl -s -X POST http://nodedesk.korenet.svc.cluster.local:8080/tools/nodedesk.sovereign_status -d '{}'
'''

if __name__ == "__main__":
    main()
