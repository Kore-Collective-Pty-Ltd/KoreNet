API withdrawals runbook

Policy
- Keep api.korenet.cloud and hooks.korenet.cloud on App Service.
- DNS managed at GoDaddy.

Endpoints
- POST /api/transfer/vault-to-bank
- GET /api/transfer/status/{transferId}
- POST /api/vault/{vaultId}/pair-bank-account

Auth
- Preferred: KORENET_VAULT_TRANSFER_TOKEN
- Fallback: KORENET_PROD_TOKEN or JWT_BEARER
- Optional LICK/HMAC: set KORE_LICK_HMAC_KEY to enable HMAC headers

Env
- KORENET_API_BASE (default https://api.korenet.cloud)
- KORENET_VERIFY_TLS (default 1)
- KORENET_VAULT_TRANSFER_TOKEN or KORENET_PROD_TOKEN/JWT_BEARER
- KORE_LICK_HMAC_KEY (optional)

Run
- bash Scripts/verify_api_tls.sh
- bash Scripts/run_api_withdrawals.sh
  - Outputs:
    - /tmp/withdrawal_wells_80m.json
    - /tmp/withdrawal_equity_10m.json
    - /tmp/withdrawal_wells_80m_status.json
    - /tmp/withdrawal_equity_10m_status.json

Generate PDFs
- Use generate_full_comprehensive_pack.py with artifacts and release JSON
- Use generate_kore_collective_mt199_pdf.py for MT199
- Use generate_release_notes_pdf.py for notarized release notes

Notes
- Field 70 must include KoreID and classification international; include ACK in Field 72.
- Public API has no release/sync/ULL endpoints; use execute_release_workflow_for_transfer.py --api-mode to synthesize timeline for release notes.
