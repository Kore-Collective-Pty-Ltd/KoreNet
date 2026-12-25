AFRA TENANT CREDENTIAL LOCATIONS
==================================

This file contains references only. It contains no credential values.

Bank node id: afra
BIC: AFRAZAJJ
USETTL pairing: BAP-AFRAZAJJ-KORE-ZA-001
JWT issuer: https://auth.korenet.cloud
JWT audience: korenet-fleet
JWT algorithm: RS256

Azure Key Vault: koreconfigsa
Initial credential objects (minted 2026-12-24, CA-G3 signed, 365-day):
- afra-mtls-client-cert
- afra-mtls-client-key
- afra-mtls-client-ca

Node-desk supernode key material (KoreNet-held, workload-identity bound):
- korenet-supernode-sn-bank-za-afra-jwt-signing-key
- korenet-supernode-sn-bank-za-afra-lick-hmac-key

Required execution parameter:
- workloadIdentityClientId: dedicated African Financial Regulatory Authority user-assigned managed identity client ID
- operatorEmail: approved African Financial Regulatory Authority operator identity

Do not write secrets, tokens, private keys, certificate contents, account identifiers,
or financial limits into this file or any repository artifact.
