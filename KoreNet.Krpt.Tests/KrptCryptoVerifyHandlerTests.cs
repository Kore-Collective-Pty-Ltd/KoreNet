using System.Security.Cryptography;
using System.Text.Json;
using KoreNet.Common.Krpt;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptCryptoVerifyHandlerTests
{
    private sealed class AuditSink : IKrptCryptoVerifyAuditSink
    {
        public List<KrptCryptoVerifyAudit> Events { get; } = [];
        public int FailOnCall { get; init; }
        public Exception? Failure { get; init; }
        public Action? OnPublish { get; init; }
        public Func<KrptCryptoVerifyAudit, CancellationToken, Task>? Publish { get; init; }
        public List<CancellationToken> Tokens { get; } = [];
        public Task PublishAsync(KrptCryptoVerifyAudit audit, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();
            Events.Add(audit);
            Tokens.Add(ct);
            OnPublish?.Invoke();
            if (Events.Count == FailOnCall) throw Failure ?? new IOException("Audit unavailable");
            return Publish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private sealed class RecordingLogger : ILogger<KrptCryptoVerifyHandler>
    {
        public List<string> Entries { get; } = [];
        public Action? OnLog { get; init; }
        public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
        public bool IsEnabled(LogLevel logLevel) => true;
        public void Log<TState>(LogLevel logLevel, EventId eventId, TState state, Exception? exception,
            Func<TState, Exception?, string> formatter)
        {
            OnLog?.Invoke();
            Entries.Add(formatter(state, exception));
        }
    }

    private static KrptEnvelope Envelope() =>
        KrptConformanceTests.EnvelopeFor(KrptConformanceTests.LoadRegistry().Get(KrptCryptoVerifyHandler.Id),
            KrptExecutionMode.Validate) with
        {
            OrganizationId = "test-organization", EntityId = "test-entity",
            CausationId = "test-causation", EvidenceReferences = ["supplied-evidence"],
        };

    private static KrptCryptoVerificationEvidence Evidence(
        KrptEnvelope envelope, byte[]? payload = null, int keySize = 2048,
        HashAlgorithmName? hash = null, RSASignaturePadding? padding = null)
    {
        using var rsa = RSA.Create(keySize);
        payload ??= [0, 255, 128, 13, 10, 32, 0, 42];
        return new(envelope.TriggerId, envelope.KrptId, envelope.CorrelationId, envelope.CausationId,
            envelope.OrganizationId!, envelope.EntityId!, envelope.EvidenceReferences[0],
            KrptCryptoVerifyHandler.SupportedAlgorithm, Convert.ToBase64String(payload),
            Convert.ToBase64String(rsa.ExportSubjectPublicKeyInfo()),
            Convert.ToBase64String(rsa.SignData(payload, hash ?? HashAlgorithmName.SHA256, padding ?? RSASignaturePadding.Pkcs1)));
    }

    private static KrptCryptoVerifyHandler Handler(KrptCryptoVerificationEvidence evidence, AuditSink sink) =>
        new(evidence, sink, NullLogger<KrptCryptoVerifyHandler>.Instance);

    [Theory]
    [InlineData(1)]
    [InlineData(2)]
    public async Task Cancellation_never_exposes_provider_exception_content(int failureCall)
    {
        var envelope = Envelope();
        using var caller = new CancellationTokenSource();
        var sink = new AuditSink
        {
            OnPublish = caller.Cancel,
            FailOnCall = failureCall,
            Failure = new OperationCanceledException("private provider message", new IOException("private inner message"), caller.Token),
        };
        var error = await Record.ExceptionAsync(() => Handler(Evidence(envelope), sink)
            .HandleAsync(envelope, caller.Token).WaitAsync(KrptTestTimeouts.HarnessGuard));
        Assert.NotNull(error);
        Assert.DoesNotContain("private", error.ToString());
        Assert.Null(error.InnerException);
        if (failureCall == 1)
            Assert.Equal(caller.Token, Assert.IsType<OperationCanceledException>(error).CancellationToken);
        else
            Assert.IsType<InvalidOperationException>(error);
        Assert.Equal("CANCELLED", sink.Events[^1].Status);
    }

    [Fact]
    public async Task Catalog_dispatch_verifies_exact_bytes_without_identity_or_trust_claims()
    {
        var envelope = Envelope();
        var evidence = Evidence(envelope);
        var sink = new AuditSink();
        var logger = new RecordingLogger();
        var registry = KrptConformanceTests.LoadRegistry();
        Assert.Equal(KrptBoundary.InternalTruth, registry.Get(KrptCryptoVerifyHandler.Id).Boundary);
        var dispatcher = new KrptDispatcher(registry, [new KrptCryptoVerifyHandler(evidence, sink, logger)]);

        var result = await dispatcher.DispatchAsync(envelope);

        Assert.True(result.Executed);
        Assert.Equal(KrptRefusalReason.None, result.Refusal);
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.True(detail.RootElement.GetProperty("signatureValid").GetBoolean());
        Assert.False(detail.RootElement.GetProperty("identityVerified").GetBoolean());
        Assert.False(detail.RootElement.GetProperty("keyTrusted").GetBoolean());
        Assert.False(detail.RootElement.GetProperty("contextAuthenticated").GetBoolean());
        Assert.Equal(2, sink.Events.Count);
        Assert.Equal("krpt.crypto.verify.started", sink.Events[0].EventType);
        Assert.Equal("krpt.crypto.verify.completed", sink.Events[1].EventType);
        Assert.All(sink.Events, audit =>
        {
            Assert.Equal(envelope.CorrelationId, audit.CorrelationId);
            Assert.Equal(envelope.CausationId, audit.CausationId);
            Assert.Equal(envelope.KrptId, audit.KrptId);
            Assert.Equal(envelope.TriggerId, audit.TriggerId);
            Assert.NotEqual(default, audit.TimestampUtc);
        });
        var output = result.Detail + JsonSerializer.Serialize(sink.Events) + string.Join("", logger.Entries);
        Assert.DoesNotContain(evidence.PayloadBase64, output);
        Assert.DoesNotContain(evidence.SignatureBase64, output);
        Assert.DoesNotContain(evidence.SubjectPublicKeyInfoBase64, output);
        Assert.DoesNotContain(evidence.OrganizationId, output);
        Assert.DoesNotContain(evidence.EntityId, output);
    }

    [Theory]
    [InlineData("payload")]
    [InlineData("signature")]
    [InlineData("key")]
    [InlineData("hash")]
    [InlineData("padding")]
    public async Task Invalid_signature_never_returns_success(string mutation)
    {
        var envelope = Envelope();
        var evidence = Evidence(envelope);
        evidence = mutation switch
        {
            "payload" => evidence with { PayloadBase64 = Convert.ToBase64String([42]) },
            "signature" => evidence with { SignatureBase64 = Convert.ToBase64String(new byte[256]) },
            "key" => evidence with { SubjectPublicKeyInfoBase64 = Evidence(envelope).SubjectPublicKeyInfoBase64 },
            "hash" => Evidence(envelope, hash: HashAlgorithmName.SHA384),
            "padding" => Evidence(envelope, padding: RSASignaturePadding.Pss),
            _ => throw new ArgumentException(nameof(mutation)),
        };
        var sink = new AuditSink();
        var result = await Handler(evidence, sink).HandleAsync(envelope);
        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
        Assert.Equal("INVALID_SIGNATURE", sink.Events[^1].Status);
        Assert.DoesNotContain(sink.Events, audit => audit.EventType.EndsWith(".completed", StringComparison.Ordinal));
    }

    [Theory]
    [InlineData("trigger")]
    [InlineData("domain")]
    [InlineData("krpt")]
    [InlineData("correlation")]
    [InlineData("causation")]
    [InlineData("organization")]
    [InlineData("entity")]
    [InlineData("reference")]
    [InlineData("extra-reference")]
    [InlineData("missing-reference")]
    [InlineData("blank-organization")]
    [InlineData("oversize-entity")]
    [InlineData("boundary")]
    [InlineData("kind")]
    [InlineData("risk")]
    [InlineData("authorization")]
    [InlineData("undefined-kind")]
    [InlineData("undefined-risk")]
    [InlineData("undefined-authorization")]
    public async Task Cross_context_evidence_is_refused(string mutation)
    {
        var envelope = Envelope();
        var evidence = Evidence(envelope);
        envelope = mutation switch
        {
            "trigger" => envelope with { TriggerId = "KRPT.CRYPTO.SIGN" },
            "domain" => envelope with { Domain = "SYSTEM" },
            "krpt" => envelope with { KrptId = "different" },
            "correlation" => envelope with { CorrelationId = "different" },
            "causation" => envelope with { CausationId = null },
            "organization" => envelope with { OrganizationId = "different" },
            "entity" => envelope with { EntityId = "different" },
            "reference" => envelope with { EvidenceReferences = ["different"] },
            "extra-reference" => envelope with { EvidenceReferences = ["supplied-evidence", "extra"] },
            "missing-reference" => envelope with { EvidenceReferences = [] },
            "blank-organization" => envelope with { OrganizationId = " " },
            "oversize-entity" => envelope with { EntityId = new string('a', KrptCryptoVerifyHandler.MaxContextLength + 1) },
            "boundary" => envelope with { Boundary = KrptBoundary.ExternalVerifiedFact },
            "kind" => envelope with { Kind = KrptKind.Command },
            "risk" => envelope with { Risk = KrptRisk.Low },
            "authorization" => envelope with { Authorization = KrptAuthorization.None },
            "undefined-kind" => envelope with { Kind = (KrptKind)999 },
            "undefined-risk" => envelope with { Risk = (KrptRisk)999 },
            "undefined-authorization" => envelope with { Authorization = (KrptAuthorization)999 },
            _ => throw new ArgumentException(nameof(mutation)),
        };
        var sink = new AuditSink();
        var result = await Handler(evidence, sink).HandleAsync(envelope);
        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
        Assert.Equal("CONTEXT_MISMATCH", Assert.Single(sink.Events).Status);
        Assert.Equal("krpt.crypto.verify.failed", sink.Events[0].EventType);
    }

    [Theory]
    [InlineData(KrptExecutionMode.Observe)]
    [InlineData(KrptExecutionMode.Mirror)]
    [InlineData(KrptExecutionMode.Reconcile)]
    [InlineData(KrptExecutionMode.Propose)]
    [InlineData(KrptExecutionMode.ApprovalRequired)]
    [InlineData(KrptExecutionMode.ControlledExecution)]
    [InlineData(KrptExecutionMode.LiveExecution)]
    [InlineData(KrptExecutionMode.EmergencyStop)]
    [InlineData((KrptExecutionMode)(-1))]
    [InlineData((KrptExecutionMode)999)]
    public async Task Only_validate_mode_is_supported(KrptExecutionMode mode)
    {
        var envelope = Envelope() with { ExecutionMode = mode };
        var sink = new AuditSink();
        var result = await Handler(Evidence(envelope), sink).HandleAsync(envelope);
        Assert.False(result.Executed);
        Assert.Equal(mode == KrptExecutionMode.Observe
            ? KrptRefusalReason.ObserveMode : KrptRefusalReason.NotAuthorized, result.Refusal);
        Assert.Equal("UNSUPPORTED_MODE", Assert.Single(sink.Events).Status);
        Assert.Equal("krpt.crypto.verify.failed", sink.Events[0].EventType);
    }

    [Theory]
    [InlineData("PS256")]
    [InlineData("RS512")]
    [InlineData("rs256")]
    [InlineData("none")]
    [InlineData("")]
    [InlineData(null)]
    public async Task Algorithm_is_explicit_and_never_falls_back(string? algorithm)
    {
        var envelope = Envelope();
        var sink = new AuditSink();
        var evidence = Evidence(envelope) with { Algorithm = algorithm! };
        Assert.False((await Handler(evidence, sink).HandleAsync(envelope)).Executed);
        Assert.Equal("UNSUPPORTED_ALGORITHM", Assert.Single(sink.Events).Status);
    }

    [Theory]
    [InlineData("payload-null")]
    [InlineData("payload-malformed")]
    [InlineData("payload-whitespace")]
    [InlineData("payload-large")]
    [InlineData("key-empty")]
    [InlineData("key-null")]
    [InlineData("key-base64")]
    [InlineData("key-truncated")]
    [InlineData("key-large")]
    [InlineData("key-malformed")]
    [InlineData("key-trailing")]
    [InlineData("key-private")]
    [InlineData("key-ec")]
    [InlineData("key-small")]
    [InlineData("signature-empty")]
    [InlineData("signature-short")]
    [InlineData("signature-large")]
    public async Task Malformed_or_unbounded_inputs_fail_closed(string mutation)
    {
        var envelope = Envelope();
        var evidence = Evidence(envelope);
        using var fixtureRsa = RSA.Create(1024);
        using var fixtureEc = ECDsa.Create(ECCurve.NamedCurves.nistP256);
        evidence = mutation switch
        {
            "payload-null" => evidence with { PayloadBase64 = null! },
            "payload-malformed" => evidence with { PayloadBase64 = "not base64" },
            "payload-whitespace" => evidence with { PayloadBase64 = evidence.PayloadBase64 + " " },
            "payload-large" => evidence with { PayloadBase64 = Convert.ToBase64String(new byte[KrptCryptoVerifyHandler.MaxPayloadBytes + 1]) },
            "key-empty" => evidence with { SubjectPublicKeyInfoBase64 = "" },
            "key-null" => evidence with { SubjectPublicKeyInfoBase64 = null! },
            "key-base64" => evidence with { SubjectPublicKeyInfoBase64 = "not base64" },
            "key-truncated" => evidence with { SubjectPublicKeyInfoBase64 = Convert.ToBase64String(Convert.FromBase64String(evidence.SubjectPublicKeyInfoBase64)[..^1]) },
            "key-large" => evidence with { SubjectPublicKeyInfoBase64 = Convert.ToBase64String(new byte[KrptCryptoVerifyHandler.MaxPublicKeyBytes + 1]) },
            "key-malformed" => evidence with { SubjectPublicKeyInfoBase64 = Convert.ToBase64String([1, 2, 3]) },
            "key-trailing" => evidence with { SubjectPublicKeyInfoBase64 = Convert.ToBase64String([.. Convert.FromBase64String(evidence.SubjectPublicKeyInfoBase64), 0]) },
            "key-private" => evidence with { SubjectPublicKeyInfoBase64 = Convert.ToBase64String(fixtureRsa.ExportPkcs8PrivateKey()) },
            "key-ec" => evidence with { SubjectPublicKeyInfoBase64 = Convert.ToBase64String(fixtureEc.ExportSubjectPublicKeyInfo()) },
            "key-small" => Evidence(envelope, keySize: 1024),
            "signature-empty" => evidence with { SignatureBase64 = "" },
            "signature-short" => evidence with { SignatureBase64 = Convert.ToBase64String([1]) },
            "signature-large" => evidence with { SignatureBase64 = Convert.ToBase64String(new byte[KrptCryptoVerifyHandler.MaxSignatureBytes + 1]) },
            _ => throw new ArgumentException(nameof(mutation)),
        };
        var sink = new AuditSink();
        var result = await Handler(evidence, sink).HandleAsync(envelope);
        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
        Assert.Equal("krpt.crypto.verify.failed", sink.Events[^1].EventType);
        var expectedStatus = mutation switch
        {
            "key-malformed" or "key-truncated" or "key-private" or "key-ec" => "INVALID_CRYPTOGRAPHIC_INPUT",
            "key-trailing" or "key-small" or "signature-short" => "INVALID_KEY_OR_SIGNATURE_SIZE",
            _ => "INVALID_INPUT",
        };
        Assert.Equal(expectedStatus, sink.Events[^1].Status);
        Assert.Equal(expectedStatus == "INVALID_INPUT" ? 1 : 2, sink.Events.Count);
        Assert.DoesNotContain(sink.Events, audit => audit.EventType.EndsWith(".completed", StringComparison.Ordinal));
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.False(detail.RootElement.GetProperty("signatureValid").GetBoolean());
        Assert.False(detail.RootElement.GetProperty("keyTrusted").GetBoolean());
        Assert.False(detail.RootElement.GetProperty("contextAuthenticated").GetBoolean());
    }

    [Theory]
    [InlineData(0, 2048)]
    [InlineData(KrptCryptoVerifyHandler.MaxPayloadBytes, 4096)]
    public async Task Empty_and_maximum_payloads_verify_when_explicitly_signed(int payloadSize, int keySize)
    {
        var envelope = Envelope();
        var evidence = Evidence(envelope, new byte[payloadSize], keySize);
        Assert.True((await Handler(evidence, new AuditSink()).HandleAsync(envelope)).Executed);
    }

    [Theory]
    [InlineData(1)]
    [InlineData(2)]
    public async Task Audit_failure_at_start_or_completion_never_returns_success(int failOnCall)
    {
        var envelope = Envelope();
        var raw = new IOException("private-sink", new Exception("private-inner"));
        var sink = new AuditSink { FailOnCall = failOnCall, Failure = raw };
        var logger = new RecordingLogger();
        var error = await Assert.ThrowsAsync<IOException>(() =>
            new KrptCryptoVerifyHandler(Evidence(envelope), sink, logger).HandleAsync(envelope));
        Assert.NotSame(raw, error);
        Assert.Null(error.InnerException);
        Assert.DoesNotContain("private-", error.ToString() + JsonSerializer.Serialize(sink.Events) + string.Join("", logger.Entries));
        Assert.Equal(failOnCall, sink.Events.Count);
    }

    [Fact]
    public async Task Audit_cryptographic_exception_is_not_swallowed_or_retried()
    {
        var envelope = Envelope();
        var evidence = Evidence(envelope) with { SignatureBase64 = Convert.ToBase64String([1]) };
        var failure = new CryptographicException("private-sink", new Exception("private-inner"));
        var sink = new AuditSink { FailOnCall = 2, Failure = failure };
        var thrown = await Assert.ThrowsAsync<CryptographicException>(() => Handler(evidence, sink).HandleAsync(envelope));
        Assert.NotSame(failure, thrown);
        Assert.Null(thrown.InnerException);
        Assert.DoesNotContain("private-", thrown.ToString());
        Assert.Equal(2, sink.Events.Count);
    }

    [Theory]
    [InlineData(1, false)]
    [InlineData(2, false)]
    [InlineData(1, true)]
    public async Task Logger_failure_attempts_redacted_failure_audit_and_never_returns_success(int failOnCall, bool sinkFails)
    {
        var calls = 0;
        var logger = new RecordingLogger
        {
            OnLog = () =>
            {
                if (++calls == failOnCall) throw new IOException("private-logger", new Exception("private-inner"));
            },
        };
        var sink = new AuditSink
        {
            FailOnCall = sinkFails ? 1 : 0,
            Failure = new IOException("private-sink", new Exception("private-inner")),
        };
        var envelope = Envelope();
        var error = await Record.ExceptionAsync(() =>
            new KrptCryptoVerifyHandler(Evidence(envelope), sink, logger).HandleAsync(envelope));
        Assert.NotNull(error);
        Assert.Null(error.InnerException);
        Assert.DoesNotContain("private-", error.ToString() + JsonSerializer.Serialize(sink.Events) + string.Join("", logger.Entries));
        Assert.Equal(failOnCall, sink.Events.Count);
        var failure = sink.Events[^1];
        Assert.Equal("krpt.crypto.verify.failed", failure.EventType);
        Assert.Equal("LOGGING_FAILED", failure.Status);
        Assert.Equal("High", failure.Severity);
        Assert.Equal(envelope.CorrelationId, failure.CorrelationId);
        Assert.Equal(envelope.CausationId, failure.CausationId);
        Assert.DoesNotContain(sink.Events, audit => audit.Status == "SIGNATURE_VALID_FOR_SUPPLIED_BYTES");
    }

    [Theory]
    [InlineData("krpt.crypto.verify.started")]
    [InlineData("krpt.crypto.verify.completed")]
    public async Task Uncooperative_normal_sink_is_bounded_by_caller_cancellation(string eventType)
    {
        using var caller = new CancellationTokenSource();
        var entered = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        var pending = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        var sink = new AuditSink
        {
            Publish = (audit, _) =>
            {
                if (audit.EventType != eventType) return Task.CompletedTask;
                entered.TrySetResult(true);
                return pending.Task;
            },
        };
        var envelope = Envelope();
        var operation = Handler(Evidence(envelope), sink).HandleAsync(envelope, caller.Token);
        try
        {
            await entered.Task.WaitAsync(KrptTestTimeouts.HarnessGuard);
            caller.Cancel();
            var error = await Assert.ThrowsAsync<OperationCanceledException>(() => operation.WaitAsync(KrptTestTimeouts.HarnessGuard));
            Assert.Equal(caller.Token, error.CancellationToken);
            Assert.Null(error.InnerException);
            Assert.False(pending.Task.IsCompleted);
            Assert.Equal("CANCELLED", sink.Events[^1].Status);
            Assert.Equal(envelope.CorrelationId, sink.Events[^1].CorrelationId);
            Assert.NotEqual(caller.Token, sink.Tokens[^1]);
            Assert.True(sink.Tokens[^1].CanBeCanceled);
            Assert.False(sink.Tokens[^1].IsCancellationRequested);
        }
        finally
        {
            pending.TrySetResult(true);
        }
    }

    [Theory]
    [InlineData("")]
    [InlineData(null)]
    [InlineData(" ")]
    public async Task Missing_correlation_is_rejected_before_processing(string? correlation)
    {
        var envelope = Envelope();
        var sink = new AuditSink();
        await Assert.ThrowsAsync<ArgumentException>(() => Handler(Evidence(envelope), sink)
            .HandleAsync(envelope with { CorrelationId = correlation! }));
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task Oversized_audit_metadata_is_not_logged()
    {
        var envelope = Envelope();
        var sink = new AuditSink();
        var logger = new RecordingLogger();
        var handler = new KrptCryptoVerifyHandler(Evidence(envelope), sink, logger);
        await Assert.ThrowsAsync<ArgumentException>(() => handler.HandleAsync(envelope with
        {
            CausationId = new string('a', KrptCryptoVerifyHandler.MaxContextLength + 1),
        }));
        Assert.Empty(sink.Events);
        Assert.Empty(logger.Entries);
    }

    [Fact]
    public void Dependencies_are_mandatory()
    {
        var evidence = Evidence(Envelope());
        Assert.Throws<ArgumentNullException>(() => Handler(evidence, null!));
        Assert.Throws<ArgumentNullException>(() => Handler(null!, new AuditSink()));
        Assert.Throws<ArgumentNullException>(() => new KrptCryptoVerifyHandler(evidence, new AuditSink(), null!));
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task Cancellation_never_returns_success(bool cancelDuringAudit)
    {
        var envelope = Envelope();
        using var cancellation = new CancellationTokenSource();
        var sink = new AuditSink { OnPublish = cancelDuringAudit ? cancellation.Cancel : null };
        if (!cancelDuringAudit) cancellation.Cancel();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => Handler(Evidence(envelope), sink)
            .HandleAsync(envelope, cancellation.Token));
        Assert.DoesNotContain(sink.Events, audit => audit.EventType.EndsWith(".completed", StringComparison.Ordinal));
        if (cancelDuringAudit)
        {
            Assert.Equal("krpt.crypto.verify.failed", sink.Events[^1].EventType);
            Assert.Equal("CANCELLED", sink.Events[^1].Status);
        }
    }
}