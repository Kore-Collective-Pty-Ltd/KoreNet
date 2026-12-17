# KoreNet ALL-IN-ONE 7.7.7 GO LIVE INSTALL
## CRM + KCM1 + KCM2 + CARD/CARDS + NCD + TREASURY + PAYROLL

Purpose: one ShareDrive-ready compilation containing the audited 7.7.7 update set, installer/orchestration packages, coverage evidence, Azure DevOps pipeline materials, and GO LIVE evidence receipt.

## Install sequence
1. Validate SHA256SUMS.txt and PACKAGE-MANIFEST.json.
2. Run approval-gated live Azure mapping validation.
3. Build/sign/SBOM all site artifacts.
4. Run SAFE-APPLY shadow validation.
5. Approve production deployment.
6. Deploy shared foundation and Treasury workflow.
7. Deploy NCD, Card/Cards, Payroll workflow, KCM1, KCM2, then CRM.
8. Verify runtime digest/readback/health/drift on every target.
9. Run cross-site synchronization, Treasury no-double-count, Payroll readiness, security and rollback tests.
10. Recompute automatic GO/NO-GO.
11. Enable only evidence-verified production scope and publish signed GO LIVE receipt.

## Production truth
This ZIP is the complete audited installation compilation. Packaging readiness is not the same as a completed production deployment. The current evidence receipt remains authoritative for deployment status. Financial FINAL requires authenticated external finality, KoreLedger posting, and reconciliation variance exactly 0.00 where applicable.
