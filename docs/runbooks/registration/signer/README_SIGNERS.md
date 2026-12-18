# KoreNet Sovereign Signer — `korenet-signer.exe`

A standalone Windows command-line tool for sovereign quorum signers.
**No Python, no Azure CLI, and no environment variables are required.**
It fetches *your* signing key from Azure Key Vault (interactive sign-in) and
produces a detached signature for the runbook quorum request.

Runbook under review: **RB-MASTER-SOVEREIGN-ARMED-V1** (3-of-5 quorum).
Authorized signers: `bryan-maiden`, `guy`, `zaheer`, `buddy`, `millicent`.

---

## What you receive from the administrator

1. `korenet-signer.exe`
2. `QUORUM_REQUEST_RB-MASTER-SOVEREIGN-ARMED-V1.json` (the request to sign)

Put both files in the same folder, then open **Command Prompt** (or PowerShell)
in that folder.

---

## Sign the request (normal path — key in Key Vault)

```bat
korenet-signer.exe sign ^
  --signer <your-signer-id> ^
  --request QUORUM_REQUEST_RB-MASTER-SOVEREIGN-ARMED-V1.json ^
  --vault koreconfigsa
```

- Replace `<your-signer-id>` with your exact id (e.g. `guy`, `zaheer`, `buddy`, `millicent`).
- A browser / device-code prompt will ask you to sign in with your KoreNet
  Azure account. This authenticates you to Key Vault `koreconfigsa`.
- On success the tool writes **`<your-signer-id>.sig.json`** in the folder.
- **Email or upload that `.sig.json` file back to the administrator.** It contains
  only your public signature — never your private key.
  *(automation-gap: signature return could be a watcher/shared drop-folder or a
  `--submit` flag that posts the `.sig.json` to the quorum collector — blocked
  on a quorum-collection endpoint; email return is the interim path.)*

The tool checks that the public key derived from your Key Vault key matches the
public key published for you in the request. If they differ, it refuses to sign.

---

## Check the current quorum status (read-only, offline)

```bat
korenet-signer.exe verify --request QUORUM_REQUEST_RB-MASTER-SOVEREIGN-ARMED-V1.json
```

Prints which signers are verified and whether the 3-of-5 quorum is reached.

---

## Offline keygen (only if asked to rotate your key)

```bat
korenet-signer.exe keygen --signer <your-signer-id> --out <your-signer-id>.key
```

- Generates a new Ed25519 keypair on your machine.
- Keep the `.key` file **secret** — do not email or share it.
- Send only the printed **public key** to the administrator.

To sign with a local key file instead of Key Vault:

```bat
korenet-signer.exe sign ^
  --signer <your-signer-id> ^
  --request QUORUM_REQUEST_RB-MASTER-SOVEREIGN-ARMED-V1.json ^
  --keyfile <your-signer-id>.key
```

---

## Administrator: collecting signatures

*(The signing act itself is `mandatory: quorum signature — only the named human
signer's own key can sign; role: each authorized signer; resume automation:
never. Steps 2–3 below are mechanical merge+verify and carry an automation-gap.)*

1. Each signer returns their `<signer>.sig.json`.
2. Merge each entry into the `signatures` array of
   `QUORUM_REQUEST_RB-MASTER-SOVEREIGN-ARMED-V1.json`.
   *(automation-gap: `korenet-signer.exe merge --request ... --dir <sigs>` —
   blocked on a merge subcommand in the signer tool; until then the
   administrator merges the `.sig.json` entries manually.)*
3. Run `korenet-signer.exe verify --request ...` — once **3 of 5** valid
   signatures are present, `quorum reached : True`.
4. The armed execution gate then verifies the same signatures from the
   published public keys (true non-repudiation — the verifier never needs a
   private key).

## Security notes

- Private keys never leave Key Vault (or your machine, for the offline path).
  The exe holds the key in memory only and never prints or logs it.
- Signatures are Ed25519 over the canonical request fields
  (`requestId`, `runbookId`, `quorumPolicy`, `authorizedSigners`). Changing the
  signer set or any signer's public key invalidates all existing signatures.
- The signing agent may **not** sign on anyone's behalf; only the named human
  signer, using their own Key Vault key, can produce a valid signature.
