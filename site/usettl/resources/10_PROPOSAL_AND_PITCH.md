# USETTL — Member Proposal & Pitch
## For: the Member Bank (<BIC>, <ISO-2>)

**What USETTL is:** a bank-led settlement consortium operated by Kore
Collective Pty Ltd. Members run a **node desk** — a dedicated agent node
(`agent-<bankNodeId>`) inside the KoreNet settlement mesh — paired to the consortium by a
signed **KSSCP pairing manifest**.

**What membership gives the Member Bank:**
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

**The ask:** sign pairing manifest `<pairingId>`, enrol one live channel
(H2H/SWIFT/EBICS), meet the member release obligations on the published
timetable.
