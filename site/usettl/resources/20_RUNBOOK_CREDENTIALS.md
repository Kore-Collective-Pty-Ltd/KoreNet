# Runbook — Credential Creation & Rolling (the Member Bank)

**RB-CRED-ROLL-<BANKNODEID>-001**

## Creation
1. Generate pairing certificate `KSSCP-CERT-<pairingId>` — Key Vault
   `koreconfigsa`, HSM-backed key.
2. Store: `KSSCP-<BANKNODEID>-CERT`, `KSSCP-<BANKNODEID>-KEY` (never
   inline; workload-identity refs only).
3. Issue desk mTLS client cert from the consortium CA; pin to
   `agent-<bankNodeId>` workload identity.
4. Bank-side enrolment: exchange SPKI pin + scopes with the Member Bank security ops.
5. Record trust anchor `TA-<pairingId>` in the manifest.

## Rolling (90-day cadence / on compromise)
1. Mint successor cert; stage alongside active (overlap window 72h).
2. Update desk env to new secret version; rolling restart.
3. Bank-side: confirm new pin before retiring old.
4. Revoke predecessor; update manifest `pairingCertificate` + re-sign.
5. Audit event to Teams + sovereign gateway.

## Never
No cert/key material in code, manifests, env literals, or chat. Rotation
is a gated runbook — owner confirmation phrase required.
