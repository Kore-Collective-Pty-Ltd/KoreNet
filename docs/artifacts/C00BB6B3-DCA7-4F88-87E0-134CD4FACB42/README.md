UETR: C00BB6B3-DCA7-4F88-87E0-134CD4FACB42
KoreID: KORE-TXN-1EA2F7F6-C567-42B5-AD34-8F9A7E08BBDE
VaultId: KORE-KCSA-EUR500

Artifacts:
- resolver.json
- resolver_by_koreid.json
- resolver_by_uetr.json
- postpaymentreport_<UETR>_<PID>/
- release_workflow.json
- fabric_release_workflow.json
- fabric_resync_results.json
- fabric_reconciliation.json

Checklist:
- MT103 Field 70 includes KoreID
- Field 72 includes /ACK/REQUEST ACKNOWLEDGMENT
- Beneficiary name and numeric account number present
- International risk classification applied
- UETR/TRN included
- Ledgers/traces included
- Four signatories on release notes
