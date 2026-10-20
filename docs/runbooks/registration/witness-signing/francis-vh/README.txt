STAGE-12 WITNESS SIGNING — francis-vh
================================

WHAT THIS IS
You are a witness signer (required sentinel-witness role) for runbook
RB-MASTER-SOVEREIGN-FULL-STACK-V1-ARMABLE (stage-12 go-live arming).
Your Ed25519 signature attests to the witness decision log.

CURRENT STATE (2026-09-30)
  SIGNED — your signature is already on the decision log and VERIFIED
  (signed 2026-09-30T02:15:12Z). The log now carries 3/3 required roles:
  brett (gbcc-chair), you (sentinel-witness), millicent (scribe).
  Quorum obtained. No further action needed unless asked to re-attest.

HOW TO RE-ATTEST — only if asked (Microsoft 365 sign-in):

   Double-click SIGN-francis-vh.exe, or run:
     SIGN-francis-vh.exe WITNESS_DECISION_LOG.json

  1. The exe shows a device code.
  2. Open https://microsoft.com/devicelogin in any browser.
  3. Enter the code and sign in with your @korenet.cloud
     (francis@korenet.cloud) account.
  4. The exe fetches 'sovereign-signing-key-francis-vh' from vault
     'koreconfigsa' (provisioned for you, access granted), proves it
     matches your registered public key, signs, and writes the result.

  No key file needed. Nothing to install.

  Fallback (if Python is installed):
     python sovereign_sign_quorum.py sign --signer francis-vh --vault koreconfigsa --request WITNESS_DECISION_LOG.json

OUTPUT
  signer/francis-vh.sig.json  — send this back to ops. It contains only your
  signature, never your private key.

REQUIREMENTS
- Any Windows machine + a browser. No Python/Node/az needed.
- SmartScreen may warn (unsigned exe): More info -> Run anyway.

WHAT THE EXE NEVER DOES
- Never prints, saves, or transmits your private key.
- Never signs anything other than the canonical fields of the document
  you point it at.
- Signing does NOT arm anything — it records your witness attestation only.
