using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

/// <summary>
/// PAYMENT is the domain where a fabricated statement becomes a bank confirmation. The governing
/// repository instruction is NO FAKE BANK CONFIRMATIONS, so these tests pin the non-assertion
/// rather than any payment mechanics: no handler initiates, mirrors, posts, confirms, settles or
/// reconciles a payment, and none emits a figure it cannot substantiate.
/// </summary>
public sealed class KrptPaymentHandlerTests
{
    private const string Domain = "PAYMENT";
    private const string Tenant = "b0b4e6d2-5f3a-4a8e-9c1e-2d7f6a0b3c55";
    private const string Source = "korepay-mirror-observer-0";
    private const string Reference = "97ed4a1c-3f8b-4d2e-9a06-5c71b8e3f4d9";

    private sealed class Sink : IKrptPaymentAuditSink
    {
        public List<KrptPaymentAudit> Events { get; } = [];
        public Func<KrptPaymentAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptPaymentAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryPaymentTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain(Domain))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptPaymentHandlerBase Handler(string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptPaymentHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptPaymentHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-payment-0001",
        CausationId = "cause-payment-0001",
        IdempotencyKey = "idem-payment-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = Reference,
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    /// <summary>
    /// Parsed, not pattern-matched: a timestamp's own digits satisfy every reasonable numeric
    /// regex, so a regex check here would be either useless or permanently suppressed.
    /// </summary>
    private static bool CarriesANumber(string json)
    {
        using var document = JsonDocument.Parse(json);
        return Walk(document.RootElement);

        static bool Walk(JsonElement element) => element.ValueKind switch
        {
            JsonValueKind.Number => true,
            JsonValueKind.Object => element.EnumerateObject().Any(p => Walk(p.Value)),
            JsonValueKind.Array => element.EnumerateArray().Any(Walk),
            _ => false,
        };
    }

    [Fact]
    public void Every_catalog_payment_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain(Domain).Select(s => s.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(t => !t.IsAbstract && typeof(KrptPaymentHandlerBase).IsAssignableFrom(t))
            .Select(t => (string?)t.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.NotEmpty(declared);
        Assert.Equal(declared, implemented);
    }

    [Fact]
    public void The_shared_base_declares_no_canonical_identity_of_its_own()
    {
        Assert.True(typeof(KrptPaymentHandlerBase).IsAbstract);
        Assert.Null(typeof(KrptPaymentHandlerBase).GetField("Id"));
    }

    [Theory]
    [MemberData(nameof(EveryPaymentTrigger))]
    public async Task A_well_formed_report_is_recorded_and_audited(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        Assert.True(result.Executed);
        var audit = Assert.Single(sink.Events);
        Assert.Equal("PAYMENT_EVENT_RECORDED", audit.Status);
        Assert.EndsWith(".completed", audit.EventType, StringComparison.Ordinal);
        Assert.StartsWith("krpt.payment.", audit.EventType, StringComparison.Ordinal);
        Assert.Equal(Source, audit.SourceSystem);
        Assert.Equal(Reference, audit.PaymentReference);
        Assert.Equal(triggerId, audit.TriggerId);
        Assert.Equal("uetr-shaped-unverified", audit.ReferenceShape);
    }

    /// <summary>
    /// The critical rule. A handler with no bank connector, no rail client and no settlement feed
    /// may report only that something was said, and by whom. Asserting execution, confirmation or
    /// settlement here is precisely the fabricated-confirmation failure this domain guards.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryPaymentTrigger))]
    public async Task No_handler_claims_a_payment_executed_confirmed_or_settled(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        foreach (var claim in new[]
                 {
                     "paymentExecutedByHandler", "fundsMovedByHandler", "bankConfirmationVerified",
                     "settlementVerified", "financialStateChanged", "externalAuthorityVerified",
                     "paymentInitiatedByHandler", "mirroredByHandler", "postingVerifiedByHandler",
                     "reconciledByHandler", "onChainVerified", "approvalVerifiedByHandler",
                 })
        {
            Assert.Contains($"\"{claim}\":false", result.Detail);
            Assert.DoesNotContain($"\"{claim}\":true", result.Detail);
        }

        Assert.Contains($"\"reportedBy\":\"{Source}\"", result.Detail);
        Assert.DoesNotContain("\"settled\"", result.Detail, StringComparison.OrdinalIgnoreCase);
        Assert.DoesNotContain("\"confirmed\"", result.Detail, StringComparison.OrdinalIgnoreCase);
    }

    /// <summary>
    /// No figure reaches the result or the bus. The amount is the caller's claim; republishing it
    /// would put an unverified number into KoreNet's own voice as a payment fact.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryPaymentTrigger))]
    public async Task No_monetary_figure_is_emitted(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));
        var audited = JsonSerializer.Serialize(sink.Events);

        Assert.False(CarriesANumber(result.Detail!));
        Assert.False(CarriesANumber(audited));
        foreach (var banned in new[]
                 {
                     "amount", "value", "instructedAmount", "settlementAmount", "debitAmount",
                     "creditAmount", "fee", "fees", "charges", "balance", "quantity", "notional",
                     "principal", "total", "txHash", "tx_hash", "transactionHash", "anchorHash",
                 })
        {
            Assert.DoesNotContain($"\"{banned}\"", result.Detail, StringComparison.OrdinalIgnoreCase);
            Assert.DoesNotContain($"\"{banned}\"", audited, StringComparison.OrdinalIgnoreCase);
        }
    }

    [Fact]
    public void A_figure_or_a_fabricated_confirmation_is_refused_before_it_is_published()
    {
        var named = Assert.Throws<InvalidOperationException>(() =>
            KrptPaymentEvidence.AssertMakesNoAmountClaim(
                """{"settlementAmount":"unknown"}""", KrptPaymentSettlementEvidenceHandler.Id));
        Assert.Contains("settlementamount", named.Message, StringComparison.OrdinalIgnoreCase);
        Assert.Contains(KrptPaymentSettlementEvidenceHandler.Id, named.Message, StringComparison.Ordinal);

        var numeric = Assert.Throws<InvalidOperationException>(() =>
            KrptPaymentEvidence.AssertMakesNoAmountClaim(
                """{"reportedFigure":29900000}""", KrptPaymentCreatedHandler.Id));
        Assert.Contains("numeric value", numeric.Message, StringComparison.Ordinal);

        var missing = Assert.Throws<InvalidOperationException>(() =>
            KrptPaymentEvidence.AssertDeclaresNoExecution(
                """{"status":"PAYMENT_EVENT_RECORDED"}""", KrptPaymentReconciledHandler.Id));
        Assert.Contains("missing or not false", missing.Message, StringComparison.Ordinal);

        var confirmed = Assert.Throws<InvalidOperationException>(() =>
            KrptPaymentEvidence.AssertDeclaresNoExecution(
                NonAssertions(except: "bankConfirmationVerified"), KrptPaymentPostingConfirmedHandler.Id));
        Assert.Contains("bankConfirmationVerified", confirmed.Message, StringComparison.Ordinal);

        // Every required non-assertion is present and false, and a different flag still asserts
        // verification. No flag anywhere in the payload may read true.
        var asserted = Assert.Throws<InvalidOperationException>(() =>
            KrptPaymentEvidence.AssertDeclaresNoExecution(
                NonAssertions(also: "postingVerifiedByHandler"), KrptPaymentPostingDetectedHandler.Id));
        Assert.Contains("postingVerifiedByHandler", asserted.Message, StringComparison.Ordinal);
        Assert.Contains("is true", asserted.Message, StringComparison.Ordinal);
    }

    /// <summary>
    /// The required non-assertions, all false, except one flipped true (<paramref name="except"/>)
    /// or one extra true claim appended (<paramref name="also"/>).
    /// </summary>
    private static string NonAssertions(string? except = null, string? also = null)
    {
        var fields = KrptPaymentEvidence.RequiredNonAssertions
            .ToDictionary(name => name, name => name == except);
        if (also is not null)
        {
            fields[also] = true;
        }

        return JsonSerializer.Serialize(fields);
    }

    /// <summary>
    /// Shape is not proof. A locally generated UUID is indistinguishable from a UETR a rail
    /// actually issued, so the shape is reported as unverified and never as evidence.
    /// </summary>
    [Fact]
    public void The_shape_check_does_not_treat_shape_as_proof()
    {
        Assert.True(KrptPaymentEvidence.LooksLikeUetr(Reference));
        Assert.Equal("uetr-shaped-unverified", KrptPaymentEvidence.DescribeShape(Reference));
        Assert.Equal("absent", KrptPaymentEvidence.DescribeShape(null));
        Assert.Equal("other", KrptPaymentEvidence.DescribeShape("PAY-2026-0001"));
        Assert.Equal("transaction-hash-shaped-unverified", KrptPaymentEvidence.DescribeShape(
            "0x9f2c4a176b834d219e550ac7134bb8104f7d3c62a1b08e95cd47206f3ab1e8d4"));
        // One character short: shape is exact, not approximate.
        Assert.False(KrptPaymentEvidence.LooksLikeUetr(Reference[..^1]));
    }

    [Theory]
    [InlineData(null, Tenant, Source, "PAYMENT_REFERENCE_MISSING")]
    [InlineData(Reference, null, Source, "TENANT_MISSING")]
    [InlineData(Reference, Tenant, null, "SOURCE_SYSTEM_MISSING")]
    public async Task An_unsourced_report_is_refused_and_still_audited(
        string? reference, string? tenant, string? source, string expected)
    {
        var registry = Registry();
        var spec = registry.Get(KrptPaymentPostingConfirmedHandler.Id);
        var sink = new Sink();

        var result = await Handler(spec.Id, registry, sink).HandleAsync(
            Envelope(spec) with { EntityId = reference, OrganizationId = tenant, SourceSystem = source });

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
        Assert.Equal(expected, result.Detail);
        var audit = Assert.Single(sink.Events);
        Assert.EndsWith(".refused", audit.EventType, StringComparison.Ordinal);
        Assert.Equal(expected, audit.Status);
    }

    [Theory]
    [MemberData(nameof(EveryPaymentTrigger))]
    public async Task Declared_policy_metadata_cannot_be_contradicted_by_the_caller(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(
            Envelope(registry.Get(triggerId)) with { AuditClassification = "OPERATIONAL" });

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
        Assert.Equal("INVALID_METADATA", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Theory]
    [MemberData(nameof(EveryPaymentTrigger))]
    public async Task Observe_mode_resolves_the_handler_but_does_not_run_it(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(
            Envelope(registry.Get(triggerId)) with { ExecutionMode = KrptExecutionMode.Observe });

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.ObserveMode, result.Refusal);
        Assert.Empty(sink.Events);
    }

    [Theory]
    [InlineData(KrptExecutionMode.Mirror)]
    [InlineData(KrptExecutionMode.Reconcile)]
    [InlineData(KrptExecutionMode.Propose)]
    [InlineData(KrptExecutionMode.ApprovalRequired)]
    [InlineData(KrptExecutionMode.ControlledExecution)]
    [InlineData(KrptExecutionMode.LiveExecution)]
    [InlineData(KrptExecutionMode.EmergencyStop)]
    public async Task An_actuating_mode_is_never_authorized(KrptExecutionMode mode)
    {
        var registry = Registry();
        var spec = registry.Get(KrptPaymentMirrorRequestHandler.Id);
        var sink = new Sink();

        var result = await Handler(spec.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { ExecutionMode = mode });

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.NotAuthorized, result.Refusal);
        Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        Assert.Empty(sink.Events);
    }

    /// <summary>
    /// A trigger's own catalog-declared mode buys it nothing here. MIRROR_REQUEST declares MIRROR
    /// and mirrors nothing; CREATED declares PROPOSE and proposes nothing. Only the two triggers
    /// the catalog declares as VALIDATE are accepted, and even those only record a report.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryPaymentTrigger))]
    public async Task A_triggers_own_declared_mode_does_not_authorize_it(string triggerId)
    {
        var registry = Registry();
        var spec = registry.Get(triggerId);
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec) with { ExecutionMode = spec.Mode });

        if (spec.Mode == KrptExecutionMode.Validate)
        {
            Assert.True(result.Executed, triggerId);
            return;
        }

        Assert.False(result.Executed, triggerId);
        Assert.Equal(
            spec.Mode == KrptExecutionMode.Observe
                ? KrptRefusalReason.ObserveMode
                : KrptRefusalReason.NotAuthorized,
            result.Refusal);
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task A_failing_audit_transport_refuses_rather_than_reporting_success()
    {
        var registry = Registry();
        var spec = registry.Get(KrptPaymentSettlementEvidenceHandler.Id);
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        var error = await Assert.ThrowsAsync<InvalidOperationException>(
            () => Handler(spec.Id, registry, sink).HandleAsync(Envelope(spec))
                .WaitAsync(KrptTestTimeouts.HarnessGuard));

        Assert.Equal("Payment audit delivery unconfirmed.", error.Message);
    }

    [Fact]
    public async Task Ungated_payment_triggers_are_reachable_through_the_dispatcher()
    {
        var registry = Registry();
        var sink = new Sink();
        var dispatcher = new KrptDispatcher(registry);
        foreach (var spec in registry.InDomain(Domain))
        {
            dispatcher.Register(Handler(spec.Id, registry, sink));
        }

        var ungated = registry.InDomain(Domain).Where(s => !s.IsGated).ToArray();
        // Without this the loop below would pass vacuously if every trigger became gated.
        Assert.NotEmpty(ungated);

        foreach (var spec in ungated)
        {
            var result = await dispatcher.DispatchAsync(Envelope(spec));

            Assert.True(result.Executed, spec.Id);
            Assert.NotEqual(KrptRefusalReason.NotImplemented, result.Refusal);
        }
    }

    /// <summary>
    /// CREATED is the domain's only MAKER_CHECKER trigger. Unapproved it must report "not
    /// authorized" rather than "not implemented": the handler exists, the approval does not.
    /// </summary>
    [Fact]
    public async Task A_gated_payment_trigger_refuses_as_unauthorized_not_unimplemented()
    {
        var registry = Registry();
        var spec = registry.Get(KrptPaymentCreatedHandler.Id);
        Assert.True(spec.IsGated);
        var sink = new Sink();
        var dispatcher = new KrptDispatcher(registry);
        dispatcher.Register(Handler(spec.Id, registry, sink));

        var result = await dispatcher.DispatchAsync(Envelope(spec));

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.NotAuthorized, result.Refusal);
        Assert.Empty(sink.Events);
    }
}
