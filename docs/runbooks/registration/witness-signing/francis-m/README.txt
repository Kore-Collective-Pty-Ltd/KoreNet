STAGE-12 WITNESS SIGNING — francis-m
================================

WHAT THIS IS
You are a witness signer (required scribe role) for runbook
RB-MASTER-SOVEREIGN-FULL-STACK-V1-ARMABLE (stage-12 go-live arming).
Your Ed25519 signature attests to the witness decision log.

CURRENT STATE (2026-09-30)
  WITNESS_DECISION_LOG.json already carries 3 VERIFIED signatures
  (brett gbcc-chair, francis-vh sentinel-witness, millicent scribe) —
  quorum is met. Your signature is still required on the reassigned
  scribe slot (you replaced millicent as the designated scribe) and
  will be recorded as the 4th distinct verified signer.

HOW TO SIGN — Microsoft 365 sign-in (your key is provisioned):

   Double-click SIGN-francis-m.exe, or run:
     SIGN-francis-m.exe WITNESS_DECISION_LOG.json

  1. The exe shows a device code.
  2. Open https://microsoft.com/devicelogin in any browser.
  3. Enter the code and sign in with your francis@urbanhub.africa account.
  4. The exe fetches 'sovereign-signing-key-francis-m' from vault
     'koreconfigsa' (provisioned for you, access granted), proves it
     matches your registered public key, signs, and writes the result.

  No key file needed. Nothing to install.

  Fallback (if Python is installed):
     python sovereign_sign_quorum.py sign --signer francis-m --vault koreconfigsa --request WITNESS_DECISION_LOG.json

OUTPUT
  signer/francis-m.sig.json  — send this back to ops. It contains only your
  signature, never your private key.
  (The exe also updates the document's signatures[] in place — send back
  either the sig file or the whole updated document.)

NOTE
  Your signature is REQUIRED — you hold the scribe role on this log.
  The gate already has quorum, but the designated-scribe attestation
  must be on record for the arming audit trail.

REQUIREMENTS
- Any Windows machine + a browser. No Python/Node/az needed.
- SmartScreen may warn (unsigned exe): More info -> Run anyway.

WHAT THE EXE NEVER DOES
- Never prints, saves, or transmits your private key.
- Never signs anything other than the canonical fields of the document
  you point it at.
- Signing does NOT arm anything — it records your witness attestation only.
