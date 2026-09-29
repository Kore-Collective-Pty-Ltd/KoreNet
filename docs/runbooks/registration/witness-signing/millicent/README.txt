STAGE-12 WITNESS SIGNING — millicent
================================

WHAT THIS IS
You are a required witness signer for runbook
RB-MASTER-SOVEREIGN-FULL-STACK-V1-ARMABLE (stage-12 go-live arming).
Your Ed25519 signature attests to the witness decision log.

WHAT TO DO — double-click mode
1. Double-click SIGN-millicent.exe  (Windows may show SmartScreen — click
   "More info" -> "Run anyway". The exe is unsigned; that is expected.)
   It signs the WITNESS_DECISION_LOG.json sitting next to the exe.
2. A window shows a device code. Open https://microsoft.com/devicelogin
   in any browser and enter the code.
3. Sign in with your @korenet.cloud Microsoft 365 account.
4. Done — it writes signer/millicent.sig.json next to the document and updates
   the document's signatures[] in place.
5. Send signer/millicent.sig.json (or the updated JSON) back to ops.

WHAT TO DO — command-line mode (sign a document anywhere)
   SIGN-millicent.exe <path-to-document.json>
   SIGN-millicent.exe --request <path-to-document.json>
The document does not need to live next to the exe — pass its path.
The .sig.json is written into a signer/ folder next to THAT document.

REQUIREMENTS
- Any Windows machine with internet access. No Python/Node/az needed.
- Your Entra account must have 'Key Vault Secrets User' (or secrets get)
  on vault 'koreconfigsa' secret 'sovereign-signing-key-millicent'.
- If your org blocks the built-in app id, set KORE_SIGNER_CLIENT_ID to the
  approved public-client app id before running.

WHAT THE EXE NEVER DOES
- Never prints, saves, or transmits your private key.
- Never signs anything other than the canonical fields of the document
  you point it at.
- Signing does NOT arm anything — it records your witness attestation only.
