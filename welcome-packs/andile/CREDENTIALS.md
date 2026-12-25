ANDILE TENANT CREDENTIAL LOCATIONS
==================================

This file contains references only. It contains no credential values.

Bank node id: andile
BIC: ANDILEJJ
USETTL pairing: BAP-ANDILEJJ-KORE-ZA-001
JWT issuer: https://auth.korenet.cloud
JWT audience: korenet-fleet
JWT algorithm: RS256

Azure Key Vault: koreconfigsa
Initial credential objects (minted 2026-12-24, CA-G3 signed, 365-day):
- andile-mtls-client-cert
- andile-mtls-client-key
- andile-mtls-client-ca

Node-desk supernode key material (KoreNet-held, workload-identity bound):
- korenet-supernode-sn-bank-za-andile-jwt-signing-key
- korenet-supernode-sn-bank-za-andile-lick-hmac-key

Required execution parameter:
- workloadIdentityClientId: dedicated Andile user-assigned managed identity client ID
- operatorEmail: approved Andile operator identity

Do not write secrets, tokens, private keys, certificate contents, account identifiers,
or financial limits into this file or any repository artifact.
