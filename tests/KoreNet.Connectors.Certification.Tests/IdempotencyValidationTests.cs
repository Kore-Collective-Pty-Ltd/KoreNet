namespace KoreNet.Connectors.Certification.Tests;

using KoreNet.Ops.Domain.Enums;
using KoreNet.Ops.Domain.Interfaces;
using KoreNet.Ops.Domain.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

public sealed class IdempotencyValidationTests
{
    private readonly IConnectorTelemetryStore _store;
    private readonly IConnectorCertificationGate _gate;

    public IdempotencyValidationTests()
    {
        _store = new InMemoryConnectorTelemetryStore();
        _gate = new ConnectorCertificationGate(_store, NullLogger<ConnectorCertificationGate>.Instance);
    }

    [Fact]
    public async Task Connector_With_Poor_Retry_Correctness_Fails_Idempotency_Check()
    {
        var connectorId = "test-connector-bad-retry";

        for (int i = 0; i < 20; i++)
        {
            await _store.RecordExecutionAsync(new ConnectorExecutionRecord
            {
                ConnectorId = connectorId,
                TransactionId = $"txn-{i}",
                Timestamp = DateTimeOffset.UtcNow.AddMinutes(-i),
                Success = true,
                LatencyMs = 200,
                EvidenceComplete = true,
                RetryCorrect = i % 5 != 0,
                SlaReported = true,
                SlaAccuracyPercent = 95,
                ResponseDeterministic = true,
                ErrorCode = null
            });
        }

        var result = await _gate.EvaluateAsync(connectorId);

        var idempotencyCheck = result.Checks.First(c => c.CheckType == CertificationCheckType.RETRY_IDEMPOTENCY);
        Assert.False(idempotencyCheck.Passed);
    }

    [Fact]
    public async Task Connector_With_Perfect_Retry_Correctness_Passes_Idempotency_Check()
    {
        var connectorId = "test-connector-good-retry";

        for (int i = 0; i < 20; i++)
        {
            await _store.RecordExecutionAsync(new ConnectorExecutionRecord
            {
                ConnectorId = connectorId,
                TransactionId = $"txn-{i}",
                Timestamp = DateTimeOffset.UtcNow.AddMinutes(-i),
                Success = true,
                LatencyMs = 150,
                EvidenceComplete = true,
                RetryCorrect = true,
                SlaReported = true,
                SlaAccuracyPercent = 97,
                ResponseDeterministic = true,
                ErrorCode = null
            });
        }

        var result = await _gate.EvaluateAsync(connectorId);

        var idempotencyCheck = result.Checks.First(c => c.CheckType == CertificationCheckType.RETRY_IDEMPOTENCY);
        Assert.True(idempotencyCheck.Passed);
    }
}
