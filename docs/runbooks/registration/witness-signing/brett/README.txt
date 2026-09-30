STAGE-12 WITNESS SIGNING — brett
================================

WHAT THIS IS
You are a required witness signer for runbook
RB-MASTER-SOVEREIGN-FULL-STACK-V1-ARMABLE (stage-12 go-live arming).
Your Ed25519 signature attests to the witness decision log.

OPTION A — sign with your existing .key file (recommended; this is the
same key you used for the RB-SENTINEL-ARM-001 ceremony):

   SIGN-brett.exe WITNESS_DECISION_LOG.json --keyfile brett.key

  Where brett.key is the private-key file issued to you in July
  (keep it secret — never email it). The .sig.json output lands in a
  signer/ folder next to the document.

OPTION B — Microsoft 365 sign-in (only once your Key Vault seed exists):

   Double-click SIGN-brett.exe, or run:  SIGN-brett.exe <doc>.json
  Device code -> https://microsoft.com/devicelogin -> sign in with your
  @korenet.cloud account. NOTE: this requires an admin to provision
  'sovereign-signing-key-brett' in vault 'koreconfigsa' AND grant you
  'Key Vault Secrets User' on it — currently NOT provisioned for you.
  If you no longer hold your .key file, tell the administrator and a
  fresh seed will be provisioned + your registered public key updated
  (safe: the witness log is still unsigned).

OUTPUT
  signer/brett.sig.json  — send this back to ops. It contains only your
  signature, never your private key.

REQUIREMENTS
- Any Windows machine. No Python/Node/az needed.
- SmartScreen may warn (unsigned exe): More info -> Run anyway.

WHAT THE EXE NEVER DOES
- Never prints, saves, or transmits your private key.
- Never signs anything other than the canonical fields of the document
  you point it at.
- Signing does NOT arm anything — it records your witness attestation only.
