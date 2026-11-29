# Runbook — Rails Provisioning (the Member Bank)

**RB-RAILS-<BANKNODEID>-001**

## Rail options
`swift-mx` (ISO 20022), `pacs008`, `rtn`, `gpi`, `sepa`, `internal`.
<ISO-2> default: internal until bank channel live.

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
