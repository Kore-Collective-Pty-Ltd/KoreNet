using System.Security.Cryptography;
using System.Text.Json;
using KoreNet.Common.Krpt;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptCryptoSignatureFailureHandlerTests
{
    [Fact]
    public async Task CanonicalObserveDefaultRemainsClosedAndExplicitValidationDispatches()
    {
        var (producer, result) = await VerifyAsync(false);
        var registry = KrptConformanceTests.LoadRegistry();
        Assert.True(registry.TryGet(KrptCryptoSignatureFailureHandler.Id, out var spec));
        Assert.Equal(KrptExecutionMode.Observe, spec.Mode);
        var dispatcher = new KrptDispatcher(registry, [Handler(producer, result, new AuditSink())]);
        var target = Target(producer, result);
        Assert.Equal(KrptRefusalReason.ObserveMode,
            (await dispatcher.DispatchAsync(target with { ExecutionMode = spec.Mode })).Refusal);
        Assert.True((await dispatcher.DispatchAsync(target)).Executed);
    }

    [Fact]
    public async Task RealVerifierInvalidSignatureProducesAnAuditOnlyClassification()
    {
        var (producer, result) = await VerifyAsync(false);
        var sink = new AuditSink();
        var response = await Handler(producer, result, sink).HandleAsync(Target(producer, result));
        Assert.True(response.Executed);
        using var detail = JsonDocument.Parse(response.Detail!);
        Assert.True(detail.RootElement.GetProperty("signatureFailureObserved").GetBoolean());
        Assert.False(detail.RootElement.GetProperty("producerAuthenticated").GetBoolean());
        Assert.False(detail.RootElement.GetProperty("enforcementExecuted").GetBoolean());
        var audit = Assert.Single(sink.Audits);
        Assert.Equal("VERIFIER_SIGNATURE_FAILURE_RECORDED", audit.Status);
        Assert.Equal(producer.KrptId, audit.CausationId);
    }

    [Fact]
    public async Task AValidSignatureIsNotClassifiedAsAFailure()
    {
        var (producer, result) = await VerifyAsync(true);
        var response = await Handler(producer, result, new AuditSink()).HandleAsync(Target(producer, result));
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, response.Refusal);
    }

    [Theory]
    [InlineData("INVALID_INPUT")]
    [InlineData("INVALID_CRYPTOGRAPHIC_INPUT")]
    [InlineData("INVALID_KEY_OR_SIGNATURE_SIZE")]
    [InlineData("UNSUPPORTED_MODE")]
    [InlineData("CANCELLED")]
    [InlineData("LOGGING_FAILED")]
    [InlineData("VERIFICATION_ERROR")]
    public async Task OtherProducerFailuresDoNotAssertInvalidSignature(string status)
    {
        var (producer, result) = await VerifyAsync(false);
        var response = await Handler(producer, result with { Status = status }, new AuditSink())
            .HandleAsync(Target(producer, result));
        Assert.False(response.Executed);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, response.Refusal);
    }

    [Theory]
    [InlineData("tenant")]
    [InlineData("entity")]
    [InlineData("correlation")]
    [InlineData("causation")]
    [InlineData("event")]
    [InlineData("evidence")]
    [InlineData("timestamp")]
    public async Task UnboundProducerEvidenceIsRefused(string field)
    {
        var (producer, result) = await VerifyAsync(false);
        var target = Target(producer, result);
        target = field switch
        {
            "tenant" => target with { OrganizationId = "other-tenant" },
            "entity" => target with { EntityId = "other-entity" },
            "correlation" => target with { CorrelationId = Guid.NewGuid().ToString() },
            "causation" => target with { CausationId = Guid.NewGuid().ToString() },
            "event" => target with { SourceEventId = Guid.NewGuid().ToString() },
            "evidence" => target with { EvidenceReferences = ["other-evidence"] },
            _ => target with { CreatedAt = result.TimestampUtc.AddTicks(-1) },
        };
        Assert.Equal(KrptRefusalReason.EvidenceMismatch,
            (await Handler(producer, result, new AuditSink()).HandleAsync(target)).Refusal);
    }

    [Theory]
    [InlineData(KrptExecutionMode.Observe)]
    [InlineData(KrptExecutionMode.LiveExecution)]
    [InlineData(KrptExecutionMode.ControlledExecution)]
    public async Task NonValidationModesCannotRun(KrptExecutionMode mode)
    {
        var (producer, result) = await VerifyAsync(false);
        Assert.False((await Handler(producer, result, new AuditSink())
            .HandleAsync(Target(producer, result) with { ExecutionMode = mode })).Executed);
    }

    [Fact]
    public async Task AuditFailureCannotReturnSuccess()
    {
        var (producer, result) = await VerifyAsync(false);
        await Assert.ThrowsAsync<IOException>(() => Handler(producer, result, new AuditSink(true))
            .HandleAsync(Target(producer, result)));
    }

    private static KrptCryptoSignatureFailureHandler Handler(KrptEnvelope producer, KrptCryptoVerifyAudit result, AuditSink sink) =>
        new(producer, result, sink, NullLogger<KrptCryptoSignatureFailureHandler>.Instance);

    private static KrptEnvelope Target(KrptEnvelope producer, KrptCryptoVerifyAudit result) => producer with
    {
        TriggerId = KrptCryptoSignatureFailureHandler.Id, Kind = KrptKind.Alert,
        KrptId = Guid.NewGuid().ToString(), IdempotencyKey = Guid.NewGuid().ToString(),
        CausationId = producer.KrptId, SourceEventId = producer.KrptId, CreatedAt = result.TimestampUtc,
    };

    private static async Task<(KrptEnvelope, KrptCryptoVerifyAudit)> VerifyAsync(bool valid)
    {
        using var rsa = RSA.Create(2048);
        byte[] payload = [1, 2, 3];
        var signature = rsa.SignData(payload, HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1);
        if (!valid)
            signature[0] ^= 1;
        var producer = new KrptEnvelope
        {
            TriggerId = KrptCryptoVerifyHandler.Id, Domain = "CRYPTO", Kind = KrptKind.Event,
            KrptId = Guid.NewGuid().ToString(), CorrelationId = Guid.NewGuid().ToString(),
            IdempotencyKey = Guid.NewGuid().ToString(), Version = "1.0.0",
            Risk = KrptRisk.Critical, Authorization = KrptAuthorization.Service,
            ExecutionMode = KrptExecutionMode.Validate, Boundary = KrptBoundary.InternalTruth,
            OrganizationId = "isolated-tenant", EntityId = "isolated-entity", EvidenceReferences = ["test-evidence"],
            AuditClassification = "SECURITY", DataClassification = "RESTRICTED", CreatedAt = DateTimeOffset.UtcNow,
        };
        var evidence = new KrptCryptoVerificationEvidence(producer.TriggerId, producer.KrptId, producer.CorrelationId,
            producer.CausationId, producer.OrganizationId, producer.EntityId, "test-evidence", "RS256",
            Convert.ToBase64String(payload), Convert.ToBase64String(rsa.ExportSubjectPublicKeyInfo()), Convert.ToBase64String(signature));
        var sink = new AuditSink();
        await new KrptCryptoVerifyHandler(evidence, sink, NullLogger<KrptCryptoVerifyHandler>.Instance).HandleAsync(producer);
        return (producer, sink.Audits.Last());
    }

    private sealed class AuditSink(bool fail = false) : IKrptCryptoVerifyAuditSink
    {
        public List<KrptCryptoVerifyAudit> Audits { get; } = [];
        public Task PublishAsync(KrptCryptoVerifyAudit audit, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();
            if (fail)
                throw new IOException("Isolated audit transport failed.");
            Audits.Add(audit);
            return Task.CompletedTask;
        }
    }
}