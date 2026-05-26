# Citibank schema currency seal - SOV-CITI-SCHEMA-20260521

Generated: 2026-05-25T16:53:59.120716+00:00

## MS vs Citi currency matrix

| Account class | MS | Citi | Aligned | Vault (MS / Citi) |
|---|---|---|---|---|
| TREASURY | USD | USD | True | MSNYUS33_CORRIDOR / CITIUS33_CORRIDOR |
| SETTLEMENT | USD | USD | True | MSNYUS33_CORRIDOR / CITIUS33_CORRIDOR |
| POSTING | USD | USD | True | MSNYUS33_CORRIDOR / CITIUS33_CORRIDOR |
| QUEUE | USD | USD | True | MSNYUS33_CORRIDOR / CITIUS33_CORRIDOR |
| NOSTRO | USD | USD | True | MSNYUS33_CORRIDOR / CITIUS33_CORRIDOR |
| VOSTRO | USD | USD | True | MSNYUS33_CORRIDOR / CITIUS33_CORRIDOR |
| SUSPENSE | USD | USD | True | MSNYUS33_CORRIDOR / CITIUS33_CORRIDOR |
| CORRESPONDING | USD | USD | True | MSNYUS33_CORRIDOR / CITIUS33_CORRIDOR |

## Removed (not on MS sovereign stack)

- ZAR, EUR, GBP corridor vaults and PAIR/POOL suffix rails

## Applied / blocked

- {'patchedYaml': 'config\\vaults\\sovereign-activated-corridor-vault-pairing.yaml'}: APPLIED
- {'patchedYaml': 'config\\vaults\\sovereign-four-bank-vault-pairing.yaml'}: APPLIED
- {'patchedYaml': 'config\\vaults\\emergency-payroll-sovereign-vault-pairing.yaml'}: APPLIED
- {'patchedYaml': 'config\\vaults\\4one7-multi-currency-sovereign-vault-cluster.yaml'}: APPLIED
- {'helmMirror': 'Infrastructure\\helm\\KoreNet-umbrella\\charts\\korenet-api\\files\\citibank-ny-vault-pairing.yaml'}: APPLIED
- {'helmMirror': 'Infrastructure\\helm\\KoreNet-umbrella\\charts\\korenet-api\\files\\citibank-ny-multi-currency-corridors.yaml'}: APPLIED
- {'generateEdgeArtifacts': True, 'stderr': 'Azure Service Bus connection string is not configured. Set AZURE_SERVICEBUS_CONNECTION_STRING, AZURE_SERVICE_BUS_CONNECTION_STRING, KORENET_SERVICEBUS_CONNECTION_STRING, or SERVICEBUS_CONNECTION_STRING. Error events will be logged and shown but NOT sent to Service Bus.\n'}: APPLIED
- {'globalBicWorker2Citi': True, 'stdout': '[W2] Activating CITIUS33 (Citibank)...\n{\n  "CITIUS33": {\n    "gateMatrix": {\n      "admin_approval": 200,\n      "bank_operations": 200,\n      "bank_signatories": 200,\n      "regulatory_sarb": 200,\n      "korenet_treasury_process_ack": 200,\n      "ceo_cfo_quorum": 200,\n      "four_signatory": 200,\n      "bank_officers_2ofn": 200\n    },\n    "orchestrate": "10/10",\n    "allHumanSigned": true,\n    "signoffCount": 8,\n    "blockers": 0\n  }\n}\n', 'stderr': '\nMaster: C:\\Code\\KoreNetFinal\\KoreNet\\deployments\\sovereign_evidence\\global_bic_activation\\worker2_activation_20260525165421.json\n'}: APPLIED
- {'activateCitibankNy': False, 'stdout': '{\n  "correlationId": "SOV-CITI-NY-36043973A347",\n  "evidence": "C:\\\\Code\\\\KoreNetFinal\\\\KoreNet\\\\deployments\\\\sovereign_evidence\\\\citibank_ny\\\\citibank-ny-alignment-SOV-CITI-NY-36043973A347.json",\n  "edgeId": "edge-citibank-ny-eastus"\n}\n'}: CHECK
