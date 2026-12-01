# EIB@korenet.cloud — First Sign-In Checklist

1. Open https://eib.korenet.cloud in your browser and sign in as **EIB@korenet.cloud**.
   The interactive bootstrap (one-time pass / temporary access) arrives separately
   through the bank's verified channel — it is NOT in this pack.
2. Enrol MFA when prompted (authenticator app preferred).
3. Confirm the directory shows the **Emirates Islamic Bank** tenant (slug `eib`)
   and that other tenants are not visible.
4. Open https://eib.korenet.cloud/onboarding and start the wizard — the fifteen
   stages match documents 01 and 12 of this pack.
5. Sandbox smoke test:
   - `bash scripts/mtls_probe.sh`  (real mTLS handshake)
   - `python tooling/eib_console.py mint-jwt --key credentials/jwt/eib_sandbox_signing.key`
   - `EIB_SANDBOX_LICK_KEY_HEX=<from credentials/lick/lick_key.json> \
      python tooling/eib_console.py lick-sign --document documents/00_START_HERE.pdf`
6. Submit bank material ONLY through the portal credential pages — see
   onboarding/ONBOARDING_LINKS.md. Never send credentials by email or chat.

If sign-in fails, record the exact error + correlation ID and contact the
assigned service desk. Do not retry with another user's account.
