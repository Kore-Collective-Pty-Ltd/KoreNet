ASW TENANT CREDENTIAL LOCATIONS
==================================

This file contains references only. It contains no credential values.

Bank node id: asw
BIC: ASWMZAJJ
USETTL pairing: BAP-ASWMZAJJ-KORE-ZA-001
JWT issuer: https://auth.korenet.cloud
JWT audience: korenet-fleet
JWT algorithm: RS256

Azure Key Vault: koreconfigsa
Initial credential objects (minted 2026-12-24, CA-G3 signed, 365-day):
- asw-mtls-client-cert
- asw-mtls-client-key
- asw-mtls-client-ca

Node-desk supernode key material (KoreNet-held, workload-identity bound):
- korenet-supernode-sn-bank-za-asw-jwt-signing-key
- korenet-supernode-sn-bank-za-asw-lick-hmac-key

Required execution parameter:
- workloadIdentityClientId: dedicated African Sovereign Wealth user-assigned managed identity client ID
- operatorEmail: approved African Sovereign Wealth operator identity

Do not write secrets, tokens, private keys, certificate contents, account identifiers,
or financial limits into this file or any repository artifact.
