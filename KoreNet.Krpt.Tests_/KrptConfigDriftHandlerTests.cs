using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptConfigDriftHandlerTests
{
    private sealed class AuditSink : IKrptConfigDriftAuditSink
    {
        public List<KrptConfigDriftAudit> Events { get; } = [];
        public int FailOnCall { get; init; }
        public CancellationTokenSource? CancelOnStart { get; init; }
        public Func<KrptConfigDriftAudit, Task>? OnPublish { get; init; }
        public Task PublishAsync(KrptConfigDriftAudit audit, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();
            if (Events.Count + 1 == FailOnCall) throw new IOException("private-secret-audit-error");
            Events.Add(audit);
            if (audit.EventType.EndsWith(".started", StringComparison.Ordinal)) CancelOnStart?.Cancel();
            return OnPublish?.Invoke(audit) ?? Task.CompletedTask;
        }
    }

    private static KrptEnvelope Envelope() => KrptConformanceTests.EnvelopeFor(
        KrptConformanceTests.LoadRegistry().Get(KrptConfigDriftHandler.Id), KrptExecutionMode.Validate) with
    {
        OrganizationId = "tenant-one", EntityId = "configuration-one",
        CausationId = "058f7482-69ca-40b1-8f97-98b18f34fbb5",
        EvidenceReferences = ["baseline-one", "observed-one"],
    };

    private static KrptConfigDriftEvidence Evidence(KrptEnvelope envelope, string baseline = "{}", string observed = "{}") => new(
        envelope.CorrelationId, envelope.KrptId, envelope.CausationId,
        new(baseline, "baseline-one", "supplied-baseline", envelope.OrganizationId!, envelope.EntityId!, envelope.CreatedAt.AddMinutes(-2)),
        new(observed, "observed-one", "supplied-observation", envelope.OrganizationId!, envelope.EntityId!, envelope.CreatedAt.AddMinutes(-1)));

    [Theory]
    [InlineData("{}", "{}", 0, 0, 0)]
    [InlineData("{\"b\":2,\"a\":\"x\"}", "{\"a\":\"\\u0078\",\"b\":2}", 0, 0, 0)]
    [InlineData("{\"a\":null}", "{\"b\":null}", 1, 1, 0)]
    [InlineData("{\"a\":[1,2]}", "{\"a\":[2,1,3]}", 1, 0, 2)]
    [InlineData("{\"a\":[1,2,3]}", "{\"a\":[1]}", 0, 2, 0)]
    [InlineData("{\"a\":{\"b\":1}}", "{\"a\":null}", 0, 0, 1)]
    [InlineData("{\"a\":1,\"b\":true}", "{\"a\":\"1\",\"b\":false}", 0, 0, 2)]
    [InlineData("{\"a\":1}", "{\"a\":1.0}", 0, 0, 1)]
    [InlineData("{\"a\":-0}", "{\"a\":0}", 0, 0, 1)]
    [InlineData("{\"a\":1e0}", "{\"a\":1E0}", 0, 0, 1)]
    [InlineData("{\"a\":1e9999}", "{\"a\":2e9999}", 0, 0, 1)]
    [InlineData("{\"\\uD83D\\uDE00\":\"\\uD83D\\uDE00\"}", "{\"\\ud83d\\ude00\":\"\\ud83d\\ude00\"}", 0, 0, 0)]
    [InlineData("{\"a\":9007199254740992}", "{\"a\":9007199254740993}", 0, 0, 1)]
    [InlineData("{\"a\":1e9999}", "{\"a\":1e9999}", 0, 0, 0)]
    [InlineData("{\"A\":1}", "{\"a\":1}", 1, 1, 0)]
    [InlineData("{}", "{\"a\":{\"b\":[1,2]}}", 1, 0, 0)]
    public async Task Comparison_is_deterministic_and_reports_only_supplied_divergence(
        string baseline, string observed, int added, int removed, int changed)
    {
        var envelope = Envelope();
        var sink = new AuditSink();
        var handler = new KrptConfigDriftHandler(Evidence(envelope, baseline, observed), sink);
        var dispatcher = new KrptDispatcher(KrptConformanceTests.LoadRegistry(), [handler]);
        var result = await dispatcher.DispatchAsync(envelope);
        Assert.True(result.Executed);
        Assert.Equal(result, await handler.HandleAsync(envelope));
        using var details = JsonDocument.Parse(result.Detail!);
        Assert.Equal(added, details.RootElement.GetProperty("added").GetInt32());
        Assert.Equal(removed, details.RootElement.GetProperty("removed").GetInt32());
        Assert.Equal(changed, details.RootElement.GetProperty("changed").GetInt32());
        Assert.Equal(added + removed + changed > 0, details.RootElement.GetProperty("divergent").GetBoolean());
        Assert.False(details.RootElement.GetProperty("trustedProductionDriftVerified").GetBoolean());
        Assert.Equal("caller-supplied-unverified", details.RootElement.GetProperty("provenance").GetString());
        Assert.All(sink.Events, audit =>
        {
            Assert.Equal(envelope.CorrelationId, audit.CorrelationId);
            Assert.Equal(envelope.CausationId, audit.CausationId);
            Assert.Equal(KrptConfigDriftHandler.Id, audit.TriggerId);
            Assert.Equal(TimeSpan.Zero, audit.TimestampUtc.Offset);
        });
    }

    [Theory]
    [InlineData("{\"private-secret\":1,\"private-secret\":2}")]
    [InlineData("{\"a\":{\"x\":1,\"\\u0078\":2}}")]
    [InlineData("{\"a\":[{\"x\":1,\"x\":1}]}")]
    [InlineData("{\"a\":1,}")]
    [InlineData("{/*private-secret*/\"a\":1}")]
    [InlineData("{\"a\":NaN}")]
    [InlineData("{\"a\":01}")]
    [InlineData("{\"a\":\"\\uD800\"}")]
    [InlineData("{\"\\uD800\":0}")]
    [InlineData("{\"a\":\"\\uDC00\"}")]
    [InlineData("{\"a\":\"\\uD800\\u0041\"}")]
    [InlineData("{\"a\":\"\\uDC00\\uD800\"}")]
    [InlineData("{\"\\uDC00\":0}")]
    [InlineData("{\"a\":\"\\uD800\\uD800\"}")]
    [InlineData("{\"a\":\"\\uZZZZ\"}")]
    [InlineData("{\"a\":\"\\x00\"}")]
    [InlineData("{\"a\":1e+}")]
    [InlineData("{\"a\":1.}")]
    [InlineData("{\"a\":Infinity}")]
    [InlineData("{\"a\":undefined}")]
    [InlineData("{} {}")]
    [InlineData("[]")]
    [InlineData("null")]
    [InlineData("42")]
    [InlineData("{")]
    [InlineData("")]
    public async Task Malformed_objects_and_duplicate_decoded_keys_in_either_input_are_refused(string invalid)
    {
        var envelope = Envelope();
        foreach (var evidence in new[] { Evidence(envelope, invalid), Evidence(envelope, "{}", invalid) })
        {
            var sink = new AuditSink();
            var result = await new KrptConfigDriftHandler(evidence, sink).HandleAsync(envelope);
            Assert.False(result.Executed);
            Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
            Assert.EndsWith(".refused", sink.Events[^1].EventType);
            Assert.DoesNotContain("private-secret", JsonSerializer.Serialize(new { result, sink.Events }));
        }
    }

    [Fact]
    public async Task Resource_limits_reject_bytes_depth_nodes_and_invalid_utf16()
    {
        var envelope = Envelope();
        var invalidInputs = new[]
        {
            "{\"a\":\"" + new string('x', KrptConfigDriftHandler.MaxJsonBytes) + "\"}",
            "{\"a\":\"" + new string('\u20ac', 22000) + "\"}",
            "{\"a\":" + new string('[', 33) + "0" + new string(']', 33) + "}",
            "{\"a\":[" + string.Join(",", Enumerable.Repeat("0", KrptConfigDriftHandler.MaxNodes)) + "]}",
            "{\"a\":\"" + '\ud800' + "\"}",
        };
        foreach (var invalid in invalidInputs)
        {
            foreach (var evidence in new[] { Evidence(envelope, invalid), Evidence(envelope, "{}", invalid) })
                Assert.False((await new KrptConfigDriftHandler(evidence, new AuditSink()).HandleAsync(envelope)).Executed);
        }
    }

    [Fact]
    public async Task Exact_resource_boundaries_remain_accepted_without_mutating_inputs()
    {
        var envelope = Envelope();
        var validInputs = new[]
        {
            "{\"a\":\"" + new string('x', KrptConfigDriftHandler.MaxJsonBytes - 8) + "\"}",
            "{\"a\":" + new string('[', KrptConfigDriftHandler.MaxDepth - 1) + "0" + new string(']', KrptConfigDriftHandler.MaxDepth - 1) + "}",
            "{\"a\":[" + string.Join(",", Enumerable.Repeat("0", KrptConfigDriftHandler.MaxNodes - 2)) + "]}",
        };
        foreach (var input in validInputs)
        {
            var evidence = Evidence(envelope, input, input);
            var before = JsonSerializer.Serialize(new { envelope, evidence });
            var result = await new KrptConfigDriftHandler(evidence, new AuditSink()).HandleAsync(envelope);
            Assert.True(result.Executed);
            using var details = JsonDocument.Parse(result.Detail!);
            Assert.False(details.RootElement.GetProperty("divergent").GetBoolean());
            Assert.Equal(before, JsonSerializer.Serialize(new { envelope, evidence }));
        }
    }

    [Fact]
    public async Task Context_is_strict_and_bad_identifiers_are_not_echoed()
    {
        var envelope = Envelope();
        var invalidEnvelopes = new[]
        {
            envelope with { CorrelationId = "private-secret\n" }, envelope with { CorrelationId = new string('x', 129) },
            envelope with { CorrelationId = Guid.Empty.ToString() }, envelope with { KrptId = "" },
            envelope with { CausationId = "private-secret" }, envelope with { IdempotencyKey = " " },
            envelope with { OrganizationId = "" }, envelope with { EntityId = "tenant\n" },
            envelope with { Domain = "CONFIG" }, envelope with { TriggerId = "KRPT.CONFIG.CHANGED" },
            envelope with { Authorization = KrptAuthorization.None }, envelope with { Risk = KrptRisk.Low },
            envelope with { Kind = KrptKind.Event }, envelope with { Boundary = KrptBoundary.ExternalVerifiedFact },
            envelope with { Version = "2" }, envelope with { CreatedAt = default },
            envelope with { CreatedAt = envelope.CreatedAt.ToOffset(TimeSpan.FromHours(1)) },
        };
        foreach (var invalid in invalidEnvelopes)
        {
            var sink = new AuditSink();
            var result = await new KrptConfigDriftHandler(Evidence(envelope), sink).HandleAsync(invalid);
            Assert.False(result.Executed);
            Assert.Equal("INVALID_CONTEXT", Assert.Single(sink.Events).Status);
            Assert.DoesNotContain("private-secret", JsonSerializer.Serialize(new { result, sink.Events }));
        }
        var nullSink = new AuditSink();
        Assert.False((await new KrptConfigDriftHandler(Evidence(envelope), nullSink).HandleAsync(null!)).Executed);
        Assert.Null(Assert.Single(nullSink.Events).CorrelationId);
    }

    [Fact]
    public async Task Evidence_must_bind_exactly_to_request_and_two_ordered_observations()
    {
        var envelope = Envelope();
        var evidence = Evidence(envelope);
        var invalidEvidence = new[]
        {
            evidence with { CorrelationId = Guid.NewGuid().ToString() }, evidence with { KrptId = Guid.NewGuid().ToString() },
            evidence with { CausationId = null }, evidence with { Baseline = null! }, evidence with { Observed = null! },
            evidence with { Baseline = evidence.Baseline with { OrganizationId = "tenant-two" } },
            evidence with { Observed = evidence.Observed with { EntityId = "other" } },
            evidence with { Observed = evidence.Observed with { EvidenceReference = "baseline-one" } },
            evidence with { Observed = evidence.Observed with { SourceSystem = new string('x', 129) } },
            evidence with { Observed = evidence.Observed with { ObservedAtUtc = default } },
            evidence with { Observed = evidence.Observed with { ObservedAtUtc = envelope.CreatedAt.AddSeconds(1) } },
            evidence with { Baseline = evidence.Baseline with { ObservedAtUtc = envelope.CreatedAt } },
            evidence with { Baseline = evidence.Baseline with { ObservedAtUtc = envelope.CreatedAt.ToOffset(TimeSpan.FromHours(1)) } },
            evidence with { Baseline = evidence.Baseline with { Json = null! } },
        };
        foreach (var invalid in invalidEvidence)
        {
            var sink = new AuditSink();
            var result = await new KrptConfigDriftHandler(invalid, sink).HandleAsync(envelope);
            Assert.False(result.Executed);
            Assert.Equal("INVALID_EVIDENCE", sink.Events[^1].Status);
        }
        foreach (var references in new IReadOnlyList<string>[] { [], ["baseline-one"], ["baseline-one", "baseline-one"], ["baseline-one", "unknown"], null! })
            Assert.False((await new KrptConfigDriftHandler(evidence, new AuditSink()).HandleAsync(envelope with { EvidenceReferences = references })).Executed);
    }

    [Fact]
    public async Task Catalog_defaults_and_dispatcher_authorization_are_unchanged()
    {
        var registry = KrptConformanceTests.LoadRegistry();
        var spec = registry.Get(KrptConfigDriftHandler.Id);
        Assert.Equal("SYSTEM", spec.Domain);
        Assert.Equal(KrptExecutionMode.Observe, spec.Mode);
        Assert.Equal(KrptAuthorization.Service, spec.Authorization);
        Assert.Equal(KrptKind.Alert, spec.Kind);
        Assert.Equal(KrptRisk.Medium, spec.Risk);
        Assert.Equal(KrptBoundary.InternalTruth, spec.Boundary);
        var envelope = Envelope();
        var sink = new AuditSink();
        var handler = new KrptConfigDriftHandler(Evidence(envelope), sink);
        var dispatcher = new KrptDispatcher(registry, [handler]);
        Assert.Equal(KrptRefusalReason.ObserveMode, (await dispatcher.DispatchAsync(envelope with { ExecutionMode = spec.Mode })).Refusal);
        Assert.Empty(sink.Events);
        Assert.Equal(KrptRefusalReason.NotAuthorized, (await dispatcher.DispatchAsync(envelope, new KrptAuthorizationGrant
        {
            TriggerId = "KRPT.CONFIG.CHANGED", CorrelationId = envelope.CorrelationId,
            ApprovalReference = "other", Approvers = [],
        })).Refusal);
        Assert.Empty(sink.Events);
        foreach (var mode in Enum.GetValues<KrptExecutionMode>().Append((KrptExecutionMode)999).Where(mode => mode != KrptExecutionMode.Validate))
        {
            Assert.False((await handler.HandleAsync(envelope with { ExecutionMode = mode })).Executed);
            Assert.Equal("UNSUPPORTED_MODE", sink.Events[^1].Status);
        }
    }

    [Fact]
    public async Task Output_and_audit_never_contain_keys_values_sources_or_unused_envelope_fields()
    {
        var envelope = Envelope() with { ActorId = "private-secret", SourceSystem = "private-secret", CurrentState = "private-secret" };
        var evidence = Evidence(envelope, "{\"private-secret-key\":\"private-secret-before\"}", "{\"private-secret-key\":\"private-secret-after\"}");
        var sink = new AuditSink();
        var result = await new KrptConfigDriftHandler(evidence, sink).HandleAsync(envelope);
        var output = JsonSerializer.Serialize(new { result, sink.Events });
        Assert.DoesNotContain("private-secret", output);
        Assert.DoesNotContain(evidence.Baseline.SourceSystem, output);
        Assert.DoesNotContain(evidence.Baseline.EvidenceReference, output);
        Assert.DoesNotContain(envelope.OrganizationId!, output);
        Assert.Equal("SUPPLIED_DIVERGENCE", sink.Events[^1].Status);
    }

    [Theory]
    [InlineData(1)]
    [InlineData(2)]
    public async Task Audit_failure_at_start_or_completion_fails_closed_without_exception_details(int failOnCall)
    {
        var envelope = Envelope();
        var sink = new AuditSink { FailOnCall = failOnCall };
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() =>
            new KrptConfigDriftHandler(Evidence(envelope), sink).HandleAsync(envelope));
        Assert.DoesNotContain("private-secret", error.ToString());
        Assert.Null(error.InnerException);
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task Cancellation_is_audited_and_never_reports_completion(bool beforeStart)
    {
        var envelope = Envelope();
        using var cancellation = new CancellationTokenSource();
        var sink = new AuditSink { CancelOnStart = beforeStart ? null : cancellation };
        if (beforeStart) cancellation.Cancel();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
            new KrptConfigDriftHandler(Evidence(envelope), sink).HandleAsync(envelope, cancellation.Token));
        Assert.Equal("CANCELLED", sink.Events[^1].Status);
        Assert.DoesNotContain(sink.Events, audit => audit.EventType.EndsWith(".completed", StringComparison.Ordinal));
    }

    [Fact]
    public async Task Control_characters_in_json_are_refused_unescaped_and_redacted_when_escaped()
    {
        var envelope = Envelope();
        foreach (var character in Enumerable.Range(0, 32).Select(code => (char)code))
        {
            foreach (var invalid in new[] { "{\"a\":\"" + character + "\"}", "{\"" + character + "\":0}" })
            {
                var sink = new AuditSink();
                var result = await new KrptConfigDriftHandler(Evidence(envelope, invalid), sink).HandleAsync(envelope);
                Assert.False(result.Executed);
                Assert.Equal("MALFORMED_JSON", sink.Events[^1].Status);
            }
        }
        var escaped = "{\"private-secret\\u0000\\n\":\"private-secret\\r\\t\\u001b\"}";
        var validSink = new AuditSink();
        var evidence = Evidence(envelope, escaped, escaped);
        var before = JsonSerializer.Serialize(new { envelope, evidence });
        var valid = await new KrptConfigDriftHandler(evidence, validSink).HandleAsync(envelope);
        Assert.True(valid.Executed);
        Assert.Equal(before, JsonSerializer.Serialize(new { envelope, evidence }));
        Assert.DoesNotContain("private-secret", JsonSerializer.Serialize(new { valid, validSink.Events }));
        Assert.DoesNotContain(valid.Detail!, char.IsControl);
        Assert.All(validSink.Events, audit => Assert.DoesNotContain(audit.ToString(), char.IsControl));
    }

    [Fact]
    public async Task Control_characters_cannot_escape_through_uuid_metadata()
    {
        var envelope = Envelope();
        foreach (var character in Enumerable.Range(0, 160).Select(code => (char)code).Where(char.IsControl))
        {
            for (var index = 0; index < envelope.CorrelationId.Length; index++)
            {
                var identifier = envelope.CorrelationId[..index] + character + envelope.CorrelationId[(index + 1)..];
                var invalid = envelope with { CorrelationId = identifier, CausationId = identifier };
                var sink = new AuditSink();
                var result = await new KrptConfigDriftHandler(Evidence(invalid), sink).HandleAsync(invalid);
                Assert.False(result.Executed);
                Assert.Empty(result.CorrelationId);
                Assert.Null(Assert.Single(sink.Events).CorrelationId);
                Assert.Null(sink.Events[0].CausationId);
            }
        }
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task Evidence_references_are_snapshotted_before_the_first_audit_await(bool initiallyValid)
    {
        var references = new List<string> { "baseline-one", initiallyValid ? "observed-one" : "unknown" };
        var envelope = Envelope() with { EvidenceReferences = references };
        var sink = new AuditSink
        {
            OnPublish = audit =>
            {
                if (audit.EventType.EndsWith(".started", StringComparison.Ordinal))
                    references[1] = initiallyValid ? "unknown" : "observed-one";
                return Task.CompletedTask;
            },
        };
        var result = await new KrptConfigDriftHandler(Evidence(envelope), sink).HandleAsync(envelope);
        Assert.Equal(initiallyValid, result.Executed);
        Assert.Equal(initiallyValid ? "unknown" : "observed-one", references[1]);
    }

    [Theory]
    [InlineData("started")]
    [InlineData("refused")]
    [InlineData("cancelled")]
    [InlineData("completed")]
    public async Task Cancellation_bounds_audit_waits_even_when_the_sink_ignores_its_token(string blockedPhase)
    {
        var envelope = Envelope();
        using var cancellation = new CancellationTokenSource();
        var pending = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var sink = new AuditSink
        {
            OnPublish = audit =>
            {
                if (!audit.EventType.EndsWith("." + blockedPhase, StringComparison.Ordinal))
                    return Task.CompletedTask;
                cancellation.Cancel();
                return pending.Task;
            },
        };
        if (blockedPhase == "cancelled") cancellation.Cancel();
        var handler = new KrptConfigDriftHandler(Evidence(envelope, blockedPhase == "refused" ? "{" : "{}"), sink);
        try
        {
            var error = await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
                handler.HandleAsync(envelope, cancellation.Token).WaitAsync(KrptTestTimeouts.HarnessGuard));
            Assert.Equal(cancellation.Token, error.CancellationToken);
            Assert.Equal("krpt.config.drift.cancelled", sink.Events[^1].EventType);
            if (blockedPhase == "cancelled") Assert.Contains("audit delivery timed out", error.Message);
            if (blockedPhase != "completed")
                Assert.DoesNotContain(sink.Events, audit => audit.EventType.EndsWith(".completed", StringComparison.Ordinal));
        }
        finally
        {
            pending.TrySetResult();
        }
    }

    [Fact]
    public void Evidence_and_specific_audit_sink_are_mandatory()
    {
        Assert.Throws<ArgumentNullException>(() => new KrptConfigDriftHandler(null!, new AuditSink()));
        Assert.Throws<ArgumentNullException>(() => new KrptConfigDriftHandler(Evidence(Envelope()), null!));
    }
}