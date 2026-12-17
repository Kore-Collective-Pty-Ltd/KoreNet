# Onboarding instructions — CIBL (Labuan)

1. **Verify the bundle** — check `<pack>.zip.sha256` against the archive, and
   `manifest.json` for per-file SHA-256.
2. **Read** `00_WELCOME_LETTER` → `02_USETTL_AGREEMENT` → `03_REQUIREMENTS`.
3. **Configure rails** — complete `onboarding/rails-capture.html` (local copy of
   the portal capture page) and return it via the portal; map results into
   `rails/rails.production.yaml`.
4. **Sandbox first** — follow `sandbox/SANDBOX.md`: mTLS handshake with
   `credentials/mtls/`, JWT auth against `https://api-sandbox.korenet.cloud`, LICK signing of every call.
5. **Nostro funding** — fund the KoreNet vostro at LISAZAJJ per
   `documents/05_NOSTRO_VOSTRO_LISAZAJJ.md` and return the MT910/credit
   confirmation as evidence.
6. **Certification** — run the runbook sequence in `documents/04_RUNBOOKS.md`;
   all five legs must pass in sandbox before production cutover.
7. **Go-live** — production credentials issue via Key Vault / Workload
   Identity; sandbox material is then retired.

CIBL (Labuan) is **not yet admitted** to USETTL. The pairing manifest is a DRAFT; admission is a desk state-change gated by the exact phrase `CONFIRM USETTL ADMISSION: cibl` executed at the Node Desk.
