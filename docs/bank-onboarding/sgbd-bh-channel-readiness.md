# SGB H2H Channel Readiness

The SGB credential descriptor resolves to
`korenet_infrastructure.banking_rails.sgbd_bh_connector.SgbdBhConnector`.
This adapter verifies an explicitly configured SFTP channel using authenticated,
read-only directory metadata checks. It does not prepare or transmit bank
instructions and does not attest accounts, balances or financial readiness.
SFTP support is an adapter capability, not evidence that the bank has issued or
approved an SFTP channel.

## Dependencies

From the repository checkout, install the scoped optional dependencies:

```powershell
python -m pip install -r korenet_infrastructure/banking_rails/requirements-sftp.txt
```

Offline verification used Paramiko 5.0.0, azure-identity 1.19.0 and
azure-servicebus 7.14.2 in the terminal Python environment. The declaration
allows compatible updates within their respective major versions. It does not
claim a deployed service has installed these packages.

## Required Settings

Supply real, bank-issued channel values through the existing credential
hydration/deployment process. Do not put credentials in source, command lines,
chat or diagnostic logs.

| Setting | Requirement |
| --- | --- |
| SGBD_BH_H2H_ENABLED | Explicit enablement; absent or false stays disabled. |
| SGBD_BH_H2H_CHANNEL | Explicit `SFTP`; no protocol is assumed. |
| SGBD_BH_H2H_HOST | Bank-issued host; no default endpoint. |
| SGBD_BH_H2H_PORT | Explicit integer from 1 through 65535; no default port. |
| SGBD_BH_H2H_USERNAME | Bank-issued username. |
| SGBD_BH_H2H_PASSWORD | Hydrated credential; never logged. |
| SGBD_BH_H2H_HOST_KEY_SHA256 | Bank-issued 64-hex or `SHA256:` base64 fingerprint. |
| SGBD_BH_H2H_INBOUND_DIR | Bank-issued directory for read-only metadata check. |
| SGBD_BH_H2H_OUTBOUND_DIR | Bank-issued directory for read-only metadata check. |
| SERVICE_BUS_NAMESPACE_FQDN | Existing audit namespace, using the authorized identity. |

Host-key verification precedes password authentication; unknown keys are not
accepted automatically. Network operations are bounded and all opened resources
are closed before the check returns. No directory is created or written.

`CHANNEL_AUTH_VERIFIED_READ_ONLY` means authentication and directory metadata
checks succeeded for that invocation. Event publication must also succeed for
`connect()` to return true. Missing configuration, unsupported channels, pin
mismatch, authentication failure, transport errors or unconfirmed event delivery
return false with a redacted status. This is not payment or account readiness.

## Offline Verification

```powershell
python -m pytest tests/test_sgbd_bh_connector.py tests/test_load_bank_credentials.py -o "addopts=" -q --noconftest
```

The tests mock bank transport, credential loading and EventBus publication.
They also verify the loader imports the real disabled adapter without opening a
socket. They do not attest a live bank connection. The separate engineering
audit event confirmed the existing EventBus relay, not this adapter's live
identity permissions or any bank authentication.

## Live Verification: 2026-10-22

The existing bank-connectivity service was queried through its read-only API.
At 00:45:50 UTC it returned HTTP 200, aggregate connectivity `DEGRADED` and
SWIFT readiness `NOT_READY`, without an exact `SGBDBHB2` connector row or an
SGB authentication attestation. These are service-reported observations, not
an attempted bank authentication.

The live `akskoreneet/korenet/sgbd-agent-node` health endpoint was reachable
at 00:45:53 UTC and returned `status: ok` with the SGB node identity. It did not
return an authentication result. Node uptime is not bank-channel authentication.

Result: **live SGB authentication remains unverified**. Completion requires an
approved read-only probe or fresh runtime attestation for the bank-issued
protocol and endpoint, verifying the transport identity and successful bank
authentication. This does not require exposing credentials or transmitting an
instruction. The observations do not establish availability in other systems.

Evidence: [SGB authentication verification receipt](../../Receipts/health/20261022-sgb-auth-verification-a3e642d6.json).