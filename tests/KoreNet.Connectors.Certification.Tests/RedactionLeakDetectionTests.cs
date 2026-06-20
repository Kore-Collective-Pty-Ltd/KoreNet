namespace KoreNet.Connectors.Certification.Tests;

using KoreNet.Ops.Domain.Enums;
using KoreNet.Ops.Domain.Interfaces;
using KoreNet.Ops.Domain.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

public sealed class RedactionLeakDetectionTests
{
    private readonly IConnectorTelemetryStore _store;
    private readonly IConnectorCertificationGate _gate;

    public RedactionLeakDetectionTests()
    {
        _store = new InMemoryConnectorTelemetryStore();
        _gate = new ConnectorCertificationGate(_store, NullLogger<ConnectorCertificationGate>.Instance);
    }

    [Fact]
    public async Task Connector_With_Redaction_Violation_Fails_Certification()
    {
        var connectorId = "test-connector-redaction";

        for (int i = 0; i < 15; i++)
        {
            await _store.RecordExecutionAsync(new ConnectorExecutionRecord
            {
                ConnectorId = connectorId,
                TransactionId = $"txn-{i}",
                Timestamp = DateTimeOffset.UtcNow.AddMinutes(-i),
                Success = i != 5,
                LatencyMs = 150,
                EvidenceComplete = true,
                RetryCorrect = true,
                SlaReported = true,
                SlaAccuracyPercent = 95,
                ResponseDeterministic = true,
                ErrorCode = i == 5 ? "REDACTION_VIOLATION" : null
            });
        }

        var result = await _gate.EvaluateAsync(connectorId);

        Assert.False(result.Passed);
        Assert.Contains(result.FailedChecks,
            c => c.CheckType == CertificationCheckType.REDACTION_COMPLIANCE);
    }

    [Fact]
    public async Task Connector_Without_Redaction_Violations_Passes_Redaction_Check()
    {
        var connectorId = "test-connector-clean";

        for (int i = 0; i < 15; i++)
        {
            await _store.RecordExecutionAsync(new ConnectorExecutionRecord
            {
                ConnectorId = connectorId,
                TransactionId = $"txn-{i}",
                Timestamp = DateTimeOffset.UtcNow.AddMinutes(-i),
                Success = true,
                LatencyMs = 100,
                EvidenceComplete = true,
                RetryCorrect = true,
                SlaReported = true,
                SlaAccuracyPercent = 98,
                ResponseDeterministic = true,
                ErrorCode = null
            });
        }

        var result = await _gate.EvaluateAsync(connectorId);

        var redactionCheck = result.Checks.First(c => c.CheckType == CertificationCheckType.REDACTION_COMPLIANCE);
        Assert.True(redactionCheck.Passed);
    }
}
