STAGE-12 WITNESS SIGNING — francis-vh
================================

WHAT THIS IS
You are a witness signer (optional board-witness role) for runbook
RB-MASTER-SOVEREIGN-FULL-STACK-V1-ARMABLE (stage-12 go-live arming).
Your Ed25519 signature attests to the witness decision log.

HOW TO SIGN — Microsoft 365 sign-in (your key is provisioned):

   Double-click SIGN-francis-vh.exe, or run:  SIGN-francis-vh.exe WITNESS_DECISION_LOG.json

  1. The exe shows a device code.
  2. Open https://microsoft.com/devicelogin in any browser.
  3. Enter the code and sign in with your @korenet.cloud (francis@korenet.cloud) account.
  4. The exe fetches 'sovereign-signing-key-francis-vh' from vault
     'koreconfigsa' (provisioned for you, access granted), proves it
     matches your registered public key, signs, and writes the result.

  No key file needed. Nothing to install.

OUTPUT
  signer/francis-vh.sig.json  — send this back to ops. It contains only your
  signature, never your private key.
  (The exe also updates the document's signatures[] in place — send back
  either the sig file or the whole updated document.)

NOTE
  Your signature is OPTIONAL (board-witness role) — it counts toward the
  quorum but is not one of the three required roles. You sign as
  Francis van Heerden. Sign in with your francis@korenet.cloud account.

REQUIREMENTS
- Any Windows machine + a browser. No Python/Node/az needed.
- SmartScreen may warn (unsigned exe): More info -> Run anyway.

WHAT THE EXE NEVER DOES
- Never prints, saves, or transmits your private key.
- Never signs anything other than the canonical fields of the document
  you point it at.
- Signing does NOT arm anything — it records your witness attestation only.
