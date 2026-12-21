# Standard Bank SFTP Module Configuration

**Status:** Implementation complete; bank-specific production configuration pending
Standard Bank onboarding evidence.

## Implemented components

- `KoreSshDelivery.Module` performs actual SSH.NET connection, upload, download,
  directory and delivery-status operations.
- `Modules.Core.Transports.SftpTransportConnector` adapts the real delivery service to
  KoreNet's connector contract.
- SSH authentication is mandatory. Anonymous/`none` authentication is rejected.
- The Standard Bank server host key must be pinned through
  `expectedHostKeySha256`; absence of a pin fails before connection.
- Upload overwrite is prohibited for bank instruction files.
- PGP-armoured payload validation can be required per bank profile.
- Dispatch success and delivery IDs come only from the real SSH delivery service.
- Receipt status is `TRANSPORT_DELIVERED` only after the delivery service records a
  completed upload. This is transport evidence, not bank processing or settlement.
- LICK signing/verification and reconciliation event emission are required injected
  services. Missing services fail closed.

## Runtime construction

The production composition root must construct `SftpTransportConnector` with:

1. `ISshDeliveryService`: `KoreSshDelivery.Module.Services.SshDeliveryService`.
2. `ISftpPayloadSigner`: Key Vault/Workload Identity-backed LICK signer.
3. `ISftpReconciliationSink`: Service Bus transactional/outbox event publisher.
4. `SftpTransportOptions`: bank/environment-specific connection and policy.

## Bank input mapping

| Standard Bank input | Module field |
|---|---|
| SFTP hostname | `SshConnectionConfig.Host` |
| SFTP port | `SshConnectionConfig.Port` |
| Service username | `SshConnectionConfig.Username` |
| Authentication method | `SshConnectionConfig.AuthMethod` |
| Private key from Key Vault | `SshConnectionConfig.PrivateKey` at runtime only |
| Private-key passphrase | `SshConnectionConfig.Passphrase` at runtime only |
| SSH SHA-256 host-key fingerprint | `Metadata["expectedHostKeySha256"]` |
| Connection timeout | `SshConnectionConfig.TimeoutSeconds` |
| Bank outbound directory/file name | Dispatch metadata `remotePath` |
| Require PGP | `SftpTransportOptions.RequirePgp` |
| Permit directory creation | `SftpTransportOptions.CreateDirectories` |
| Bank-approved file permissions | `SftpTransportOptions.FilePermissions` |
| KoreID/correlation identity | Dispatch metadata `koreId` |

Secrets and private keys must be resolved in memory from Key Vault through Workload
Identity. They must not appear in manifests, logs, source, Teams, email or this file.

## Required adjacent services

SFTP transport alone does not make the bank route complete. Production requires:

- PGP signing/encryption service using bank-approved keys and algorithms;
- bank file-format generator and schema validator;
- deterministic file naming and idempotency registry;
- transactional outbox before dispatch;
- inbound directory watcher for ACK/rejection/statement files;
- immutable raw-file evidence store and hash manifest;
- acknowledgement parser and durable deduplication;
- ledger/statement synchronization and high-watermark persistence;
- Service Bus events, dead-letter handling and replay tooling;
- Teams incident routing and SFTP/event silence detection;
- dashboards for upload, bank receipt, processing ACK, reconciliation and exceptions;
- backup, failover and no-resend-on-unknown runbook.

## UAT gates

The module may be configured in UAT only after Standard Bank provides the authenticated
host-key fingerprint and key-registration confirmation. Required tests:

1. Correct pinned host key connects; a different key is rejected.
2. Missing authentication, host-key pin or remote path fails closed.
3. Plaintext is rejected when PGP is required.
4. A temporary/partial upload is never presented as a completed bank file.
5. Duplicate file/idempotency attempt does not overwrite the original.
6. Timeout after upload produces `UNKNOWN` until remote status is reconciled; no resend.
7. Bank ACK and rejection files are correlated to the exact dispatch/file/hash.
8. Pod restart preserves dispatch/outbox and inbound high-watermark state.
9. Service Bus outage preserves events in the outbox and drains after recovery.
10. Bank-observed file receipt, rejection and statement cases reconcile exactly.

## Production gate

Production remains disabled until Standard Bank signs the SFTP/UAT certification pack,
the deployment uses an immutable signed image digest, and an authorized human executes
the applicable PNR-approved runbook. The module does not submit bank instructions by
itself.