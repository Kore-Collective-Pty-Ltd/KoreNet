ACB TENANT CREDENTIAL LOCATIONS
==================================

This file contains references only. It contains no credential values.

Bank node id: acb
BIC: ACBAZAJJ
USETTL pairing: BAP-ACBAZAJJ-KORE-ZA-001
JWT issuer: https://auth.korenet.cloud
JWT audience: korenet-fleet
JWT algorithm: RS256

Azure Key Vault: koreconfigsa
Initial credential objects (minted 2026-12-24, CA-G3 signed, 365-day):
- acb-mtls-client-cert
- acb-mtls-client-key
- acb-mtls-client-ca

Node-desk supernode key material (KoreNet-held, workload-identity bound):
- korenet-supernode-sn-bank-za-acb-jwt-signing-key
- korenet-supernode-sn-bank-za-acb-lick-hmac-key

Required execution parameter:
- workloadIdentityClientId: dedicated African Central Bank user-assigned managed identity client ID
- operatorEmail: approved African Central Bank operator identity

Do not write secrets, tokens, private keys, certificate contents, account identifiers,
or financial limits into this file or any repository artifact.
