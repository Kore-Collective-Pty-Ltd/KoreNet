# System Clearance Certificate (SCC) and System Invalidation Record (SIR) Runbook

Version: 7.7.77.7.7

## Overview

This runbook provides operational guidance for the System Clearance Certificate (SCC) and System Invalidation Record (SIR) infrastructure within the KoreNet GAPA (Global Available Pending Attribution) system.

SCC is an immutable certificate issued when GAPA terminal success is achieved. SIR is an append-only record emitted when post-release regression is detected.

## Architecture

### Components

The SCC/SIR infrastructure consists of the following components:

1. **SystemClearanceCertificateService**: Issues and manages SCC certificates
2. **SystemInvalidationRecordService**: Emits and manages SIR records
3. **SystemClearanceCertificateController**: API endpoints for SCC/SIR operations
4. **SystemClearanceCertificateEntity**: Database entity for SCC storage
5. **SystemInvalidationRecordEntity**: Database entity for SIR storage

### Data Flow

```
GAPA Terminal Success → SCC Issuance → Multi-Signature → Sealing → Storage
                                                              ↓
                                                    Optional Chain Anchor
                                                              ↓
Post-Release Watchdog → Anomaly Detection → SIR Emission → SCC Invalidation
```

## Terminal Success Conditions

SCC is only issued when ALL of the following conditions are met:

| Condition | Required Value |
|-----------|----------------|
| governance | RELEASED |
| attribution | CUSTOMER_AVAILABLE |
| posting | POSTED_REALTIME |
| acknowledgement | ACKNOWLEDGED |
| fundState.visible | true |
| fundState.available | true |
| fundState.spendable | true |
| constraints.utilisationCap | NONE |
| constraints.complianceHold | NONE |
| constraints.creditAuthority | SATISFIED |

## Certificate ID Format

Certificate IDs are deterministically generated using the following formula:

```
SCC-GAPA-{base32(sha256(globalOperationId|ledgerId|accountId|issuedAt))[0:16]}
```

Example: `SCC-GAPA-ABCD1234EFGH5678`

## API Endpoints

### SCC Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/certificates/system/{certificateId}` | Get certificate by ID |
| GET | `/api/certificates/system/by-operation/{globalOperationId}` | Get certificate by operation |
| GET | `/api/certificates/system/{certificateId}/verify` | Verify certificate integrity |
| GET | `/api/certificates/system/{certificateId}.vc.json` | Export as W3C VC |
| GET | `/api/certificates/system/{certificateId}.jws` | Export as JWS |
| GET | `/api/certificates/system/{certificateId}/anchor` | Get chain anchor info |

### SIR Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/invalidations/by-certificate/{certificateId}` | Get invalidations by certificate |
| GET | `/api/invalidations/{invalidationId}` | Get invalidation by ID |
| GET | `/api/invalidations/{invalidationId}/verify` | Verify invalidation integrity |

## Operational Procedures

### Verifying a Certificate

To verify a certificate's integrity:

```bash
curl -X GET "https://api.korenet.cloud/api/certificates/system/SCC-GAPA-ABCD1234EFGH5678/verify" \
  -H "Authorization: Bearer $TOKEN"
```

Expected response for valid certificate:

```json
{
  "valid": true,
  "certificateId": "SCC-GAPA-ABCD1234EFGH5678",
  "systemSignatureValid": true,
  "lickSignatureValid": true,
  "sentinelSignatureValid": true,
  "hashChainValid": true,
  "sealed": true,
  "invalidated": false,
  "verifiedAt": "2024-12-19T12:00:00Z"
}
```

### Checking for Invalidations

To check if a certificate has been invalidated:

```bash
curl -X GET "https://api.korenet.cloud/api/invalidations/by-certificate/SCC-GAPA-ABCD1234EFGH5678" \
  -H "Authorization: Bearer $TOKEN"
```

### Exporting Certificate as W3C VC

```bash
curl -X GET "https://api.korenet.cloud/api/certificates/system/SCC-GAPA-ABCD1234EFGH5678.vc.json" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Accept: application/vc+ld+json"
```

### Exporting Certificate as JWS

```bash
curl -X GET "https://api.korenet.cloud/api/certificates/system/SCC-GAPA-ABCD1234EFGH5678.jws" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Accept: application/jose"
```

## SIR Reason Codes

When a SIR is emitted, it includes one of the following reason codes:

| Reason Code | Description | Severity |
|-------------|-------------|----------|
| LEDGER_BUCKET_CHANGED | Ledger bucket reclassified after release | CRITICAL |
| COMPLIANCE_FLAG_REINTRODUCED | Compliance hold reapplied after release | CRITICAL |
| UTILISATION_CAP_APPLIED | Utilisation cap applied after release | HIGH |
| POSTING_REVERSED | Posting reversed after release | CRITICAL |
| CORRESPONDENT_REJECTED | Correspondent bank rejected after release | CRITICAL |

## Monitoring and Alerting

### Key Metrics

Monitor the following metrics for SCC/SIR operations:

1. **scc_issuance_total**: Total number of SCC certificates issued
2. **scc_issuance_failures**: Number of failed SCC issuance attempts
3. **scc_verification_total**: Total number of certificate verifications
4. **sir_emission_total**: Total number of SIR records emitted
5. **sir_by_reason_code**: SIR emissions grouped by reason code

### Alert Conditions

Configure alerts for the following conditions:

| Alert | Condition | Severity |
|-------|-----------|----------|
| SCC Issuance Failure Rate | > 1% failures in 5 minutes | WARNING |
| SIR Emission Spike | > 10 SIRs in 1 hour | CRITICAL |
| Signature Verification Failure | Any signature verification failure | CRITICAL |
| Chain Anchor Failure | Anchor submission failure | WARNING |

## Troubleshooting

### Certificate Not Found

If a certificate cannot be found:

1. Verify the certificate ID format is correct (SCC-GAPA-{16 chars})
2. Check if the GAPA operation completed successfully
3. Verify the globalOperationId using the by-operation endpoint
4. Check audit logs for issuance attempts

### Signature Verification Failure

If signature verification fails:

1. Check if the signing keys are correctly configured
2. Verify the LICK service is operational
3. Check for key rotation events
4. Review audit logs for signing operations

### Invalidation Not Triggering

If SIR is not being emitted when expected:

1. Verify the PostReleaseIntegrityMonitor is running
2. Check if the anomaly detection thresholds are configured correctly
3. Review the watchdog logs for anomaly detection events
4. Verify the SCC exists and is not already invalidated

### Chain Anchor Failure

If chain anchoring fails:

1. Verify KoreChain client configuration
2. Check network connectivity to the blockchain
3. Verify API key and authentication
4. Review anchor submission logs

## Security Considerations

### Immutability

SCC and SIR records are immutable. There are NO update or delete operations available. This is by design to ensure audit trail integrity.

### Signature Keys

The following signing keys are used:

1. **KORENET-SYSTEM**: System-level signature key
2. **KORENET-LICK**: LICK service signature key
3. **KORENET-SENTINEL**: Sentinel service signature key

All keys are stored in Azure Key Vault (korenet-kv) and rotated according to security policy.

### Access Control

All SCC/SIR endpoints require authentication via:

1. **Bearer Token**: JWT token for external API access
2. **LICK Signature**: HMAC signature for internal service communication

## Recovery Procedures

### Manual SIR Emission

In case automatic SIR emission fails, a manual emission can be triggered:

1. Identify the certificate ID and reason for invalidation
2. Use the internal SIR emission API (requires elevated privileges)
3. Verify the SIR was emitted and certificate marked as invalidated
4. Document the manual intervention in the incident log

### Certificate Reissuance

Certificates cannot be reissued for the same operation due to idempotency. If a certificate needs to be "replaced":

1. The original certificate remains in the system (marked as invalidated if applicable)
2. A new GAPA operation must be initiated with a new globalOperationId
3. The new operation will generate a new certificate upon terminal success

## Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| KORENET_SCC_ANCHOR_ENABLED | Enable chain anchoring | false |
| KORENET_SCC_ANCHOR_NETWORK | Blockchain network | ethereum-mainnet |
| KORECHAIN_ENDPOINT | KoreChain API endpoint | https://korechain.korenet.cloud |
| KORECHAIN_API_KEY | KoreChain API key | (from Key Vault) |

### Service Registration

SCC/SIR services are registered in `Common.Fabric/DependencyInjection.cs`:

```csharp
services.AddScoped<ISystemClearanceCertificateService, SystemClearanceCertificateService>();
services.AddScoped<ISystemInvalidationRecordService, SystemInvalidationRecordService>();
```

## Related Documentation

- [GAPA Operations API](./GapaOperationsController.cs)
- [Post-Release Integrity Monitor](./PostReleaseIntegrityMonitor.cs)
- [OpenAPI Specification](./openapi-scc-sir.yaml)
- [KoreNet GAPA Suite Documentation](../../../docs/GAPA.md)

## Version History

| Version | Date | Changes |
|---------|------|---------|
| 7.7.77.7.7 | 2024-12-19 | Initial release of SCC/SIR infrastructure |

## Support

For issues with SCC/SIR operations:

1. Check this runbook for troubleshooting steps
2. Review audit logs in Sentinel
3. Contact KoreNet Operations: ops@korenet.cloud
4. Escalate to KoreNet Engineering if required
