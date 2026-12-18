This folder will contain signed transactions produced by the Universal LICK signer.
Run either:

node ../universal_lick.js node bulk

or

node ../universal_lick.js python bulk

or to sign a single transaction:

node ../universal_lick.js python live transactions/example_txn.json

Notes:
- Posting to a vault is disabled by default. To enable, set UNIVERSAL_LICK_ALLOW_POST=1 and ensure UNIVERSAL_LICK_VAULT_URL is set.
- Do NOT commit private keys or PFX files into the repository. Use environment variables or an external KeyVault.
