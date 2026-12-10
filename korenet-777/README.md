# KoreNet 7.7.7 Multi-Site GO LIVE Install

Contents of this directory plus the root-level pipeline files:

- `../KoreNet_777_All_Sites_Full_Production_GO_LIVE_Install.json` — master publication manifest (publicationId `KORENET777-429c9bcd-a566-4f42-a4bb-d84c947f0ac3`, manifestDigest `sha256:8d1f0baa…`).
- `../azure-pipelines-korenet-777.yml` — approval-gated one-install Azure DevOps pipeline (trigger: `release/korenet-777`).
- `../artifacts/treasury-777-workflow.json`, `../artifacts/payroll-777-workflow.json` — workflow artifacts referenced by the manifest.
- `00_INSTALL_GO_LIVE_README.md`, `01_INSTALL_ORDER.txt`, `PACKAGE-MANIFEST.json` — package docs from `korenet-777-package`.
- `KoreNet_777_Final_Multi_Site_GO_LIVE_Evidence_Receipt_UPDATED.json` — latest evidence receipt (decision: `HOLD_PENDING_PRODUCTION_EVIDENCE` as of 2026-11-24).

Pipeline gates: PackageValidation → LiveValidationApproval (manual) → LiveMappingValidation → BuildApproval (manual) → BuildAll → ShadowValidation → ProductionDeployApproval (manual) → per-site deploy stages → RuntimeVerification → GoLiveApproval (manual) → GoLive receipt.

Variable group: `KORENET777-PRODUCTION` (AZURE_SERVICE_CONNECTION=AzureServiceConnection).
