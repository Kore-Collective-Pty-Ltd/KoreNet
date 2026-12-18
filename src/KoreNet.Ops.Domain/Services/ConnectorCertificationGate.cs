namespace KoreNet.Ops.Domain.Services;

using KoreNet.Ops.Domain.Enums;
using KoreNet.Ops.Domain.Interfaces;
using KoreNet.Ops.Domain.Models;
using Microsoft.Extensions.Logging;

public sealed class ConnectorCertificationGate : IConnectorCertificationGate
{
    private readonly IConnectorTelemetryStore _telemetryStore;
    private readonly ILogger<ConnectorCertificationGate> _logger;

    public ConnectorCertificationGate(
        IConnectorTelemetryStore telemetryStore,
        ILogger<ConnectorCertificationGate> logger)
    {
        _telemetryStore = telemetryStore;
        _logger = logger;
    }

    public async Task<CertificationResult> EvaluateAsync(string connectorId, CancellationToken ct = default)
    {
        var windowEnd = DateTimeOffset.UtcNow;
        var windowStart = windowEnd.AddHours(-24);

        var records = await _telemetryStore.GetRecordsInWindowAsync(connectorId, windowStart, windowEnd, ct);

        var checks = new List<CertificationCheckResult>
        {
            EvaluateRedactionCompliance(connectorId, records),
            EvaluateEvidenceCompleteness(connectorId, records),
            EvaluateReasonCodeSupport(connectorId, records),
            EvaluateRetryIdempotency(connectorId, records),
            EvaluateTelemetryEmission(connectorId, records),
            EvaluateSlaReporting(connectorId, records)
        };

        var result = new CertificationResult
        {
            ConnectorId = connectorId,
            EvaluatedAt = DateTimeOffset.UtcNow,
            Checks = checks
        };

        _logger.LogInformation(
            "Certification for connector {ConnectorId}: passed={Passed}, failedChecks={FailedCount}",
            connectorId, result.Passed, result.FailedChecks.Count);

        return result;
    }

    private static CertificationCheckResult EvaluateRedactionCompliance(
        string connectorId, IReadOnlyList<ConnectorExecutionRecord> records)
    {
        bool passed = records.Count == 0 || records.All(r => !ContainsRedactionViolation(r));
        return new CertificationCheckResult
        {
            CheckType = CertificationCheckType.REDACTION_COMPLIANCE,
            Passed = passed,
            Details = passed
                ? $"Connector {connectorId}: no redaction violations found in {records.Count} records."
                : $"Connector {connectorId}: redaction violation detected."
        };
    }

    private static CertificationCheckResult EvaluateEvidenceCompleteness(
        string connectorId, IReadOnlyList<ConnectorExecutionRecord> records)
    {
        if (records.Count == 0)
        {
            return new CertificationCheckResult
            {
                CheckType = CertificationCheckType.EVIDENCE_COMPLETENESS,
                Passed = false,
                Details = $"Connector {connectorId}: no execution records found for evidence evaluation."
            };
        }

        double completenessRate = (double)records.Count(r => r.EvidenceComplete) / records.Count;
        bool passed = completenessRate >= 0.95;

        return new CertificationCheckResult
        {
            CheckType = CertificationCheckType.EVIDENCE_COMPLETENESS,
            Passed = passed,
            Details = $"Connector {connectorId}: evidence completeness rate {completenessRate:P1} (minimum 95%)."
        };
    }

    private static CertificationCheckResult EvaluateReasonCodeSupport(
        string connectorId, IReadOnlyList<ConnectorExecutionRecord> records)
    {
        bool hasFailedRecords = records.Any(r => !r.Success);
        bool allFailedHaveErrorCodes = !hasFailedRecords ||
            records.Where(r => !r.Success).All(r => !string.IsNullOrWhiteSpace(r.ErrorCode));

        return new CertificationCheckResult
        {
            CheckType = CertificationCheckType.REASON_CODE_SUPPORT,
            Passed = allFailedHaveErrorCodes,
            Details = allFailedHaveErrorCodes
                ? $"Connector {connectorId}: all failed executions include reason codes."
                : $"Connector {connectorId}: failed executions missing reason codes."
        };
    }

    private static CertificationCheckResult EvaluateRetryIdempotency(
        string connectorId, IReadOnlyList<ConnectorExecutionRecord> records)
    {
        if (records.Count == 0)
        {
            return new CertificationCheckResult
            {
                CheckType = CertificationCheckType.RETRY_IDEMPOTENCY,
                Passed = false,
                Details = $"Connector {connectorId}: no execution records for idempotency evaluation."
            };
        }

        double retryCorrectRate = (double)records.Count(r => r.RetryCorrect) / records.Count;
        bool passed = retryCorrectRate >= 0.99;

        return new CertificationCheckResult
        {
            CheckType = CertificationCheckType.RETRY_IDEMPOTENCY,
            Passed = passed,
            Details = $"Connector {connectorId}: retry correctness rate {retryCorrectRate:P1} (minimum 99%)."
        };
    }

    private static CertificationCheckResult EvaluateTelemetryEmission(
        string connectorId, IReadOnlyList<ConnectorExecutionRecord> records)
    {
        bool passed = records.Count >= 10;
        return new CertificationCheckResult
        {
            CheckType = CertificationCheckType.TELEMETRY_EMISSION,
            Passed = passed,
            Details = passed
                ? $"Connector {connectorId}: {records.Count} telemetry records emitted (minimum 10)."
                : $"Connector {connectorId}: insufficient telemetry records ({records.Count}/10 minimum)."
        };
    }

    private static CertificationCheckResult EvaluateSlaReporting(
        string connectorId, IReadOnlyList<ConnectorExecutionRecord> records)
    {
        if (records.Count == 0)
        {
            return new CertificationCheckResult
            {
                CheckType = CertificationCheckType.SLA_REPORTING,
                Passed = false,
                Details = $"Connector {connectorId}: no records for SLA reporting evaluation."
            };
        }

        double slaReportRate = (double)records.Count(r => r.SlaReported) / records.Count;
        bool passed = slaReportRate >= 0.95;

        return new CertificationCheckResult
        {
            CheckType = CertificationCheckType.SLA_REPORTING,
            Passed = passed,
            Details = $"Connector {connectorId}: SLA reporting rate {slaReportRate:P1} (minimum 95%)."
        };
    }

    private static bool ContainsRedactionViolation(ConnectorExecutionRecord record)
    {
        return record.ErrorCode == "REDACTION_VIOLATION";
    }
}
